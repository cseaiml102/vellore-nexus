import hashlib
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from .. import config
from ..database import atomic_write, db_session
from ..models.schemas import LoginRequest, PasswordResetConfirm, PasswordResetRequest, RegisterRequest
from ..security import (
    create_session,
    get_current_user,
    hash_password,
    log_audit,
    sanitize_text,
    utc_future_iso,
    utc_now_iso,
    validate_institutional_email,
    validate_vit_reg_no,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

PUBLIC_SELF_REG_ROLES = {"UG_STUDENT", "PG_STUDENT", "PHD_SCHOLAR", "FACULTY", "ALUMNI"}


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, request: Request):
    role = payload.role.upper()
    if role not in PUBLIC_SELF_REG_ROLES:
        raise HTTPException(status_code=403, detail="Administrative/moderator roles cannot be self-registered.")

    ok_email, email_or_err = validate_institutional_email(payload.email, role)
    if not ok_email:
        raise HTTPException(status_code=400, detail=email_or_err)
    email = email_or_err

    ok_reg, reg_or_err = validate_vit_reg_no(payload.registration_number or "", role)
    if not ok_reg:
        raise HTTPException(status_code=400, detail=reg_or_err)
    reg_no = reg_or_err or None

    if not payload.dpdp_consent_accepted:
        raise HTTPException(status_code=400, detail="DPDP standalone data processing consent is required.")

    if payload.is_minor and not payload.parent_guardian_email:
        raise HTTPException(
            status_code=400,
            detail="Under Indian DPDP Act Section 9, users under 18 must provide a parent/guardian email for verifiable consent.",
        )

    pw_hash = hash_password(payload.password)
    verify_token = secrets.token_urlsafe(24)
    parental_status = "PENDING" if payload.is_minor else "NOT_REQUIRED"

    with db_session() as conn:
        # Check alumni policy setting
        if role == "ALUMNI":
            setting = conn.execute("SELECT value FROM platform_settings WHERE key='alumni_enabled'").fetchone()
            if setting and setting["value"].lower() != "true":
                raise HTTPException(status_code=403, detail="Alumni registration is currently disabled by university policy.")

        # Duplicate account prevention (email or registration number)
        existing_email = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing_email:
            raise HTTPException(status_code=409, detail="An account with this institutional email already exists.")
        if reg_no:
            existing_reg = conn.execute(
                "SELECT id FROM institutional_identities WHERE registration_number = ?", (reg_no,)
            ).fetchone()
            if existing_reg:
                raise HTTPException(status_code=409, detail="This VIT Vellore registration number is already registered.")

        school = conn.execute(
            "SELECT id FROM academic_schools WHERE code = ?", ((payload.school_code or "SCOPE").upper(),)
        ).fetchone()
        school_id = school["id"] if school else None

        prog_id = None
        if payload.programme_code:
            prog = conn.execute(
                "SELECT id FROM degree_programmes WHERE code = ?", (payload.programme_code.upper(),)
            ).fetchone()
            prog_id = prog["id"] if prog else None

        with atomic_write(conn):
            cur = conn.execute(
                """
                INSERT INTO users (
                    email, password_hash, full_name, role, status, email_verified,
                    email_verify_token, is_minor, parental_consent_status, parent_guardian_email
                ) VALUES (?, ?, ?, ?, 'PENDING_VERIFICATION', 0, ?, ?, ?, ?)
                """,
                (
                    email,
                    pw_hash,
                    sanitize_text(payload.full_name, 120),
                    role,
                    verify_token,
                    1 if payload.is_minor else 0,
                    parental_status,
                    (payload.parent_guardian_email or "").strip().lower() or None,
                ),
            )
            user_id = cur.lastrowid

            conn.execute(
                """
                INSERT INTO institutional_identities (
                    user_id, registration_number, school_id, programme_id,
                    academic_year, graduation_year, verification_level
                ) VALUES (?, ?, ?, ?, ?, ?, 'EMAIL_ONLY')
                """,
                (user_id, reg_no, school_id, prog_id, payload.academic_year, payload.graduation_year),
            )

            if role == "FACULTY":
                conn.execute("INSERT INTO faculty_profiles (user_id) VALUES (?)", (user_id,))
            else:
                conn.execute("INSERT INTO student_profiles (user_id) VALUES (?)", (user_id,))

            conn.execute("INSERT INTO notification_preferences (user_id) VALUES (?)", (user_id,))
            conn.execute(
                """
                INSERT INTO dpdp_consents (user_id, notice_version, purpose, granted)
                VALUES (?, ?, 'ACADEMIC_COLLABORATION', 1)
                """,
                (user_id, config.DPDP_NOTICE_VERSION),
            )
            log_audit(
                conn,
                user_id,
                "USER_REGISTERED",
                "USER",
                str(user_id),
                request.client.host if request.client else "",
                {"role": role, "is_minor": payload.is_minor},
            )

    return {
        "user_id": user_id,
        "email": email,
        "status": "PENDING_VERIFICATION",
        "verification_level": "EMAIL_ONLY",
        "parental_consent_status": parental_status,
        "verification_token_dev": verify_token,
        "notice": (
            "Email verification confirms domain ownership only; branch, academic year, and registration number "
            "remain 'EMAIL_ONLY' until validated via administrative review or authorized institutional SSO."
        ),
    }


