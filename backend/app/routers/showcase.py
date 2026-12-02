import json
from fastapi import APIRouter, Depends, HTTPException
from ..database import atomic_write, db_session
from ..models.schemas import ShowcaseCreateRequest
from ..security import get_current_user, log_audit, require_roles, sanitize_text

router = APIRouter(prefix="/api/v1/showcase", tags=["showcase"])


@router.get("")
def list_showcase():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT ps.*, p.title, p.category, p.endorsement_status, sc.code AS school_code,
                   vf.full_name AS verified_by_faculty_name
            FROM project_showcases ps
            JOIN projects p ON p.id = ps.project_id
            LEFT JOIN academic_schools sc ON sc.id = p.school_id
            LEFT JOIN users vf ON vf.id = ps.verified_by_faculty_id
            ORDER BY ps.published_at DESC
            """
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            try:
                d["technologies_used"] = json.loads(d["technologies_used"]) if isinstance(d["technologies_used"], str) else d["technologies_used"]
            except Exception:
                d["technologies_used"] = []
            d["faculty_verified"] = bool(d["faculty_verified"])
            # Respect student privacy opt-out (show_showcase_credits)
            members = conn.execute(
                """
                SELECT u.id, u.full_name, sc.code AS school_code, tm.team_role
                FROM team_memberships tm
                JOIN users u ON u.id = tm.user_id
                LEFT JOIN student_profiles sp ON sp.user_id = u.id
                LEFT JOIN institutional_identities ii ON ii.user_id = u.id
                LEFT JOIN academic_schools sc ON sc.id = ii.school_id
                WHERE tm.project_id = ? AND tm.status = 'ACTIVE'
                  AND (sp.show_showcase_credits IS NULL OR sp.show_showcase_credits = 1)
                """,
                (r["project_id"],),
            ).fetchall()
            d["contributors"] = [dict(m) for m in members]
            items.append(d)
    return {"items": items}


@router.post("", status_code=201)
def publish_showcase(payload: ShowcaseCreateRequest, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        proj = conn.execute("SELECT owner_id FROM projects WHERE id = ?", (payload.project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if proj["owner_id"] != user["id"] and user["role"] != "UNIV_ADMIN":
            raise HTTPException(status_code=403, detail="Only the project owner can publish to the showcase.")
        with atomic_write(conn):
            conn.execute("UPDATE projects SET status = 'COMPLETED', stage = 'COMPLETED' WHERE id = ?", (payload.project_id,))
            cur = conn.execute(
                """
                INSERT OR REPLACE INTO project_showcases (
                    project_id, outcome_summary, deliverables_summary, technologies_used,
                    demo_video_url, github_url, publication_url, competition_awards
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.project_id,
                    sanitize_text(payload.outcome_summary, 2000),
                    sanitize_text(payload.deliverables_summary, 1500),
                    json.dumps([sanitize_text(t, 60) for t in payload.technologies_used]),
                    sanitize_text(payload.demo_video_url, 300),
                    sanitize_text(payload.github_url, 300),
                    sanitize_text(payload.publication_url, 300),
                    sanitize_text(payload.competition_awards, 500),
                ),
            )
            log_audit(conn, user["id"], "SHOWCASE_PUBLISHED", "SHOWCASE", str(payload.project_id))
    return {"id": cur.lastrowid, "project_id": payload.project_id}


@router.post("/{showcase_id}/verify")
def faculty_verify_showcase(
    showcase_id: int,
    user: dict = Depends(require_roles(["FACULTY", "DEPT_ADMIN", "UNIV_ADMIN"])),
):
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute(
                "UPDATE project_showcases SET faculty_verified = 1, verified_by_faculty_id = ? WHERE id = ?",
                (user["id"], showcase_id),
            )
            log_audit(conn, user["id"], "SHOWCASE_FACULTY_VERIFIED", "SHOWCASE", str(showcase_id))
    return {"verified": True, "verified_by": user["full_name"]}
