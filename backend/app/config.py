import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = os.environ.get("VNEXUS_DB_PATH", str(BASE_DIR / "vellore_nexus.db"))
MIGRATIONS_DIR = BASE_DIR / "db" / "migrations"
FRONTEND_DIR = BASE_DIR / "frontend"
UPLOAD_DIR = Path(os.environ.get("VNEXUS_UPLOAD_DIR", str(BASE_DIR / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SECRET_KEY = os.environ.get("VNEXUS_SECRET_KEY", "dev-ephemeral-key-change-in-production-32bytes!")
SESSION_COOKIE_NAME = "vnexus_session"
CSRF_COOKIE_NAME = "vnexus_csrf"
SESSION_TTL_HOURS = int(os.environ.get("VNEXUS_SESSION_TTL_HOURS", "24"))
COOKIE_SECURE = os.environ.get("VNEXUS_COOKIE_SECURE", "false").lower() == "true"

# Institutional email domains verified for VIT Vellore
ALLOWED_STUDENT_DOMAINS = ("@vitstudent.ac.in",)
ALLOWED_FACULTY_DOMAINS = ("@vit.ac.in",)
ALLOWED_ALUMNI_DOMAINS = ("@vitalum.ac.in",)

# AI Matching feature flag (supports deterministic fallback when disabled or degraded)
AI_MATCHING_ENABLED = os.environ.get("VNEXUS_AI_MATCHING_ENABLED", "true").lower() == "true"

# DPDP Act 2023 / Rules 2025 Configuration
DPDP_NOTICE_VERSION = "v1.0-DPDP-Rules-2025"
DPDP_DPO_EMAIL = "dpo-provisional@vellore-nexus.local"
DPDP_LOG_RETENTION_DAYS = 365

# Rate limiting (requests per minute per IP)
RATE_LIMIT_AUTH_RPM = int(os.environ.get("VNEXUS_RATE_LIMIT_AUTH_RPM", "30"))
RATE_LIMIT_API_RPM = int(os.environ.get("VNEXUS_RATE_LIMIT_API_RPM", "300"))
