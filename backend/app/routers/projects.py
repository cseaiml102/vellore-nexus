import json
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from ..database import atomic_write, db_session
from ..models.schemas import ProjectCreateRequest, ProjectUpdateRequest, SavedSearchRequest
from ..security import get_current_user, get_optional_user, log_audit, sanitize_text, utc_now_iso

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


def _jload(raw, default):
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw) if raw else default
    except Exception:
        return default


def _load_project_roles(conn, project_id: int) -> list[dict]:
    roles = conn.execute("SELECT * FROM project_roles WHERE project_id = ? ORDER BY id ASC", (project_id,)).fetchall()
    out = []
    for r in roles:
        qs = conn.execute(
            "SELECT id, question_text, is_required FROM screening_questions WHERE role_id = ? ORDER BY sort_order, id",
            (r["id"],),
        ).fetchall()
        out.append({
            "id": r["id"],
            "project_id": r["project_id"],
            "title": r["title"],
            "description": r["description"],
            "vacancies_total": r["vacancies_total"],
            "vacancies_filled": r["vacancies_filled"],
            "vacancies_remaining": max(0, r["vacancies_total"] - r["vacancies_filled"]),
            "required_skills": _jload(r["required_skills"], []),
            "preferred_schools": _jload(r["preferred_schools"], []),
            "experience_level": r["experience_level"],
            "is_open": bool(r["is_open"]) and r["vacancies_filled"] < r["vacancies_total"],
            "screening_questions": [dict(q) for q in qs],
        })
    return out


def _serialize_project(conn, row, viewer: Optional[dict] = None, include_roles: bool = True) -> dict:
    p = dict(row)
    p["domains"] = _jload(p.get("domains"), [])
    p["objectives"] = _jload(p.get("objectives"), [])
    p["expected_deliverables"] = _jload(p.get("expected_deliverables"), [])
    p["supporting_links"] = _jload(p.get("supporting_links"), [])
    p["beginner_friendly"] = bool(p.get("beginner_friendly"))

    today_str = date.today().isoformat()
    deadline = p.get("application_deadline")
    p["is_expired"] = bool(deadline and deadline < today_str)

    # Visibility & Idea Protection enforcement on the server
    is_owner_or_member = False
    has_applied = False
    is_admin = bool(viewer and viewer["role"] in ("UNIV_ADMIN", "DEPT_ADMIN", "MODERATOR"))
    if viewer:
        if viewer["id"] == p["owner_id"] or viewer["id"] == p.get("mentor_id"):
            is_owner_or_member = True
        else:
            mem = conn.execute(
                "SELECT id FROM team_memberships WHERE project_id = ? AND user_id = ? AND status = 'ACTIVE'",
                (p["id"], viewer["id"]),
            ).fetchone()
            if mem:
                is_owner_or_member = True
            app_row = conn.execute(
                "SELECT id FROM applications WHERE project_id = ? AND applicant_id = ?",
                (p["id"], viewer["id"]),
            ).fetchone()
            has_applied = bool(app_row)

    vis = p.get("visibility", "VERIFIED_UNIVERSITY")
    p["details_restricted"] = False
    if not (is_owner_or_member or is_admin):
        if vis == "ACCEPTED_TEAM_ONLY" or (vis == "INVITATION_ONLY"):
            p["detailed_description"] = "[Protected] Detailed project specifications are restricted to accepted team members."
            p["problem_statement"] = "[Protected]"
            p["proposed_solution"] = "[Protected]"
            p["supporting_links"] = []
            p["details_restricted"] = True
        elif vis == "APPLICATION_ONLY" and not has_applied:
            p["proposed_solution"] = "[Protected] Submit an application to unlock full technical details."
            p["supporting_links"] = []
            p["details_restricted"] = True
        elif vis == "LIMITED_SUMMARY" and not viewer:
            p["detailed_description"] = "[Sign in with verified VIT identity to view full details.]"
            p["details_restricted"] = True

    if include_roles:
        roles = _load_project_roles(conn, p["id"])
        p["roles"] = roles
        p["open_vacancies"] = sum(r["vacancies_remaining"] for r in roles if r["is_open"])
    return p


