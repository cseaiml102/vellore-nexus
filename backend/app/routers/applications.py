import json
from datetime import date
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from .. import config
from ..database import atomic_write, db_session
from ..models.schemas import ApplicationCreateRequest, ApplicationStatusUpdate, InvitationCreateRequest
from ..security import get_current_user, log_audit, sanitize_text, utc_now_iso, validate_upload_bytes

router = APIRouter(prefix="/api/v1/applications", tags=["applications"])

VALID_STATUSES = {
    "SUBMITTED", "UNDER_REVIEW", "SHORTLISTED", "DISCUSSION_REQUESTED",
    "ACCEPTED", "REJECTED", "WAITLISTED", "WITHDRAWN",
}


def _notify(conn, user_id: int, category: str, title: str, body: str, link_url: str = "") -> None:
    conn.execute(
        "INSERT INTO notifications (user_id, category, title, body, link_url) VALUES (?, ?, ?, ?, ?)",
        (user_id, category, title, body, link_url),
    )


@router.post("", status_code=201)
def submit_application(payload: ApplicationCreateRequest, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        role = conn.execute(
            """
            SELECT pr.*, p.owner_id, p.title AS project_title, p.status AS project_status, p.application_deadline
            FROM project_roles pr
            JOIN projects p ON p.id = pr.project_id
            WHERE pr.id = ?
            """,
            (payload.role_id,),
        ).fetchone()
        if not role:
            raise HTTPException(status_code=404, detail="Project role not found.")
        if role["project_status"] != "OPEN":
            raise HTTPException(status_code=400, detail="This project is not currently accepting applications.")
        if role["application_deadline"] and role["application_deadline"] < date.today().isoformat():
            raise HTTPException(status_code=400, detail="The application deadline for this project has passed.")
        if not role["is_open"] or role["vacancies_filled"] >= role["vacancies_total"]:
            raise HTTPException(status_code=400, detail="This role has no remaining vacancies.")
        if role["owner_id"] == user["id"]:
            raise HTTPException(status_code=400, detail="You cannot apply to your own project.")

        dup = conn.execute(
            "SELECT id FROM applications WHERE role_id = ? AND applicant_id = ?",
            (payload.role_id, user["id"]),
        ).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail="You have already applied for this role.")

        with atomic_write(conn):
            cur = conn.execute(
                """
                INSERT INTO applications (
                    project_id, role_id, applicant_id, statement_of_interest,
                    relevant_experience, availability_hours, status
                ) VALUES (?, ?, ?, ?, ?, ?, 'SUBMITTED')
                """,
                (
                    role["project_id"],
                    payload.role_id,
                    user["id"],
                    sanitize_text(payload.statement_of_interest, 3000),
                    sanitize_text(payload.relevant_experience, 2000),
                    payload.availability_hours,
                ),
            )
            app_id = cur.lastrowid
            for ans in payload.answers:
                qid = ans.get("question_id")
                atext = sanitize_text(str(ans.get("answer_text", "")), 1000)
                if qid and atext:
                    conn.execute(
                        "INSERT INTO application_answers (application_id, question_id, answer_text) VALUES (?, ?, ?)",
                        (app_id, int(qid), atext),
                    )
            _notify(
                conn,
                role["owner_id"],
                "APPLICATION",
                f"New application for {role['title']}",
                f"{user['full_name']} applied for '{role['title']}' in {role['project_title']}.",
                f"#/projects/{role['project_id']}/applicants",
            )
            log_audit(conn, user["id"], "APPLICATION_SUBMITTED", "APPLICATION", str(app_id))

    return {"id": app_id, "project_id": role["project_id"], "role_id": payload.role_id, "status": "SUBMITTED"}


