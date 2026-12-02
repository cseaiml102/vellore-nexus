from fastapi import APIRouter, Depends, HTTPException
from ..database import atomic_write, db_session
from ..models.schemas import WorkspaceMilestoneCreate, WorkspaceResourceCreate, WorkspaceTaskCreate
from ..security import get_current_user, log_audit, sanitize_text, utc_now_iso

router = APIRouter(prefix="/api/v1/workspaces", tags=["workspace"])


def _require_member(conn, project_id: int, user: dict) -> dict:
    mem = conn.execute(
        "SELECT * FROM team_memberships WHERE project_id = ? AND user_id = ? AND status = 'ACTIVE'",
        (project_id, user["id"]),
    ).fetchone()
    if mem:
        return dict(mem)
    if user["role"] == "UNIV_ADMIN":
        return {"team_role": "ADMIN", "user_id": user["id"]}
    raise HTTPException(status_code=403, detail="Only active team members can access this private workspace.")


@router.get("/{project_id}")
def get_workspace(project_id: int, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        _require_member(conn, project_id, user)
        proj = conn.execute("SELECT id, title, stage, status, github_repo_url, owner_id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")

        members = conn.execute(
            """
            SELECT tm.user_id, tm.team_role, tm.joined_at, u.full_name, u.role, sc.code AS school_code, pr.title AS role_title
            FROM team_memberships tm
            JOIN users u ON u.id = tm.user_id
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            LEFT JOIN project_roles pr ON pr.id = tm.role_id
            WHERE tm.project_id = ? AND tm.status = 'ACTIVE'
            """,
            (project_id,),
        ).fetchall()
        announcements = conn.execute(
            """
            SELECT wa.*, u.full_name AS author_name FROM workspace_announcements wa
            JOIN users u ON u.id = wa.author_id
            WHERE wa.project_id = ? ORDER BY wa.created_at DESC
            """,
            (project_id,),
        ).fetchall()
        discussions = conn.execute(
            """
            SELECT wd.*, u.full_name AS author_name FROM workspace_discussions wd
            JOIN users u ON u.id = wd.author_id
            WHERE wd.project_id = ? ORDER BY wd.created_at ASC LIMIT 100
            """,
            (project_id,),
        ).fetchall()
        milestones = conn.execute(
            "SELECT * FROM workspace_milestones WHERE project_id = ? ORDER BY due_date ASC, id ASC",
            (project_id,),
        ).fetchall()
        tasks = conn.execute(
            """
            SELECT wt.*, u.full_name AS assignee_name
            FROM workspace_tasks wt
            LEFT JOIN users u ON u.id = wt.assignee_id
            WHERE wt.project_id = ? ORDER BY wt.id DESC
            """,
            (project_id,),
        ).fetchall()
        resources = conn.execute(
            """
            SELECT wr.*, u.full_name AS added_by_name
            FROM workspace_resources wr
            JOIN users u ON u.id = wr.added_by
            WHERE wr.project_id = ? ORDER BY wr.created_at DESC
            """,
            (project_id,),
        ).fetchall()
        contributions = conn.execute(
            """
            SELECT wc.*, u.full_name AS user_name
            FROM workspace_contributions wc
            JOIN users u ON u.id = wc.user_id
            WHERE wc.project_id = ? ORDER BY wc.logged_at DESC LIMIT 50
            """,
            (project_id,),
        ).fetchall()

    return {
        "project": dict(proj),
        "members": [dict(m) for m in members],
        "announcements": [dict(a) for a in announcements],
        "discussions": [dict(d) for d in discussions],
        "milestones": [dict(m) for m in milestones],
        "tasks": [dict(t) for t in tasks],
        "resources": [dict(r) for r in resources],
        "contributions": [dict(c) for c in contributions],
    }


@router.post("/{project_id}/announcements", status_code=201)
def add_announcement(project_id: int, title: str, body: str, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        _require_member(conn, project_id, user)
        with atomic_write(conn):
            cur = conn.execute(
                "INSERT INTO workspace_announcements (project_id, author_id, title, body) VALUES (?, ?, ?, ?)",
                (project_id, user["id"], sanitize_text(title, 200), sanitize_text(body, 2000)),
            )
    return {"id": cur.lastrowid}


@router.post("/{project_id}/discussions", status_code=201)
def add_discussion(project_id: int, message: str, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        _require_member(conn, project_id, user)
        with atomic_write(conn):
            cur = conn.execute(
                "INSERT INTO workspace_discussions (project_id, author_id, message) VALUES (?, ?, ?)",
                (project_id, user["id"], sanitize_text(message, 2000)),
            )
    return {"id": cur.lastrowid}


@router.post("/{project_id}/milestones", status_code=201)
def add_milestone(project_id: int, payload: WorkspaceMilestoneCreate, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        _require_member(conn, project_id, user)
        with atomic_write(conn):
            cur = conn.execute(
                "INSERT INTO workspace_milestones (project_id, title, due_date) VALUES (?, ?, ?)",
                (project_id, sanitize_text(payload.title, 200), payload.due_date),
            )
    return {"id": cur.lastrowid}


@router.post("/{project_id}/tasks", status_code=201)
def add_task(project_id: int, payload: WorkspaceTaskCreate, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        _require_member(conn, project_id, user)
        with atomic_write(conn):
            cur = conn.execute(
                """
                INSERT INTO workspace_tasks (project_id, milestone_id, assignee_id, title, description, due_date, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (project_id, payload.milestone_id, payload.assignee_id, sanitize_text(payload.title, 200), sanitize_text(payload.description, 1000), payload.due_date, user["id"]),
            )
    return {"id": cur.lastrowid}


@router.patch("/{project_id}/tasks/{task_id}")
def update_task_status(project_id: int, task_id: int, status: str, user: dict = Depends(get_current_user)):
    st = status.upper()
    if st not in ("TODO", "IN_PROGRESS", "REVIEW", "DONE"):
        raise HTTPException(status_code=400, detail="Invalid task status.")
    with db_session() as conn:
        _require_member(conn, project_id, user)
        with atomic_write(conn):
            conn.execute("UPDATE workspace_tasks SET status = ? WHERE id = ? AND project_id = ?", (st, task_id, project_id))
    return {"id": task_id, "status": st}


@router.post("/{project_id}/resources", status_code=201)
def add_resource(project_id: int, payload: WorkspaceResourceCreate, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        _require_member(conn, project_id, user)
        with atomic_write(conn):
            cur = conn.execute(
                "INSERT INTO workspace_resources (project_id, added_by, title, url, resource_type) VALUES (?, ?, ?, ?, ?)",
                (project_id, user["id"], sanitize_text(payload.title, 160), sanitize_text(payload.url, 500), payload.resource_type.upper()),
            )
    return {"id": cur.lastrowid}


@router.post("/{project_id}/contributions", status_code=201)
def log_contribution(project_id: int, summary: str, hours_logged: float = 1.0, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        _require_member(conn, project_id, user)
        with atomic_write(conn):
            cur = conn.execute(
                "INSERT INTO workspace_contributions (project_id, user_id, summary, hours_logged) VALUES (?, ?, ?, ?)",
                (project_id, user["id"], sanitize_text(summary, 500), max(0.0, min(100.0, hours_logged))),
            )
    return {"id": cur.lastrowid}


@router.post("/{project_id}/leave")
def leave_project(project_id: int, new_owner_id: int | None = None, user: dict = Depends(get_current_user)):
    """Handles member departure and safe owner succession (reopening role vacancy if applicable)."""
    with db_session() as conn:
        with atomic_write(conn):
            mem = conn.execute(
                "SELECT * FROM team_memberships WHERE project_id = ? AND user_id = ? AND status = 'ACTIVE'",
                (project_id, user["id"]),
            ).fetchone()
            if not mem:
                raise HTTPException(status_code=404, detail="You are not an active member of this project.")

            now = utc_now_iso()
            if mem["team_role"] == "OWNER":
                other_members = conn.execute(
                    "SELECT user_id FROM team_memberships WHERE project_id = ? AND user_id != ? AND status = 'ACTIVE'",
                    (project_id, user["id"]),
                ).fetchall()
                if other_members:
                    successor = new_owner_id if new_owner_id and any(m["user_id"] == new_owner_id for m in other_members) else other_members[0]["user_id"]
                    conn.execute("UPDATE projects SET owner_id = ?, updated_at = ? WHERE id = ?", (successor, now, project_id))
                    conn.execute("UPDATE team_memberships SET team_role = 'OWNER' WHERE project_id = ? AND user_id = ?", (project_id, successor))
                else:
                    conn.execute("UPDATE projects SET status = 'ARCHIVED', updated_at = ? WHERE id = ?", (now, project_id))

            conn.execute(
                "UPDATE team_memberships SET status = 'DEPARTED', departed_at = ? WHERE id = ?",
                (now, mem["id"]),
            )
            if mem["role_id"]:
                conn.execute(
                    "UPDATE project_roles SET vacancies_filled = MAX(0, vacancies_filled - 1), is_open = 1 WHERE id = ?",
                    (mem["role_id"],),
                )
            log_audit(conn, user["id"], "TEAM_MEMBER_DEPARTED", "PROJECT", str(project_id))
    return {"departed": True}
