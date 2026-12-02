from fastapi import APIRouter, Depends, HTTPException
from ..database import atomic_write, db_session
from ..models.schemas import ModerationResolveRequest, ReportCreateRequest
from ..security import get_current_user, log_audit, require_roles, sanitize_text, utc_now_iso

router = APIRouter(prefix="/api/v1/moderation", tags=["moderation"])


@router.post("/reports", status_code=201)
def create_report(payload: ReportCreateRequest, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        with atomic_write(conn):
            cur = conn.execute(
                "INSERT INTO reports (reporter_id, target_type, target_id, reason, details) VALUES (?, ?, ?, ?, ?)",
                (
                    user["id"],
                    payload.target_type.upper(),
                    payload.target_id,
                    payload.reason.upper(),
                    sanitize_text(payload.details, 2000),
                ),
            )
            log_audit(conn, user["id"], "REPORT_CREATED", payload.target_type.upper(), str(payload.target_id))
    return {"id": cur.lastrowid, "status": "OPEN"}


@router.post("/reports/{report_id}/appeal")
def appeal_report(report_id: int, appeal_text: str, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        with atomic_write(conn):
            conn.execute(
                "UPDATE reports SET status = 'APPEALED', appeal_text = ? WHERE id = ?",
                (sanitize_text(appeal_text, 1500), report_id),
            )
            log_audit(conn, user["id"], "REPORT_APPEALED", "REPORT", str(report_id))
    return {"id": report_id, "status": "APPEALED"}


@router.get("/queue")
def list_moderation_queue(
    user: dict = Depends(require_roles(["MODERATOR", "DEPT_ADMIN", "UNIV_ADMIN"])),
):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT r.*, u.full_name AS reporter_name
            FROM reports r
            JOIN users u ON u.id = r.reporter_id
            ORDER BY CASE r.status WHEN 'OPEN' THEN 1 WHEN 'APPEALED' THEN 2 WHEN 'UNDER_REVIEW' THEN 3 ELSE 4 END, r.created_at DESC
            """
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/reports/{report_id}/resolve")
def resolve_report(
    report_id: int,
    payload: ModerationResolveRequest,
    user: dict = Depends(require_roles(["MODERATOR", "DEPT_ADMIN", "UNIV_ADMIN"])),
):
    with db_session() as conn:
        rep = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not rep:
            raise HTTPException(status_code=404, detail="Report not found.")
        now = utc_now_iso()
        with atomic_write(conn):
            conn.execute(
                "UPDATE reports SET status = ?, resolved_at = ? WHERE id = ?",
                (payload.status.upper(), now, report_id),
            )
            conn.execute(
                """
                INSERT INTO moderation_actions (report_id, moderator_id, action_type, target_type, target_id, rationale)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (report_id, user["id"], payload.action_type.upper(), rep["target_type"], rep["target_id"], sanitize_text(payload.rationale, 1000)),
            )
            if payload.action_type.upper() == "REMOVE_PROJECT" and rep["target_type"] == "PROJECT":
                conn.execute("UPDATE projects SET status = 'REMOVED_MODERATION' WHERE id = ?", (rep["target_id"],))
            elif payload.action_type.upper() == "SUSPEND_USER" and rep["target_type"] == "USER":
                conn.execute("UPDATE users SET status = 'SUSPENDED', suspension_reason = ? WHERE id = ?", (sanitize_text(payload.rationale, 500), rep["target_id"]))
                conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ?", (now, rep["target_id"]))
            log_audit(conn, user["id"], f"MODERATION_{payload.action_type.upper()}", rep["target_type"], str(rep["target_id"]), metadata={"report_id": report_id})
    return {"resolved": True, "report_id": report_id}
