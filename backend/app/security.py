import hashlib
import hmac
import html
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional
from fastapi import Depends, HTTPException, Request, status
from . import config
from .database import db_session

# Password hashing using Python stdlib hashlib.scrypt (OWASP ASVS V6 compliant, zero native-build deps)
SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt_hex, hash_hex = stored_hash.split("$")
        if algo != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32)
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_future_iso(hours: int = 24) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize_text(value: str, max_len: int = 5000) -> str:
    """Strips null bytes and escapes raw HTML tags to prevent stored XSS."""
    if value is None:
        return ""
    cleaned = value.replace("\x00", "").strip()[:max_len]
    return html.escape(cleaned, quote=True)


# VIT Vellore Registration Number Validation: YY + 3-letter programme code + 4-digit serial (0xxx for Vellore)
VIT_VELLORE_REGNO_RE = re.compile(r"^(1[5-9]|2[0-9])([A-Z]{3})(0[0-9]{3})$")
VIT_FACULTY_EMPID_RE = re.compile(r"^(EMP|FAC)?[0-9]{4,6}$")


def validate_vit_reg_no(reg_no: str, role: str) -> tuple[bool, str]:
    reg_no = (reg_no or "").strip().upper()
    if role in ("FACULTY", "DEPT_ADMIN", "UNIV_ADMIN", "MODERATOR"):
        if not reg_no:
            return True, ""
        if VIT_FACULTY_EMPID_RE.match(reg_no):
            return True, reg_no
        return False, "Faculty/Staff Employee ID must be 4-6 digits (optionally prefixed with EMP/FAC)."
    if not VIT_VELLORE_REGNO_RE.match(reg_no):
        return False, (
            "VIT Vellore student registration number must match YYXXX0NNN "
            "(2-digit admission year + 3-letter programme code + 0xxx Vellore serial, e.g., 23BCE0142)."
        )
    return True, reg_no


def validate_institutional_email(email: str, role: str) -> tuple[bool, str]:
    email_norm = (email or "").strip().lower()
    if "@" not in email_norm or len(email_norm) > 254:
        return False, "Invalid email address."
    if role in ("UG_STUDENT", "PG_STUDENT", "PHD_SCHOLAR"):
        if not any(email_norm.endswith(d) for d in config.ALLOWED_STUDENT_DOMAINS):
            return False, "Students and PhD scholars must register with an official @vitstudent.ac.in email."
    elif role in ("FACULTY", "DEPT_ADMIN", "UNIV_ADMIN", "MODERATOR"):
        if not any(email_norm.endswith(d) for d in config.ALLOWED_FACULTY_DOMAINS):
            return False, "Faculty and administrators must register with an official @vit.ac.in email."
    elif role == "ALUMNI":
        if not any(email_norm.endswith(d) for d in config.ALLOWED_ALUMNI_DOMAINS + config.ALLOWED_STUDENT_DOMAINS):
            return False, "Alumni must register with @vitalum.ac.in or @vitstudent.ac.in."
    return True, email_norm


# Allowed file uploads (magic-byte verified to prevent malicious file uploads)
ALLOWED_FILE_MAGIC = {
    ".pdf": b"%PDF-",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB


def validate_upload_bytes(filename: str, data: bytes) -> tuple[bool, str]:
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        return False, "Invalid filename."
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_FILE_MAGIC:
        return False, "Only PDF, PNG, and JPG files are permitted."
    if len(data) == 0 or len(data) > MAX_UPLOAD_BYTES:
        return False, "File size must be between 1 byte and 2 MB."
    if not data.startswith(ALLOWED_FILE_MAGIC[ext]):
        return False, "File content does not match declared file type (magic-byte check failed)."
    # Block embedded script tags in uploads
    lower_head = data[:4096].lower()
    if b"<script" in lower_head or b"javascript:" in lower_head:
        return False, "Potentially malicious active content detected in file."
    return True, ext


def log_audit(conn, actor_id: Optional[int], action: str, entity_type: str, entity_id: str = "", ip: str = "", metadata: dict | None = None) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (actor_id, action, entity_type, entity_id, ip_address, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (actor_id, action, entity_type, str(entity_id), ip or "", json.dumps(metadata or {})),
    )


def create_session(conn, user_id: int, ip: str = "", ua: str = "") -> tuple[str, str]:
    session_id = secrets.token_hex(32)
    csrf_token = secrets.token_hex(24)
    expires_at = utc_future_iso(config.SESSION_TTL_HOURS)
    conn.execute(
        """
        INSERT INTO sessions (id, user_id, csrf_token, ip_address, user_agent, expires_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (session_id, user_id, csrf_token, ip, (ua or "")[:250], expires_at),
    )
    return session_id, csrf_token


def get_current_user(request: Request) -> dict:
    auth_header = request.headers.get("Authorization", "")
    used_cookie = False
    if auth_header.startswith("Bearer "):
        session_id = auth_header[7:].strip()
    else:
        session_id = request.cookies.get(config.SESSION_COOKIE_NAME)
        used_cookie = bool(session_id)
    if not session_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    with db_session() as conn:
        row = conn.execute(
            """
            SELECT s.id AS session_id, s.csrf_token, s.expires_at, s.revoked_at,
                   u.id, u.email, u.full_name, u.role, u.status, u.email_verified,
                   u.is_minor, u.parental_consent_status,
                   ii.registration_number, ii.school_id, ii.department_id, ii.programme_id,
                   ii.academic_year, ii.graduation_year, ii.verification_level,
                   sc.code AS school_code, sc.name AS school_name
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            WHERE s.id = ?
            """,
            (session_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session.")
        if row["revoked_at"] is not None or row["expires_at"] < utc_now_iso():
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or revoked.")
        if row["status"] == "SUSPENDED":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is suspended.")
        if row["status"] == "DEACTIVATED":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated.")

        # Enforce CSRF on mutating cookie-authenticated requests
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and used_cookie:
            header_csrf = request.headers.get("X-CSRF-Token", "")
            if not header_csrf or not hmac.compare_digest(header_csrf, row["csrf_token"]):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF token missing or invalid.")

        return dict(row)


def get_optional_user(request: Request) -> Optional[dict]:
    try:
        return get_current_user(request)
    except HTTPException:
        return None


def require_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _checker(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action.",
            )
        return user

    return _checker
