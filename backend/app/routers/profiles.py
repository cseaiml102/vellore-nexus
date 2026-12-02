import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from ..database import atomic_write, db_session
from ..models.schemas import ProfileUpdateRequest
from ..security import get_current_user, log_audit, sanitize_text, utc_now_iso

router = APIRouter(prefix="/api/v1", tags=["profiles"])


def _parse_json(raw, default):
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw) if raw else default
    except Exception:
        return default


def _get_user_skills(conn, user_id: int) -> list[str]:
    rows = conn.execute(
        """
        SELECT s.name FROM user_skills us
        JOIN skills s ON s.id = us.skill_id
        WHERE us.user_id = ?
        ORDER BY s.name
        """,
        (user_id,),
    ).fetchall()
    return [r["name"] for r in rows]


@router.get("/taxonomy")
def get_taxonomy():
    """Returns verified VIT Vellore schools, degree programmes, research centres, and skills."""
    with db_session() as conn:
        schools = [dict(r) for r in conn.execute("SELECT id, code, name, campus FROM academic_schools WHERE is_active=1 ORDER BY code").fetchall()]
        programmes = [dict(r) for r in conn.execute("SELECT id, school_id, code, name, level, duration_years FROM degree_programmes ORDER BY code").fetchall()]
        centres = [dict(r) for r in conn.execute("SELECT id, code, name, focus_area, website_url FROM research_centres ORDER BY code").fetchall()]
        skills = [dict(r) for r in conn.execute("SELECT id, name, category FROM skills ORDER BY name").fetchall()]
    return {"schools": schools, "programmes": programmes, "research_centres": centres, "skills": skills}


@router.get("/profiles/me")
def get_my_profile(user: dict = Depends(get_current_user)):
    return get_user_profile(user["id"], viewer=user)


@router.put("/profiles/me")
def update_my_profile(payload: ProfileUpdateRequest, user: dict = Depends(get_current_user)):
    with db_session() as conn:
        with atomic_write(conn):
            if user["role"] == "FACULTY":
                fields = []
                vals = []
                if payload.bio is not None:
                    fields.append("bio = ?")
                    vals.append(sanitize_text(payload.bio, 2000))
                if payload.research_interests is not None:
                    fields.append("research_areas = ?")
                    vals.append(json.dumps([sanitize_text(x, 80) for x in payload.research_interests]))
                if fields:
                    fields.append("updated_at = ?")
                    vals.append(utc_now_iso())
                    vals.append(user["id"])
                    conn.execute(f"UPDATE faculty_profiles SET {', '.join(fields)} WHERE user_id = ?", vals)
            else:
                updates = {}
                text_fields = ["headline", "bio", "specialization", "portfolio_url", "github_url", "linkedin_url"]
                for f in text_fields:
                    val = getattr(payload, f)
                    if val is not None:
                        updates[f] = sanitize_text(val, 2000 if f == "bio" else 300)
                json_fields = [
                    "research_interests", "domain_expertise", "programming_languages",
                    "tools_technologies", "non_technical_skills", "previous_projects",
                    "publications", "hackathon_achievements", "certifications", "preferred_categories",
                ]
                for f in json_fields:
                    val = getattr(payload, f)
                    if val is not None:
                        updates[f] = json.dumps(val)
                bool_fields = ["open_to_collaboration", "show_email", "show_reg_no", "show_in_directory", "show_showcase_credits"]
                for f in bool_fields:
                    val = getattr(payload, f)
                    if val is not None:
                        updates[f] = 1 if val else 0
                if payload.availability_hours_week is not None:
                    updates["availability_hours_week"] = payload.availability_hours_week
                if payload.preferred_commitment is not None:
                    updates["preferred_commitment"] = payload.preferred_commitment
                if payload.allow_direct_messages is not None:
                    updates["allow_direct_messages"] = payload.allow_direct_messages
                if updates:
                    updates["updated_at"] = utc_now_iso()
                    cols = ", ".join(f"{k} = ?" for k in updates)
                    conn.execute(f"UPDATE student_profiles SET {cols} WHERE user_id = ?", list(updates.values()) + [user["id"]])

            if payload.skills is not None:
                conn.execute("DELETE FROM user_skills WHERE user_id = ?", (user["id"],))
                for skill_name in payload.skills[:30]:
                    clean_s = sanitize_text(skill_name, 60)
                    if not clean_s:
                        continue
                    conn.execute("INSERT OR IGNORE INTO skills (name, category) VALUES (?, 'TECHNICAL')", (clean_s,))
                    sk = conn.execute("SELECT id FROM skills WHERE name = ?", (clean_s,)).fetchone()
                    if sk:
                        conn.execute("INSERT OR IGNORE INTO user_skills (user_id, skill_id) VALUES (?, ?)", (user["id"], sk["id"]))
            log_audit(conn, user["id"], "PROFILE_UPDATED", "USER", str(user["id"]))

    return get_user_profile(user["id"], viewer=user)


