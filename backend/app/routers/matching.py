import json
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from .. import config
from ..database import db_session
from ..matching import analyze_missing_skills, recommend_candidates_for_role, recommend_projects_for_user
from ..security import get_current_user

router = APIRouter(prefix="/api/v1/matching", tags=["matching"])


def _is_ai_enabled(conn, override: bool | None = None) -> bool:
    if override is not None:
        return override
    if not config.AI_MATCHING_ENABLED:
        return False
    row = conn.execute("SELECT value FROM platform_settings WHERE key='ai_matching_enabled'").fetchone()
    return (row["value"].lower() == "true") if row else True


@router.get("/projects")
def recommended_projects(
    limit: int = Query(8, ge=1, le=20),
    force_fallback: bool = False,
    user: dict = Depends(get_current_user),
):
    with db_session() as conn:
        sp = conn.execute("SELECT * FROM student_profiles WHERE user_id = ?", (user["id"],)).fetchone()
        skills = [
            r["name"]
            for r in conn.execute(
                "SELECT s.name FROM user_skills us JOIN skills s ON s.id = us.skill_id WHERE us.user_id = ?",
                (user["id"],),
            ).fetchall()
        ]
        profile = dict(sp) if sp else {}
        profile["skills"] = skills
        profile["school_code"] = user.get("school_code") or ""

        rows = conn.execute(
            """
            SELECT p.* FROM projects p
            WHERE p.status = 'OPEN'
              AND p.visibility != 'INVITATION_ONLY'
              AND p.owner_id != ?
              AND (p.application_deadline IS NULL OR p.application_deadline >= ?)
            """,
            (user["id"], date.today().isoformat()),
        ).fetchall()
        candidates = []
        for r in rows:
            p = dict(r)
            p["roles"] = [dict(x) for x in conn.execute("SELECT * FROM project_roles WHERE project_id = ?", (r["id"],)).fetchall()]
            candidates.append(p)

        ai_on = _is_ai_enabled(conn, override=(False if force_fallback else None))
    return recommend_projects_for_user(profile, candidates, ai_enabled=ai_on, limit=limit)


@router.get("/roles/{role_id}/candidates")
def recommended_candidates(
    role_id: int,
    limit: int = Query(8, ge=1, le=20),
    force_fallback: bool = False,
    user: dict = Depends(get_current_user),
):
    with db_session() as conn:
        role = conn.execute("SELECT * FROM project_roles WHERE id = ?", (role_id,)).fetchone()
        if not role:
            raise HTTPException(status_code=404, detail="Role not found.")
        proj = conn.execute("SELECT * FROM projects WHERE id = ?", (role["project_id"],)).fetchone()
        if proj["owner_id"] != user["id"] and user["role"] not in ("UNIV_ADMIN", "FACULTY"):
            raise HTTPException(status_code=403, detail="Only the project owner or faculty can view candidate recommendations.")

        rows = conn.execute(
            """
            SELECT u.id, u.full_name, u.role, sc.code AS school_code,
                   sp.headline, sp.bio, sp.research_interests, sp.availability_hours_week
            FROM users u
            JOIN student_profiles sp ON sp.user_id = u.id
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            WHERE u.status = 'ACTIVE' AND sp.open_to_collaboration = 1 AND sp.show_in_directory = 1
              AND u.id != ?
              AND NOT EXISTS (SELECT 1 FROM team_memberships tm WHERE tm.project_id = ? AND tm.user_id = ? AND tm.status = 'ACTIVE')
            """,
            (proj["owner_id"], proj["id"], proj["owner_id"]),
        ).fetchall()
        candidates = []
        for r in rows:
            d = dict(r)
            d["skills"] = [
                s["name"]
                for s in conn.execute(
                    "SELECT s.name FROM user_skills us JOIN skills s ON s.id = us.skill_id WHERE us.user_id = ?",
                    (r["id"],),
                ).fetchall()
            ]
            candidates.append(d)
        ai_on = _is_ai_enabled(conn, override=(False if force_fallback else None))
    return recommend_candidates_for_role(dict(role), dict(proj), candidates, ai_enabled=ai_on, limit=limit)


@router.get("/projects/{project_id}/skill-gaps")
def project_skill_gaps(project_id: int, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        roles = [dict(r) for r in conn.execute("SELECT * FROM project_roles WHERE project_id = ?", (project_id,)).fetchall()]
        if not roles:
            return {"required_count": 0, "covered_skills": [], "missing_skills": [], "coverage_pct": 100.0}
        member_skills = [
            r["name"]
            for r in conn.execute(
                """
                SELECT DISTINCT s.name
                FROM team_memberships tm
                JOIN user_skills us ON us.user_id = tm.user_id
                JOIN skills s ON s.id = us.skill_id
                WHERE tm.project_id = ? AND tm.status = 'ACTIVE'
                """,
                (project_id,),
            ).fetchall()
        ]
    return analyze_missing_skills(roles, member_skills)