@router.get("")
def list_projects(
    q: Optional[str] = None,
    category: Optional[str] = None,
    school: Optional[str] = None,
    skill: Optional[str] = None,
    domain: Optional[str] = None,
    stage: Optional[str] = None,
    work_mode: Optional[str] = None,
    endorsement: Optional[str] = None,
    beginner_friendly: Optional[bool] = None,
    faculty_only: bool = False,
    max_hours: Optional[int] = None,
    include_expired: bool = False,
    include_closed: bool = False,
    mine: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(18, ge=1, le=50),
    viewer: Optional[dict] = Depends(get_optional_user),
):
    where = ["p.status != 'REMOVED_MODERATION'"]
    params: list = []

    if mine:
        if not viewer:
            raise HTTPException(status_code=401, detail="Authentication required.")
        where.append("(p.owner_id = ? OR EXISTS (SELECT 1 FROM team_memberships tm WHERE tm.project_id = p.id AND tm.user_id = ? AND tm.status = 'ACTIVE'))")
        params.extend([viewer["id"], viewer["id"]])
    else:
        if not include_closed:
            where.append("p.status = 'OPEN'")
        else:
            where.append("p.status != 'DRAFT'")
        if not include_expired:
            where.append("(p.application_deadline IS NULL OR p.application_deadline >= ?)")
            params.append(date.today().isoformat())
        # Hide invitation-only projects from public browse unless viewer is owner/member/admin
        if not viewer or viewer["role"] not in ("UNIV_ADMIN", "MODERATOR"):
            where.append("p.visibility != 'INVITATION_ONLY'")

    if q and q.strip():
        # Safe FTS5 query fallback to LIKE
        clean_q = q.strip().replace('"', "")
        where.append("(p.title LIKE ? OR p.short_summary LIKE ? OR p.detailed_description LIKE ? OR p.domains LIKE ?)")
        like = f"%{clean_q}%"
        params.extend([like, like, like, like])
    if category:
        where.append("p.category = ?")
        params.append(category.upper())
    if school:
        where.append("(sc.code = ? OR EXISTS (SELECT 1 FROM project_roles pr WHERE pr.project_id = p.id AND pr.preferred_schools LIKE ?))")
        params.extend([school.upper(), f'%"{school.upper()}"%'])
    if skill:
        where.append("EXISTS (SELECT 1 FROM project_roles pr WHERE pr.project_id = p.id AND LOWER(pr.required_skills) LIKE ?)")
        params.append(f"%{skill.strip().lower()}%")
    if domain:
        where.append("LOWER(p.domains) LIKE ?")
        params.append(f"%{domain.strip().lower()}%")
    if stage:
        where.append("p.stage = ?")
        params.append(stage.upper())
    if work_mode:
        where.append("p.work_mode = ?")
        params.append(work_mode.upper())
    if endorsement:
        where.append("p.endorsement_status = ?")
        params.append(endorsement.upper())
    if beginner_friendly:
        where.append("p.beginner_friendly = 1")
    if faculty_only:
        where.append("p.endorsement_status IN ('FACULTY_SUPERVISED', 'INSTITUTION_FUNDED', 'VIT_TBI_INCUBATED')")
    if max_hours is not None:
        where.append("p.weekly_commitment_hours <= ?")
        params.append(max_hours)

    where_sql = " AND ".join(where)
    offset = (page - 1) * page_size

    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*) FROM projects p
            LEFT JOIN academic_schools sc ON sc.id = p.school_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT p.*, u.full_name AS owner_name, u.role AS owner_role,
                   sc.code AS school_code, sc.name AS school_name,
                   rc.code AS research_centre_code, rc.name AS research_centre_name
            FROM projects p
            JOIN users u ON u.id = p.owner_id
            LEFT JOIN academic_schools sc ON sc.id = p.school_id
            LEFT JOIN research_centres rc ON rc.id = p.research_centre_id
            WHERE {where_sql}
            ORDER BY p.created_at DESC, p.id DESC
            LIMIT ? OFFSET ?
            """,
            params + [page_size, offset],
        ).fetchall()
        items = [_serialize_project(conn, r, viewer=viewer, include_roles=True) for r in rows]

    return {"total": total, "page": page, "page_size": page_size, "items": items}


@router.post("", status_code=201)
def create_project(payload: ProjectCreateRequest, user: dict = Depends(get_current_user)):
    # Enforce institutional endorsement honesty: students cannot self-assign INSTITUTION_FUNDED / FACULTY_SUPERVISED
    endorsement = payload.endorsement_status.upper()
    if user["role"] not in ("FACULTY", "DEPT_ADMIN", "UNIV_ADMIN"):
        if endorsement in ("FACULTY_SUPERVISED", "INSTITUTION_FUNDED", "VIT_TBI_INCUBATED"):
            endorsement = "INDEPENDENT_STUDENT"

    with db_session() as conn:
        school_id = user.get("school_id")
        if payload.school_code:
            sc = conn.execute("SELECT id FROM academic_schools WHERE code = ?", (payload.school_code.upper(),)).fetchone()
            if sc:
                school_id = sc["id"]
        rc_id = None
        if payload.research_centre_code:
            rc = conn.execute("SELECT id FROM research_centres WHERE code = ?", (payload.research_centre_code.upper(),)).fetchone()
            if rc:
                rc_id = rc["id"]

        with atomic_write(conn):
            cur = conn.execute(
                """
                INSERT INTO projects (
                    owner_id, title, short_summary, detailed_description, problem_statement, proposed_solution,
                    category, domains, objectives, expected_deliverables, stage, total_team_size,
                    beginner_friendly, weekly_commitment_hours, duration_weeks, application_deadline,
                    competition_deadline, work_mode, project_location, lab_equipment_required,
                    mentor_id, mentor_name_external, endorsement_status, visibility, ip_expectations,
                    compensation_status, supporting_links, github_repo_url, status, school_id, research_centre_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user["id"],
                    sanitize_text(payload.title, 200),
                    sanitize_text(payload.short_summary, 500),
                    sanitize_text(payload.detailed_description, 5000),
                    sanitize_text(payload.problem_statement, 3000),
                    sanitize_text(payload.proposed_solution, 3000),
                    payload.category.upper(),
                    json.dumps([sanitize_text(d, 60) for d in payload.domains]),
                    json.dumps([sanitize_text(o, 200) for o in payload.objectives]),
                    json.dumps([sanitize_text(d, 200) for d in payload.expected_deliverables]),
                    payload.stage.upper(),
                    payload.total_team_size,
                    1 if payload.beginner_friendly else 0,
                    payload.weekly_commitment_hours,
                    payload.duration_weeks,
                    payload.application_deadline,
                    payload.competition_deadline,
                    payload.work_mode.upper(),
                    sanitize_text(payload.project_location, 160),
                    sanitize_text(payload.lab_equipment_required, 500),
                    payload.mentor_id,
                    sanitize_text(payload.mentor_name_external, 160),
                    endorsement,
                    payload.visibility.upper(),
                    sanitize_text(payload.ip_expectations, 1000),
                    payload.compensation_status.upper(),
                    json.dumps(payload.supporting_links[:10]),
                    sanitize_text(payload.github_repo_url, 300),
                    payload.status.upper() if payload.status.upper() in ("DRAFT", "OPEN") else "OPEN",
                    school_id,
                    rc_id,
                ),
            )
            project_id = cur.lastrowid

            # Add owner to team_memberships
            conn.execute(
                "INSERT INTO team_memberships (project_id, user_id, team_role, status) VALUES (?, ?, 'OWNER', 'ACTIVE')",
                (project_id, user["id"]),
            )

            # Create roles and screening questions
            for r in payload.roles:
                rcur = conn.execute(
                    """
                    INSERT INTO project_roles (
                        project_id, title, description, vacancies_total, required_skills, preferred_schools, experience_level
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        project_id,
                        sanitize_text(r.title, 160),
                        sanitize_text(r.description, 2000),
                        r.vacancies_total,
                        json.dumps([sanitize_text(s, 60) for s in r.required_skills]),
                        json.dumps([s.upper() for s in r.preferred_schools]),
                        r.experience_level.upper(),
                    ),
                )
                role_id = rcur.lastrowid
                for idx, qtext in enumerate(r.screening_questions[:5]):
                    if qtext.strip():
                        conn.execute(
                            "INSERT INTO screening_questions (role_id, question_text, is_required, sort_order) VALUES (?, ?, 1, ?)",
                            (role_id, sanitize_text(qtext, 400), idx),
                        )

            log_audit(conn, user["id"], "PROJECT_CREATED", "PROJECT", str(project_id), metadata={"title": payload.title})

    return get_project_detail(project_id, viewer=user)


@router.get("/bookmarks")
def list_bookmarks(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT p.*, u.full_name AS owner_name, u.role AS owner_role,
                   sc.code AS school_code, sc.name AS school_name
            FROM saved_projects sp
            JOIN projects p ON p.id = sp.project_id
            JOIN users u ON u.id = p.owner_id
            LEFT JOIN academic_schools sc ON sc.id = p.school_id
            WHERE sp.user_id = ?
            ORDER BY sp.created_at DESC
            """,
            (user["id"],),
        ).fetchall()
        items = [_serialize_project(conn, r, viewer=user, include_roles=True) for r in rows]
    return {"items": items}


