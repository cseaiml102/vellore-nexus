import json
from fastapi import APIRouter, Depends, HTTPException
from ..database import atomic_write, db_session
from ..security import get_current_user, log_audit, require_roles, sanitize_text, utc_now_iso

router = APIRouter(prefix="/api/v1/admin", tags=["admin_and_dpdp"])


@router.get("/analytics")
def university_analytics(
    user: dict = Depends(require_roles(["DEPT_ADMIN", "UNIV_ADMIN", "MODERATOR"])),
):
    """Privacy-preserving aggregated institutional analytics (zero individual PII exposed)."""
    with db_session() as conn:
        total_verified = conn.execute("SELECT COUNT(*) FROM users WHERE email_verified = 1 AND status = 'ACTIVE'").fetchone()[0]
        admin_verified = conn.execute("SELECT COUNT(*) FROM institutional_identities WHERE verification_level IN ('ADMIN_VERIFIED', 'SSO_VERIFIED')").fetchone()[0]
        active_projects = conn.execute("SELECT COUNT(*) FROM projects WHERE status = 'OPEN'").fetchone()[0]
        completed_projects = conn.execute("SELECT COUNT(*) FROM projects WHERE status = 'COMPLETED'").fetchone()[0]
        total_applications = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        accepted_apps = conn.execute("SELECT COUNT(*) FROM applications WHERE status = 'ACCEPTED'").fetchone()[0]
        faculty_projects = conn.execute(
            "SELECT COUNT(*) FROM projects WHERE endorsement_status IN ('FACULTY_SUPERVISED', 'INSTITUTION_FUNDED', 'VIT_TBI_INCUBATED')"
        ).fetchone()[0]
        open_reports = conn.execute("SELECT COUNT(*) FROM reports WHERE status IN ('OPEN', 'APPEALED')").fetchone()[0]

        # Count interdisciplinary projects (members from >= 2 distinct VIT schools)
        interdisciplinary_projects = conn.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT tm.project_id
                FROM team_memberships tm
                JOIN institutional_identities ii ON ii.user_id = tm.user_id
                WHERE tm.status = 'ACTIVE' AND ii.school_id IS NOT NULL
                GROUP BY tm.project_id
                HAVING COUNT(DISTINCT ii.school_id) >= 2
            )
            """
        ).fetchone()[0]

        school_participation = [
            dict(r)
            for r in conn.execute(
                """
                SELECT sc.code, sc.name, COUNT(ii.user_id) AS member_count
                FROM academic_schools sc
                LEFT JOIN institutional_identities ii ON ii.school_id = sc.id
                GROUP BY sc.id
                HAVING member_count > 0
                ORDER BY member_count DESC
                """
            ).fetchall()
        ]

        popular_skills = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.name, COUNT(us.user_id) AS student_count
                FROM skills s
                JOIN user_skills us ON us.skill_id = s.id
                GROUP BY s.id
                ORDER BY student_count DESC
                LIMIT 10
                """
            ).fetchall()
        ]

        # Skill shortages: skills required by open roles with fewest available students
        role_rows = conn.execute("SELECT required_skills FROM project_roles WHERE is_open = 1").fetchall()
        demand: dict[str, int] = {}
        for r in role_rows:
            try:
                for s in json.loads(r["required_skills"]):
                    demand[s] = demand.get(s, 0) + 1
            except Exception:
                pass
        supply_map = {r["name"].lower(): r["student_count"] for r in popular_skills}
        skill_shortages = sorted(
            [{"skill": k, "open_role_demand": v, "known_supply": supply_map.get(k.lower(), 0)} for k, v in demand.items()],
            key=lambda x: (x["known_supply"] - x["open_role_demand"], -x["open_role_demand"]),
        )[:8]

    return {
        "kpis": {
            "total_verified_users": total_verified,
            "admin_verified_identities": admin_verified,
            "active_projects": active_projects,
            "completed_projects": completed_projects,
            "interdisciplinary_teams": interdisciplinary_projects,
            "total_applications": total_applications,
            "accepted_applications": accepted_apps,
            "faculty_led_projects": faculty_projects,
            "open_moderation_reports": open_reports,
        },
        "school_participation": school_participation,
        "popular_skills": popular_skills,
        "skill_shortages": skill_shortages,
    }