@router.get("/profiles/{user_id}")
def get_user_profile(user_id: int, viewer: dict = Depends(get_current_user)):
    with db_session() as conn:
        u = conn.execute(
            """
            SELECT u.id, u.email, u.full_name, u.role, u.status, u.is_synthetic_seed,
                   ii.registration_number, ii.academic_year, ii.graduation_year, ii.verification_level,
                   sc.code AS school_code, sc.name AS school_name,
                   dp.code AS programme_code, dp.name AS programme_name
            FROM users u
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            LEFT JOIN degree_programmes dp ON dp.id = ii.programme_id
            WHERE u.id = ?
            """,
            (user_id,),
        ).fetchone()
        if not u:
            raise HTTPException(status_code=404, detail="Profile not found.")

        is_self_or_admin = viewer["id"] == user_id or viewer["role"] in ("UNIV_ADMIN", "DEPT_ADMIN", "MODERATOR")
        skills = _get_user_skills(conn, user_id)

        if u["role"] == "FACULTY":
            fp = conn.execute(
                """
                SELECT fp.*, rc.code AS centre_code, rc.name AS centre_name
                FROM faculty_profiles fp
                LEFT JOIN research_centres rc ON rc.id = fp.research_centre_id
                WHERE fp.user_id = ?
                """,
                (user_id,),
            ).fetchone()
            return {
                "id": u["id"],
                "full_name": u["full_name"],
                "role": u["role"],
                "email": u["email"],  # Faculty institutional emails are directory-public
                "school_code": u["school_code"],
                "school_name": u["school_name"],
                "verification_level": u["verification_level"],
                "designation": fp["designation"] if fp else "Faculty",
                "cabin_location": fp["cabin_location"] if fp else "",
                "research_centre": fp["centre_name"] if fp else None,
                "research_areas": _parse_json(fp["research_areas"], []) if fp else [],
                "lab_facilities": _parse_json(fp["lab_facilities"], []) if fp else [],
                "google_scholar_url": fp["google_scholar_url"] if fp else "",
                "orcid_id": fp["orcid_id"] if fp else "",
                "accepting_mentees": bool(fp["accepting_mentees"]) if fp else False,
                "accepting_ra": bool(fp["accepting_ra"]) if fp else False,
                "bio": fp["bio"] if fp else "",
                "skills": skills,
            }

        sp = conn.execute("SELECT * FROM student_profiles WHERE user_id = ?", (user_id,)).fetchone()
        show_email = bool(sp["show_email"]) if sp else False
        show_reg = bool(sp["show_reg_no"]) if sp else False

        return {
            "id": u["id"],
            "full_name": u["full_name"],
            "role": u["role"],
            "email": u["email"] if (is_self_or_admin or show_email) else None,
            "registration_number": u["registration_number"] if (is_self_or_admin or show_reg) else None,
            "school_code": u["school_code"],
            "school_name": u["school_name"],
            "programme_code": u["programme_code"],
            "programme_name": u["programme_name"],
            "academic_year": u["academic_year"],
            "graduation_year": u["graduation_year"],
            "verification_level": u["verification_level"],
            "headline": sp["headline"] if sp else "",
            "bio": sp["bio"] if sp else "",
            "specialization": sp["specialization"] if sp else "",
            "skills": skills,
            "research_interests": _parse_json(sp["research_interests"], []) if sp else [],
            "domain_expertise": _parse_json(sp["domain_expertise"], []) if sp else [],
            "programming_languages": _parse_json(sp["programming_languages"], []) if sp else [],
            "tools_technologies": _parse_json(sp["tools_technologies"], []) if sp else [],
            "non_technical_skills": _parse_json(sp["non_technical_skills"], []) if sp else [],
            "previous_projects": _parse_json(sp["previous_projects"], []) if sp else [],
            "publications": _parse_json(sp["publications"], []) if sp else [],
            "hackathon_achievements": _parse_json(sp["hackathon_achievements"], []) if sp else [],
            "certifications": _parse_json(sp["certifications"], []) if sp else [],
            "portfolio_url": sp["portfolio_url"] if sp else "",
            "github_url": sp["github_url"] if sp else "",
            "linkedin_url": sp["linkedin_url"] if sp else "",
            "open_to_collaboration": bool(sp["open_to_collaboration"]) if sp else False,
            "availability_hours_week": sp["availability_hours_week"] if sp else 8,
            "preferred_categories": _parse_json(sp["preferred_categories"], []) if sp else [],
            "preferred_commitment": sp["preferred_commitment"] if sp else "MEDIUM",
            "privacy": {
                "show_email": show_email,
                "show_reg_no": show_reg,
                "show_in_directory": bool(sp["show_in_directory"]) if sp else True,
                "allow_direct_messages": sp["allow_direct_messages"] if sp else "REQUESTS_ONLY",
                "show_showcase_credits": bool(sp["show_showcase_credits"]) if sp else True,
            } if is_self_or_admin else None,
        }