@router.get("/saved-searches")
def list_saved_searches(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, name, filter_json, created_at FROM saved_searches WHERE user_id = ? ORDER BY created_at DESC",
            (user["id"],),
        ).fetchall()
    return {"items": [{"id": r["id"], "name": r["name"], "filters": _jload(r["filter_json"], {}), "created_at": r["created_at"]} for r in rows]}


@router.post("/saved-searches", status_code=201)
def create_saved_search(payload: SavedSearchRequest, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        with atomic_write(conn):
            cur = conn.execute(
                "INSERT INTO saved_searches (user_id, name, filter_json) VALUES (?, ?, ?)",
                (user["id"], sanitize_text(payload.name, 120), json.dumps(payload.filters)),
            )
    return {"id": cur.lastrowid, "name": payload.name, "filters": payload.filters}


@router.get("/{project_id}")
def get_project_detail(project_id: int, viewer: Optional[dict] = Depends(get_optional_user)):
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT p.*, u.full_name AS owner_name, u.role AS owner_role,
                   sc.code AS school_code, sc.name AS school_name,
                   rc.code AS research_centre_code, rc.name AS research_centre_name
            FROM projects p
            JOIN users u ON u.id = p.owner_id
            LEFT JOIN academic_schools sc ON sc.id = p.school_id
            LEFT JOIN research_centres rc ON rc.id = p.research_centre_id
            WHERE p.id = ?
            """,
            (project_id,),
        ).fetchone()
        if not row or row["status"] == "REMOVED_MODERATION":
            raise HTTPException(status_code=404, detail="Project not found.")

        # Block unauthorized access to INVITATION_ONLY projects
        if row["visibility"] == "INVITATION_ONLY":
            allowed = False
            if viewer:
                if viewer["id"] == row["owner_id"] or viewer["role"] in ("UNIV_ADMIN", "MODERATOR"):
                    allowed = True
                else:
                    mem = conn.execute(
                        "SELECT id FROM team_memberships WHERE project_id = ? AND user_id = ? AND status = 'ACTIVE'",
                        (project_id, viewer["id"]),
                    ).fetchone()
                    inv = conn.execute(
                        "SELECT id FROM invitations WHERE project_id = ? AND invitee_id = ? AND status = 'PENDING'",
                        (project_id, viewer["id"]),
                    ).fetchone()
                    allowed = bool(mem or inv)
            if not allowed:
                raise HTTPException(status_code=403, detail="This project is invitation-only.")

        data = _serialize_project(conn, row, viewer=viewer, include_roles=True)
        members = conn.execute(
            """
            SELECT tm.user_id, tm.team_role, tm.joined_at, u.full_name, u.role,
                   sc.code AS school_code, pr.title AS role_title
            FROM team_memberships tm
            JOIN users u ON u.id = tm.user_id
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            LEFT JOIN project_roles pr ON pr.id = tm.role_id
            WHERE tm.project_id = ? AND tm.status = 'ACTIVE'
            ORDER BY CASE tm.team_role WHEN 'OWNER' THEN 1 WHEN 'MENTOR' THEN 2 WHEN 'CO_LEAD' THEN 3 ELSE 4 END
            """,
            (project_id,),
        ).fetchall()
        data["team_members"] = [dict(m) for m in members]
        data["is_bookmarked"] = False
        if viewer:
            bm = conn.execute(
                "SELECT 1 FROM saved_projects WHERE user_id = ? AND project_id = ?",
                (viewer["id"], project_id),
            ).fetchone()
            data["is_bookmarked"] = bool(bm)
    return data


@router.patch("/{project_id}")
def update_project(project_id: int, payload: ProjectUpdateRequest, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        proj = conn.execute("SELECT owner_id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if proj["owner_id"] != user["id"] and user["role"] not in ("UNIV_ADMIN", "MODERATOR"):
            raise HTTPException(status_code=403, detail="Only the project owner can edit this project.")

        updates = {}
        for field in ("title", "short_summary", "detailed_description", "stage", "status", "visibility", "application_deadline", "github_repo_url"):
            val = getattr(payload, field)
            if val is not None:
                updates[field] = sanitize_text(val, 5000) if field in ("title", "short_summary", "detailed_description", "github_repo_url") else val
        if updates:
            updates["updated_at"] = utc_now_iso()
            cols = ", ".join(f"{k} = ?" for k in updates)
            with atomic_write(conn):
                conn.execute(f"UPDATE projects SET {cols} WHERE id = ?", list(updates.values()) + [project_id])
                log_audit(conn, user["id"], "PROJECT_UPDATED", "PROJECT", str(project_id), metadata=updates)
    return get_project_detail(project_id, viewer=user)


@router.post("/{project_id}/duplicate", status_code=201)
def duplicate_project(project_id: int, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        proj = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if proj["owner_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the owner can duplicate a project.")
        roles = conn.execute("SELECT * FROM project_roles WHERE project_id = ?", (project_id,)).fetchall()
        with atomic_write(conn):
            cur = conn.execute(
                """
                INSERT INTO projects (
                    owner_id, title, short_summary, detailed_description, problem_statement, proposed_solution,
                    category, domains, objectives, expected_deliverables, stage, total_team_size,
                    beginner_friendly, weekly_commitment_hours, duration_weeks, work_mode, project_location,
                    endorsement_status, visibility, ip_expectations, compensation_status, status, school_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'IDEATION', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?)
                """,
                (
                    user["id"], f"{proj['title']} (Copy)", proj["short_summary"], proj["detailed_description"],
                    proj["problem_statement"], proj["proposed_solution"], proj["category"], proj["domains"],
                    proj["objectives"], proj["expected_deliverables"], proj["total_team_size"],
                    proj["beginner_friendly"], proj["weekly_commitment_hours"], proj["duration_weeks"],
                    proj["work_mode"], proj["project_location"], proj["endorsement_status"],
                    proj["visibility"], proj["ip_expectations"], proj["compensation_status"], proj["school_id"],
                ),
            )
            new_id = cur.lastrowid
            conn.execute(
                "INSERT INTO team_memberships (project_id, user_id, team_role, status) VALUES (?, ?, 'OWNER', 'ACTIVE')",
                (new_id, user["id"]),
            )
            for r in roles:
                conn.execute(
                    """
                    INSERT INTO project_roles (project_id, title, description, vacancies_total, required_skills, preferred_schools, experience_level)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (new_id, r["title"], r["description"], r["vacancies_total"], r["required_skills"], r["preferred_schools"], r["experience_level"]),
                )
    return get_project_detail(new_id, viewer=user)


@router.post("/{project_id}/bookmark")
def toggle_bookmark(project_id: int, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        exists = conn.execute(
            "SELECT 1 FROM saved_projects WHERE user_id = ? AND project_id = ?",
            (user["id"], project_id),
        ).fetchone()
        with atomic_write(conn):
            if exists:
                conn.execute("DELETE FROM saved_projects WHERE user_id = ? AND project_id = ?", (user["id"], project_id))
                return {"bookmarked": False}
            conn.execute("INSERT INTO saved_projects (user_id, project_id) VALUES (?, ?)", (user["id"], project_id))
            return {"bookmarked": True}