@router.get("/verifications")
def list_pending_verifications(
    user: dict = Depends(require_roles(["DEPT_ADMIN", "UNIV_ADMIN"])),
):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT u.id AS user_id, u.full_name, u.email, u.role, u.status, u.is_minor, u.parental_consent_status,
                   ii.registration_number, ii.verification_level, ii.verification_notes,
                   sc.code AS school_code, ii.academic_year
            FROM users u
            JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            WHERE ii.verification_level IN ('EMAIL_ONLY', 'PENDING_ADMIN_REVIEW')
            ORDER BY CASE ii.verification_level WHEN 'PENDING_ADMIN_REVIEW' THEN 1 ELSE 2 END, u.created_at DESC
            """
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/verifications/{target_user_id}")
def decide_verification(
    target_user_id: int,
    approve: bool,
    notes: str = "",
    user: dict = Depends(require_roles(["DEPT_ADMIN", "UNIV_ADMIN"])),
):
    new_level = "ADMIN_VERIFIED" if approve else "REJECTED"
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute(
                """
                UPDATE institutional_identities
                SET verification_level = ?, verification_notes = ?, verified_by = ?, verified_at = ?
                WHERE user_id = ?
                """,
                (new_level, sanitize_text(notes, 500), user["id"], utc_now_iso(), target_user_id),
            )
            log_audit(conn, user["id"], f"IDENTITY_{new_level}", "USER", str(target_user_id), metadata={"notes": notes})
    return {"user_id": target_user_id, "verification_level": new_level}


@router.post("/users/{target_user_id}/status")
def update_user_status(
    target_user_id: int,
    new_status: str,
    reason: str = "",
    user: dict = Depends(require_roles(["UNIV_ADMIN", "MODERATOR"])),
):
    st = new_status.upper()
    if st not in ("ACTIVE", "SUSPENDED", "DEACTIVATED", "ALUMNI_ARCHIVED"):
        raise HTTPException(status_code=400, detail="Invalid user status.")
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute("UPDATE users SET status = ?, suspension_reason = ?, updated_at = ? WHERE id = ?", (st, sanitize_text(reason, 500), utc_now_iso(), target_user_id))
            if st in ("SUSPENDED", "DEACTIVATED"):
                conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ?", (utc_now_iso(), target_user_id))
            log_audit(conn, user["id"], f"USER_STATUS_{st}", "USER", str(target_user_id), metadata={"reason": reason})
    return {"user_id": target_user_id, "status": st}


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 50,
    user: dict = Depends(require_roles(["DEPT_ADMIN", "UNIV_ADMIN", "MODERATOR"])),
):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT al.*, u.full_name AS actor_name, u.role AS actor_role
            FROM audit_logs al
            LEFT JOIN users u ON u.id = al.actor_id
            ORDER BY al.id DESC LIMIT ?
            """,
            (min(limit, 200),),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/settings")
def get_platform_settings(user: dict = Depends(require_roles(["UNIV_ADMIN"]))):
    with db_session() as conn:
        rows = conn.execute("SELECT key, value, updated_at FROM platform_settings ORDER BY key").fetchall()
    return {"settings": {r["key"]: r["value"] for r in rows}}


@router.put("/settings/{key}")
def update_platform_setting(key: str, value: str, user: dict = Depends(require_roles(["UNIV_ADMIN"]))):
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute(
                "INSERT OR REPLACE INTO platform_settings (key, value, updated_by, updated_at) VALUES (?, ?, ?, ?)",
                (sanitize_text(key, 80), sanitize_text(value, 500), user["id"], utc_now_iso()),
            )
            log_audit(conn, user["id"], "SETTING_UPDATED", "SETTING", key, metadata={"value": value})
    return {"key": key, "value": value}


# ============================================================================
# DPDP ACT 2023 / RULES 2025 — DATA PRINCIPAL SELF-SERVICE RIGHTS
# ============================================================================
@router.get("/dpdp/my-data-export")
def dpdp_export_my_data(user: dict = Depends(get_current_user)):
    """DPDP Act Section 11: Right to access summary of personal data processed."""
    with db_session() as conn:
        u = dict(conn.execute("SELECT id, email, full_name, role, status, is_minor, parental_consent_status, created_at FROM users WHERE id = ?", (user["id"],)).fetchone())
        ident = conn.execute("SELECT registration_number, academic_year, graduation_year, verification_level FROM institutional_identities WHERE user_id = ?", (user["id"],)).fetchone()
        consents = [dict(r) for r in conn.execute("SELECT notice_version, purpose, granted, granted_at, withdrawn_at FROM dpdp_consents WHERE user_id = ?", (user["id"],)).fetchall()]
        apps = [dict(r) for r in conn.execute("SELECT id, project_id, role_id, status, created_at FROM applications WHERE applicant_id = ?", (user["id"],)).fetchall()]
        log_audit(conn, user["id"], "DPDP_DATA_EXPORTED", "USER", str(user["id"]))
    return {
        "dpdp_notice": "Export generated under Indian DPDP Act 2023 Section 11.",
        "account": u,
        "institutional_identity": dict(ident) if ident else None,
        "consents": consents,
        "applications": apps,
    }


@router.post("/dpdp/request-erasure")
def dpdp_request_erasure(user: dict = Depends(get_current_user)):
    """
    DPDP Act Section 12(3) Erasure + Rule 6(1)(e) 1-Year Audit Log Retention Compliance:
    Anonymizes user PII and deactivates account while preserving statutory audit trail integrity.
    """
    with db_session() as conn:
        now = utc_now_iso()
        anon_email = f"erased_{user['id']}@erased.local"
        with atomic_write(conn):
            conn.execute(
                """
                UPDATE users
                SET full_name = 'Erased User', email = ?, status = 'DEACTIVATED',
                    parent_guardian_email = NULL, updated_at = ?
                WHERE id = ?
                """,
                (anon_email, now, user["id"]),
            )
            conn.execute("UPDATE institutional_identities SET registration_number = NULL WHERE user_id = ?", (user["id"],))
            conn.execute(
                "UPDATE student_profiles SET bio = '', headline = '', github_url = '', linkedin_url = '', portfolio_url = '', show_in_directory = 0 WHERE user_id = ?",
                (user["id"],),
            )
            conn.execute("UPDATE dpdp_consents SET granted = 0, withdrawn_at = ? WHERE user_id = ?", (now, user["id"]))
            conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ?", (now, user["id"]))
            log_audit(conn, user["id"], "DPDP_ERASURE_COMPLETED", "USER", str(user["id"]))
    return {
        "erased": True,
        "note": "Personal profile identifiers erased and sessions revoked; anonymized security audit logs retained for 1 year per DPDP Rule 6(1)(e).",
    }