@router.get("/directory/talent")
def talent_directory(
    q: Optional[str] = None,
    school: Optional[str] = None,
    skill: Optional[str] = None,
    role: Optional[str] = None,
    open_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    where = ["u.status = 'ACTIVE'", "u.role IN ('UG_STUDENT', 'PG_STUDENT', 'PHD_SCHOLAR', 'ALUMNI')", "sp.show_in_directory = 1"]
    params: list = []
    if q:
        where.append("(u.full_name LIKE ? OR sp.headline LIKE ? OR sp.bio LIKE ? OR sp.research_interests LIKE ?)")
        like = f"%{q.strip()}%"
        params.extend([like, like, like, like])
    if school:
        where.append("sc.code = ?")
        params.append(school.upper())
    if role:
        where.append("u.role = ?")
        params.append(role.upper())
    if open_only:
        where.append("sp.open_to_collaboration = 1")
    if skill:
        where.append(
            "EXISTS (SELECT 1 FROM user_skills us JOIN skills s ON s.id = us.skill_id WHERE us.user_id = u.id AND LOWER(s.name) LIKE ?)"
        )
        params.append(f"%{skill.strip().lower()}%")

    where_sql = " AND ".join(where)
    offset = (page - 1) * page_size
    with db_session() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*) FROM users u
            JOIN student_profiles sp ON sp.user_id = u.id
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT u.id, u.full_name, u.role, ii.academic_year, ii.verification_level,
                   sc.code AS school_code, sc.name AS school_name, dp.name AS programme_name,
                   sp.headline, sp.open_to_collaboration, sp.availability_hours_week,
                   sp.preferred_commitment, sp.research_interests
            FROM users u
            JOIN student_profiles sp ON sp.user_id = u.id
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            LEFT JOIN degree_programmes dp ON dp.id = ii.programme_id
            WHERE {where_sql}
            ORDER BY sp.open_to_collaboration DESC, u.id ASC
            LIMIT ? OFFSET ?
            """,
            params + [page_size, offset],
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["skills"] = _get_user_skills(conn, r["id"])
            d["research_interests"] = _parse_json(r["research_interests"], [])
            d["open_to_collaboration"] = bool(r["open_to_collaboration"])
            items.append(d)
    return {"total": total, "page": page, "page_size": page_size, "items": items}


@router.get("/directory/faculty")
def faculty_directory(
    q: Optional[str] = None,
    school: Optional[str] = None,
    centre: Optional[str] = None,
    accepting_ra: bool = False,
    user: dict = Depends(get_current_user),
):
    where = ["u.status = 'ACTIVE'", "u.role = 'FACULTY'"]
    params: list = []
    if q:
        where.append("(u.full_name LIKE ? OR fp.research_areas LIKE ? OR fp.bio LIKE ?)")
        like = f"%{q.strip()}%"
        params.extend([like, like, like])
    if school:
        where.append("sc.code = ?")
        params.append(school.upper())
    if centre:
        where.append("rc.code = ?")
        params.append(centre.upper())
    if accepting_ra:
        where.append("fp.accepting_ra = 1")

    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT u.id, u.full_name, u.email, sc.code AS school_code, sc.name AS school_name,
                   ii.verification_level, fp.designation, fp.cabin_location, fp.research_areas,
                   fp.lab_facilities, fp.accepting_mentees, fp.accepting_ra, fp.bio,
                   rc.code AS centre_code, rc.name AS centre_name
            FROM users u
            JOIN faculty_profiles fp ON fp.user_id = u.id
            LEFT JOIN institutional_identities ii ON ii.user_id = u.id
            LEFT JOIN academic_schools sc ON sc.id = ii.school_id
            LEFT JOIN research_centres rc ON rc.id = fp.research_centre_id
            WHERE {' AND '.join(where)}
            ORDER BY u.full_name ASC
            """,
            params,
        ).fetchall()
        items = []
        for r in rows:
            d = dict(r)
            d["research_areas"] = _parse_json(r["research_areas"], [])
            d["lab_facilities"] = _parse_json(r["lab_facilities"], [])
            d["accepting_mentees"] = bool(r["accepting_mentees"])
            d["accepting_ra"] = bool(r["accepting_ra"])
            items.append(d)
    return {"total": len(items), "items": items}