@router.post("/verify-email")
def verify_email(token: str, request: Request):
    with db_session() as conn:
        user = conn.execute(
            "SELECT id, email, status, is_minor, parental_consent_status FROM users WHERE email_verify_token = ?",
            (token,),
        ).fetchone()
        if not user:
            raise HTTPException(status_code=400, detail="Invalid or expired verification token.")
        with atomic_write(conn):
            now = utc_now_iso()
            conn.execute(
                """
                UPDATE users
                SET email_verified = 1, email_verified_at = ?, last_reverified_at = ?,
                    status = CASE WHEN status = 'PENDING_VERIFICATION' THEN 'ACTIVE' ELSE status END,
                    email_verify_token = NULL, updated_at = ?
                WHERE id = ?
                """,
                (now, now, now, user["id"]),
            )
            log_audit(conn, user["id"], "EMAIL_VERIFIED", "USER", str(user["id"]), request.client.host if request.client else "")
    return {
        "verified": True,
        "email": user["email"],
        "verification_level": "EMAIL_ONLY",
        "parental_consent_required": bool(user["is_minor"] and user["parental_consent_status"] == "PENDING"),
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response):
    email = payload.email.strip().lower()
    with db_session() as conn:
        user = conn.execute(
            """
            SELECT u.*, ii.registration_number, ii.verification_level, sc.code AS school_code
            FROM users u
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            WHERE u.email = ?
            """,
            (email,),
        ).fetchone()

        # Generic error to prevent account enumeration
        if not user:
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        if user["locked_until"] and user["locked_until"] > utc_now_iso():
            raise HTTPException(status_code=429, detail="Account temporarily locked due to repeated failed attempts.")

        if not verify_password(payload.password, user["password_hash"]):
            attempts = int(user["failed_login_attempts"]) + 1
            locked_until = utc_future_iso(1) if attempts >= 5 else None
            with atomic_write(conn):
                conn.execute(
                    "UPDATE users SET failed_login_attempts = ?, locked_until = ? WHERE id = ?",
                    (attempts, locked_until, user["id"]),
                )
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        if user["status"] == "SUSPENDED":
            raise HTTPException(status_code=403, detail="Account is suspended. Contact moderation or university admin.")
        if user["status"] == "DEACTIVATED":
            raise HTTPException(status_code=403, detail="Account is deactivated.")
        if not user["email_verified"]:
            raise HTTPException(status_code=403, detail="Please verify your institutional email before signing in.")

        ip = request.client.host if request.client else ""
        ua = request.headers.get("User-Agent", "")
        with atomic_write(conn):
            conn.execute("UPDATE users SET failed_login_attempts = 0, locked_until = NULL WHERE id = ?", (user["id"],))
            session_id, csrf_token = create_session(conn, user["id"], ip, ua)
            log_audit(conn, user["id"], "LOGIN_SUCCESS", "SESSION", session_id[:12], ip)

    response.set_cookie(
        key=config.SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
        max_age=config.SESSION_TTL_HOURS * 3600,
    )
    response.set_cookie(
        key=config.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=config.COOKIE_SECURE,
        max_age=config.SESSION_TTL_HOURS * 3600,
    )
    return {
        "user": {
            "id": user["id"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "status": user["status"],
            "school_code": user["school_code"],
            "verification_level": user["verification_level"],
            "is_minor": bool(user["is_minor"]),
            "parental_consent_status": user["parental_consent_status"],
        },
        "csrf_token": csrf_token,
        "session_token": session_id,
    }


@router.post("/logout")
def logout(request: Request, response: Response, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute("UPDATE sessions SET revoked_at = ? WHERE id = ?", (utc_now_iso(), user["session_id"]))
            log_audit(conn, user["id"], "LOGOUT", "SESSION", user["session_id"][:12])
    response.delete_cookie(config.SESSION_COOKIE_NAME)
    response.delete_cookie(config.CSRF_COOKIE_NAME)
    return {"logged_out": True}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "status": user["status"],
        "school_code": user["school_code"],
        "school_name": user["school_name"],
        "registration_number": user["registration_number"],
        "academic_year": user["academic_year"],
        "graduation_year": user["graduation_year"],
        "verification_level": user["verification_level"],
        "is_minor": bool(user["is_minor"]),
        "parental_consent_status": user["parental_consent_status"],
        "csrf_token": user["csrf_token"],
    }


@router.get("/sessions")
def list_sessions(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT substr(id, 1, 10) AS session_prefix, ip_address, user_agent, created_at, expires_at,
                   (id = ?) AS is_current
            FROM sessions
            WHERE user_id = ? AND revoked_at IS NULL AND expires_at > ?
            ORDER BY created_at DESC
            """,
            (user["session_id"], user["id"], utc_now_iso()),
        ).fetchall()
    return {"sessions": [dict(r) for r in rows]}


@router.post("/request-identity-review")
def request_identity_review(notes: str = "", user: dict = Depends(get_current_user)):
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute(
                """
                UPDATE institutional_identities
                SET verification_level = 'PENDING_ADMIN_REVIEW', verification_notes = ?
                WHERE user_id = ? AND verification_level = 'EMAIL_ONLY'
                """,
                (sanitize_text(notes, 500), user["id"]),
            )
            log_audit(conn, user["id"], "IDENTITY_REVIEW_REQUESTED", "IDENTITY", str(user["id"]))
    return {"verification_level": "PENDING_ADMIN_REVIEW"}


@router.post("/password-reset/request")
def password_reset_request(payload: PasswordResetRequest):
    email = payload.email.strip().lower()
    raw_token = None
    with db_session() as conn:
        user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if user:
            raw_token = secrets.token_urlsafe(24)
            token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
            with atomic_write(conn):
                conn.execute(
                    "INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
                    (user["id"], token_hash, utc_future_iso(2)),
                )
                log_audit(conn, user["id"], "PASSWORD_RESET_REQUESTED", "USER", str(user["id"]))
    # Always return generic message to prevent account enumeration
    return {
        "message": "If an institutional account exists for this email, password reset instructions have been issued.",
        "reset_token_dev": raw_token,
    }


@router.post("/password-reset/confirm")
def password_reset_confirm(payload: PasswordResetConfirm):
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    with db_session() as conn:
        rec = conn.execute(
            "SELECT id, user_id, expires_at, used_at FROM password_resets WHERE token_hash = ?",
            (token_hash,),
        ).fetchone()
        if not rec or rec["used_at"] is not None or rec["expires_at"] < utc_now_iso():
            raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")
        with atomic_write(conn):
            now = utc_now_iso()
            conn.execute(
                "UPDATE users SET password_hash = ?, failed_login_attempts = 0, locked_until = NULL, updated_at = ? WHERE id = ?",
                (hash_password(payload.new_password), now, rec["user_id"]),
            )
            conn.execute("UPDATE password_resets SET used_at = ? WHERE id = ?", (now, rec["id"]))
            conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ?", (now, rec["user_id"]))
            log_audit(conn, rec["user_id"], "PASSWORD_RESET_COMPLETED", "USER", str(rec["user_id"]))
    return {"reset": True}