@router.post("/{application_id}/attachment")
async def upload_application_attachment(
    application_id: int,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    raw = await file.read()
    ok, ext_or_err = validate_upload_bytes(file.filename or "", raw)
    if not ok:
        raise HTTPException(status_code=400, detail=ext_or_err)

    with db_session() as conn:
        app_row = conn.execute("SELECT applicant_id FROM applications WHERE id = ?", (application_id,)).fetchone()
        if not app_row:
            raise HTTPException(status_code=404, detail="Application not found.")
        if app_row["applicant_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Not authorized to attach files to this application.")

        safe_name = f"app_{application_id}_user_{user['id']}{ext_or_err}"
        dest = config.UPLOAD_DIR / safe_name
        dest.write_bytes(raw)
        with atomic_write(conn):
            conn.execute("UPDATE applications SET attachment_filename = ? WHERE id = ?", (safe_name, application_id))
            log_audit(conn, user["id"], "ATTACHMENT_UPLOADED", "APPLICATION", str(application_id), metadata={"file": safe_name})
    return {"uploaded": True, "filename": safe_name}


@router.get("/mine")
def my_applications(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT a.*, p.title AS project_title, p.category, pr.title AS role_title,
                   u.full_name AS owner_name
            FROM applications a
            JOIN projects p ON p.id = a.project_id
            JOIN project_roles pr ON pr.id = a.role_id
            JOIN users u ON u.id = p.owner_id
            WHERE a.applicant_id = ?
            ORDER BY a.created_at DESC
            """,
            (user["id"],),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/project/{project_id}")
def project_applications(project_id: int, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        proj = conn.execute("SELECT owner_id, mentor_id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if user["id"] not in (proj["owner_id"], proj["mentor_id"]) and user["role"] not in ("UNIV_ADMIN", "MODERATOR"):
            raise HTTPException(status_code=403, detail="Only the project owner or mentor can review applicants.")

        rows = conn.execute(
            """
            SELECT a.*, u.full_name AS applicant_name, u.role AS applicant_role,
                   sc.code AS school_code, ii.academic_year, ii.verification_level,
                   pr.title AS role_title, pr.vacancies_total, pr.vacancies_filled,
                   sp.headline, sp.availability_hours_week, sp.github_url
            FROM applications a
            JOIN users u ON u.id = a.applicant_id
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            LEFT JOIN student_profiles sp ON sp.user_id = u.id
            JOIN project_roles pr ON pr.id = a.role_id
            WHERE a.project_id = ?
            ORDER BY a.created_at DESC
            """,
            (project_id,),
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            skills = conn.execute(
                "SELECT s.name FROM user_skills us JOIN skills s ON s.id = us.skill_id WHERE us.user_id = ?",
                (r["applicant_id"],),
            ).fetchall()
            d["applicant_skills"] = [s["name"] for s in skills]
            answers = conn.execute(
                """
                SELECT sq.question_text, aa.answer_text
                FROM application_answers aa
                JOIN screening_questions sq ON sq.id = aa.question_id
                WHERE aa.application_id = ?
                """,
                (r["id"],),
            ).fetchall()
            d["answers"] = [dict(a) for a in answers]
            items.append(d)
    return {"items": items}


@router.patch("/{application_id}/status")
def update_application_status(
    application_id: int,
    payload: ApplicationStatusUpdate,
    user: dict = Depends(get_current_user),
):
    new_status = payload.status.upper()
    if new_status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid application status.")

    with db_session() as conn:
        # CONCURRENCY-SAFE DECISION: Acquire write lock immediately before reading vacancy count!
        with atomic_write(conn):
            app_row = conn.execute(
                """
                SELECT a.*, p.owner_id, p.mentor_id, p.title AS project_title,
                       pr.title AS role_title, pr.vacancies_total, pr.vacancies_filled, pr.is_open
                FROM applications a
                JOIN projects p ON p.id = a.project_id
                JOIN project_roles pr ON pr.id = a.role_id
                WHERE a.id = ?
                """,
                (application_id,),
            ).fetchone()
            if not app_row:
                raise HTTPException(status_code=404, detail="Application not found.")

            # Applicant can only WITHDRAW their own application
            if new_status == "WITHDRAWN":
                if app_row["applicant_id"] != user["id"]:
                    raise HTTPException(status_code=403, detail="Only the applicant can withdraw an application.")
                if app_row["status"] == "ACCEPTED":
                    raise HTTPException(status_code=400, detail="Cannot withdraw an already accepted application; use team departure instead.")
            else:
                if user["id"] not in (app_row["owner_id"], app_row["mentor_id"]) and user["role"] != "UNIV_ADMIN":
                    raise HTTPException(status_code=403, detail="Only the project owner can update applicant status.")

            if app_row["status"] == "WITHDRAWN":
                raise HTTPException(status_code=400, detail="Cannot modify a withdrawn application.")

            now = utc_now_iso()
            if new_status == "ACCEPTED" and app_row["status"] != "ACCEPTED":
                # ATOMIC VACANCY GUARD: prevents over-recruitment under concurrent accept calls!
                if app_row["vacancies_filled"] >= app_row["vacancies_total"]:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Role '{app_row['role_title']}' is already full ({app_row['vacancies_filled']}/{app_row['vacancies_total']} vacancies filled).",
                    )
                new_filled = app_row["vacancies_filled"] + 1
                still_open = 1 if new_filled < app_row["vacancies_total"] else 0
                conn.execute(
                    "UPDATE project_roles SET vacancies_filled = ?, is_open = ? WHERE id = ?",
                    (new_filled, still_open, app_row["role_id"]),
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO team_memberships (project_id, user_id, role_id, team_role, status, joined_at)
                    VALUES (?, ?, ?, 'MEMBER', 'ACTIVE', ?)
                    """,
                    (app_row["project_id"], app_row["applicant_id"], app_row["role_id"], now),
                )

            conn.execute(
                """
                UPDATE applications
                SET status = ?, owner_notes = COALESCE(?, owner_notes), decided_by = ?, decided_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    new_status,
                    sanitize_text(payload.owner_notes, 1000) if payload.owner_notes is not None else None,
                    user["id"],
                    now,
                    now,
                    application_id,
                ),
            )
            if new_status != "WITHDRAWN":
                _notify(
                    conn,
                    app_row["applicant_id"],
                    "APPLICATION_DECISION",
                    f"Application {new_status.replace('_', ' ').title()}",
                    f"Your application for '{app_row['role_title']}' in {app_row['project_title']} is now {new_status}.",
                    f"#/projects/{app_row['project_id']}",
                )
            log_audit(
                conn,
                user["id"],
                f"APPLICATION_{new_status}",
                "APPLICATION",
                str(application_id),
                metadata={"role_id": app_row["role_id"], "project_id": app_row["project_id"]},
            )

    return {"id": application_id, "status": new_status}


@router.post("/invitations", status_code=201)
def send_invitation(payload: InvitationCreateRequest, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        proj = conn.execute("SELECT owner_id, title FROM projects WHERE id = ?", (payload.project_id,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        if proj["owner_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the project owner can send invitations.")
        with atomic_write(conn):
            cur = conn.execute(
                "INSERT INTO invitations (project_id, role_id, inviter_id, invitee_id, message) VALUES (?, ?, ?, ?, ?)",
                (payload.project_id, payload.role_id, user["id"], payload.invitee_id, sanitize_text(payload.message, 1000)),
            )
            _notify(
                conn,
                payload.invitee_id,
                "INVITATION",
                f"Team invitation: {proj['title']}",
                f"{user['full_name']} invited you to join {proj['title']}.",
                "#/applications",
            )
    return {"id": cur.lastrowid, "status": "PENDING"}


@router.get("/invitations/mine")
def list_my_invitations(user: dict = Depends(get_current_user)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT i.*, p.title AS project_title, pr.title AS role_title, u.full_name AS inviter_name
            FROM invitations i
            JOIN projects p ON p.id = i.project_id
            LEFT JOIN project_roles pr ON pr.id = i.role_id
            JOIN users u ON u.id = i.inviter_id
            WHERE i.invitee_id = ?
            ORDER BY i.created_at DESC
            """,
            (user["id"],),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/invitations/{invitation_id}/respond")
def respond_invitation(invitation_id: int, accept: bool, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        with atomic_write(conn):
            inv = conn.execute("SELECT * FROM invitations WHERE id = ?", (invitation_id,)).fetchone()
            if not inv or inv["invitee_id"] != user["id"]:
                raise HTTPException(status_code=404, detail="Invitation not found.")
            if inv["status"] != "PENDING":
                raise HTTPException(status_code=400, detail="Invitation already responded to.")
            now = utc_now_iso()
            if accept:
                if inv["role_id"]:
                    role = conn.execute("SELECT vacancies_total, vacancies_filled FROM project_roles WHERE id = ?", (inv["role_id"],)).fetchone()
                    if role and role["vacancies_filled"] >= role["vacancies_total"]:
                        raise HTTPException(status_code=409, detail="Role vacancies are already full.")
                    if role:
                        nf = role["vacancies_filled"] + 1
                        conn.execute(
                            "UPDATE project_roles SET vacancies_filled = ?, is_open = ? WHERE id = ?",
                            (nf, 1 if nf < role["vacancies_total"] else 0, inv["role_id"]),
                        )
                conn.execute(
                    "INSERT OR REPLACE INTO team_memberships (project_id, user_id, role_id, team_role, status, joined_at) VALUES (?, ?, ?, 'MEMBER', 'ACTIVE', ?)",
                    (inv["project_id"], user["id"], inv["role_id"], now),
                )
                status_val = "ACCEPTED"
            else:
                status_val = "DECLINED"
            conn.execute("UPDATE invitations SET status = ?, responded_at = ? WHERE id = ?", (status_val, now, invitation_id))
    return {"id": invitation_id, "status": status_val}
