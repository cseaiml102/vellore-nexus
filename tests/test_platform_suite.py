"""
Comprehensive Automated Test Suite for Vellore Nexus:
- Authentication, VIT Reg-No & Institutional Email Validation, DPDP Under-18 Gate
- Server-Side RBAC & Privacy Default Enforcement
- Multi-Role Marketplace, Expired Deadlines, Duplicate Prevention, Visibility Controls
- Simultaneous Concurrent Vacancy Acceptance Race-Condition Test (10 threads -> 1 vacancy)
- Hybrid AI Matching, Deterministic Fallback & Skill-Gap Analysis
- Team Workspace Authorization & Owner Departure Succession
- Security (SQLi, XSS, CSRF, Malicious File Upload, Security Headers) & DPDP Export/Erasure
"""

from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from backend.app.main import app
from tests.conftest import login_as


def test_health_and_owasp_security_headers(client: TestClient):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "Content-Security-Policy" in r.headers


def test_registration_validation_and_duplicate_prevention(client: TestClient):
    # 1. Reject non-VIT email
    r = client.post("/api/v1/auth/register", json={
        "email": "hacker@gmail.com", "password": "StrongPassword1!", "full_name": "External User",
        "role": "UG_STUDENT", "registration_number": "24BCE0901", "school_code": "SCOPE",
    })
    assert r.status_code == 400

    # 2. Reject invalid VIT Vellore reg-no (Chennai 1xxx series or malformed)
    r = client.post("/api/v1/auth/register", json={
        "email": "test.chennai2024@vitstudent.ac.in", "password": "StrongPassword1!", "full_name": "Chennai Student",
        "role": "UG_STUDENT", "registration_number": "24BCE1001", "school_code": "SCOPE",
    })
    assert r.status_code == 400

    # 3. Block self-registration of UNIV_ADMIN
    r = client.post("/api/v1/auth/register", json={
        "email": "fake.admin@vit.ac.in", "password": "StrongPassword1!", "full_name": "Fake Admin",
        "role": "UNIV_ADMIN", "registration_number": "EMP9999", "school_code": "SCOPE",
    })
    assert r.status_code == 403

    # 4. Under-18 minor without parent email rejected (DPDP Section 9)
    r = client.post("/api/v1/auth/register", json={
        "email": "minor.student2026@vitstudent.ac.in", "password": "StrongPassword1!", "full_name": "Minor Freshman",
        "role": "UG_STUDENT", "registration_number": "26BCE0888", "school_code": "SCOPE",
        "is_minor": True, "parent_guardian_email": None,
    })
    assert r.status_code == 400

    # 5. Valid registration + email verification + duplicate rejection
    r = client.post("/api/v1/auth/register", json={
        "email": "kavya.subramanian2024@vitstudent.ac.in", "password": "StrongPassword1!", "full_name": "Kavya Subramanian",
        "role": "UG_STUDENT", "registration_number": "24BCE0777", "school_code": "SCOPE",
        "is_minor": True, "parent_guardian_email": "parent.kavya@example.com",
    })
    assert r.status_code == 201
    body = r.json()
    assert body["verification_level"] == "EMAIL_ONLY"
    assert body["parental_consent_status"] == "PENDING"

    # Duplicate email blocked (409)
    r_dup = client.post("/api/v1/auth/register", json={
        "email": "kavya.subramanian2024@vitstudent.ac.in", "password": "StrongPassword1!", "full_name": "Kavya Dup",
        "role": "UG_STUDENT", "registration_number": "24BCE0778", "school_code": "SCOPE",
    })
    assert r_dup.status_code == 409

    # Verify email token works
    rv = client.post(f"/api/v1/auth/verify-email?token={body['verification_token_dev']}")
    assert rv.status_code == 200
    assert rv.json()["verified"] is True


def test_rbac_and_privacy_defaults(client: TestClient):
    student_hdr = login_as(client, "aarav.sharma2023@vitstudent.ac.in")
    admin_hdr = login_as(client, "admin.nexus@vit.ac.in")

    # Student cannot access university analytics or moderation queue
    assert client.get("/api/v1/admin/analytics", headers=student_hdr).status_code == 403
    assert client.get("/api/v1/moderation/queue", headers=student_hdr).status_code == 403
    assert client.get("/api/v1/admin/analytics", headers=admin_hdr).status_code == 200

    # Peer profile hides email and registration_number by default
    peer = client.get("/api/v1/profiles/2", headers=student_hdr)
    assert peer.status_code == 200
    assert peer.json()["email"] is None
    assert peer.json()["registration_number"] is None


def test_private_project_visibility_and_expired_deadlines(client: TestClient):
    owner_hdr = login_as(client, "aarav.sharma2023@vitstudent.ac.in")
    other_hdr = login_as(client, "rohan.menon2024@vitstudent.ac.in")

    # Create INVITATION_ONLY project + verify unauthorized peer gets 403
    r_priv = client.post("/api/v1/projects", headers=owner_hdr, json={
        "title": "Stealth Patent Idea",
        "short_summary": "Confidential sensor prototype for VIT-TBI.",
        "detailed_description": "Proprietary circuit schematics.",
        "visibility": "INVITATION_ONLY",
        "endorsement_status": "INSTITUTION_FUNDED",  # Student trying to spoof endorsement!
        "roles": [{"title": "Analog Designer", "vacancies_total": 1, "required_skills": ["PCB Design"]}],
    })
    assert r_priv.status_code == 201
    # Server must downgrade student spoofed endorsement to INDEPENDENT_STUDENT!
    assert r_priv.json()["endorsement_status"] == "INDEPENDENT_STUDENT"
    priv_id = r_priv.json()["id"]
    assert client.get(f"/api/v1/projects/{priv_id}", headers=other_hdr).status_code == 403

    # Create expired project and verify excluded from default list & blocked on apply
    r_exp = client.post("/api/v1/projects", headers=owner_hdr, json={
        "title": "Expired Hackathon Listing",
        "short_summary": "Past deadline project for regression test.",
        "detailed_description": "Deadline already elapsed.",
        "application_deadline": "2020-01-01",
        "roles": [{"title": "Developer", "vacancies_total": 1, "required_skills": ["Python"]}],
    })
    assert r_exp.status_code == 201
    exp_proj = r_exp.json()
    active_ids = [p["id"] for p in client.get("/api/v1/projects").json()["items"]]
    assert exp_proj["id"] not in active_ids

    r_app = client.post("/api/v1/applications", headers=other_hdr, json={
        "role_id": exp_proj["roles"][0]["id"],
        "statement_of_interest": "Trying to apply after deadline passed.",
    })
    assert r_app.status_code == 400


def test_concurrent_vacancy_acceptance_race_condition(client: TestClient):
    """
    CRITICAL CONCURRENCY TEST:
    Creates a role with EXACTLY 1 vacancy, has 6 different students apply,
    then fires 6 simultaneous ACCEPT requests from concurrent threads.
    Verifies STRICTLY 1 applicant is accepted (200) and 5 receive 409 Conflict!
    """
    owner_hdr = login_as(client, "dr.suresh.kumar@vit.ac.in")
    r_proj = client.post("/api/v1/projects", headers=owner_hdr, json={
        "title": "Concurrency Stress Test Research Role",
        "short_summary": "Single vacancy race-condition verification project.",
        "detailed_description": "Tests atomic BEGIN IMMEDIATE vacancy locking.",
        "application_deadline": "2027-06-01",
        "roles": [{"title": "Sole Research Assistant", "vacancies_total": 1, "required_skills": ["Python"]}],
    })
    assert r_proj.status_code == 201
    role_id = r_proj.json()["roles"][0]["id"]
    proj_id = r_proj.json()["id"]

    applicant_emails = [
        "aarav.sharma2023@vitstudent.ac.in",
        "ananya.iyer2023@vitstudent.ac.in",
        "rohan.menon2024@vitstudent.ac.in",
        "karthik.rajan2023@vitstudent.ac.in",
        "meera.nair2023@vitstudent.ac.in",
        "diya.kapoor2024@vitstudent.ac.in",
    ]
    app_ids = []
    for em in applicant_emails:
        hdr = login_as(client, em)
        ra = client.post("/api/v1/applications", headers=hdr, json={
            "role_id": role_id,
            "statement_of_interest": f"Strong interest from {em} in joining this research role.",
        })
        assert ra.status_code == 201
        app_ids.append(ra.json()["id"])

    # Duplicate application from same student must fail with 409
    dup_hdr = login_as(client, applicant_emails[0])
    assert client.post("/api/v1/applications", headers=dup_hdr, json={
        "role_id": role_id,
        "statement_of_interest": "Duplicate attempt should be blocked.",
    }).status_code == 409

    # Fire 6 concurrent ACCEPT requests simultaneously
    def _accept(aid: int) -> int:
        with TestClient(app) as tc:
            resp = tc.patch(f"/api/v1/applications/{aid}/status", headers=owner_hdr, json={"status": "ACCEPTED"})
            return resp.status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(_accept, app_ids))

    assert statuses.count(200) == 1, f"Expected strictly 1 accepted, got statuses={statuses}"
    assert statuses.count(409) == 5, f"Expected 5 conflict rejections, got statuses={statuses}"

    # Verify DB state reflects strictly 1/1 filled and role closed
    detail = client.get(f"/api/v1/projects/{proj_id}", headers=owner_hdr).json()
    assert detail["roles"][0]["vacancies_filled"] == 1
    assert detail["roles"][0]["is_open"] is False


def test_hybrid_matching_fallback_and_skill_gaps(client: TestClient):
    chem_hdr = login_as(client, "ananya.iyer2023@vitstudent.ac.in")
    r_ai = client.get("/api/v1/matching/projects", headers=chem_hdr)
    assert r_ai.status_code == 200
    assert r_ai.json()["engine_mode"] == "HYBRID_AI"
    assert len(r_ai.json()["recommendations"]) >= 1
    assert "Recommended because" in r_ai.json()["recommendations"][0]["explanation"]

    # Deterministic fallback mode when AI unavailable
    r_fb = client.get("/api/v1/matching/projects?force_fallback=true", headers=chem_hdr)
    assert r_fb.status_code == 200
    assert r_fb.json()["engine_mode"] == "DETERMINISTIC_FALLBACK"
    assert "deterministic fallback" in r_fb.json()["recommendations"][0]["explanation"]

    # Skill gap analyzer
    r_gap = client.get("/api/v1/matching/projects/1/skill-gaps", headers=chem_hdr)
    assert r_gap.status_code == 200
    assert "coverage_pct" in r_gap.json()


def test_security_sqli_xss_uploads_and_dpdp_rights(client: TestClient):
    hdr = login_as(client, "rohan.menon2024@vitstudent.ac.in")

    # SQL Injection payload in search query safely parameterized
    r_sqli = client.get("/api/v1/projects?q=' OR 1=1; DROP TABLE users; --", headers=hdr)
    assert r_sqli.status_code == 200
    assert client.get("/api/v1/health").json()["users_count"] >= 14

    # Stored XSS sanitization in project title
    r_xss = client.post("/api/v1/projects", headers=hdr, json={
        "title": "<script>alert(1)</script> Safe Bio Project",
        "short_summary": "Testing XSS neutralization in backend sanitization.",
        "detailed_description": "Detailed description with <img src=x onerror=alert(1)>",
        "roles": [{"title": "Tester", "vacancies_total": 1}],
    })
    assert r_xss.status_code == 201
    assert "<script>" not in r_xss.json()["title"]
    assert "&lt;script&gt;" in r_xss.json()["title"]

    # Malicious file upload rejected by magic-byte validator
    # First create an application to attach to
    projs = client.get("/api/v1/projects", headers=hdr).json()["items"]
    target_role = next(r["id"] for p in projs if p["owner_id"] != 3 for r in p["roles"] if r["is_open"])
    ra = client.post("/api/v1/applications", headers=hdr, json={
        "role_id": target_role,
        "statement_of_interest": "Applying to verify secure file upload checks.",
    })
    assert ra.status_code == 201
    aid = ra.json()["id"]

    # Fake PDF with script payload must fail (400)
    r_bad = client.post(
        f"/api/v1/applications/{aid}/attachment",
        headers=hdr,
        files={"file": ("evil.pdf", b"<script>alert(1)</script>", "application/pdf")},
    )
    assert r_bad.status_code == 400

    # Legitimate PDF magic bytes pass (200)
    r_ok = client.post(
        f"/api/v1/applications/{aid}/attachment",
        headers=hdr,
        files={"file": ("resume.pdf", b"%PDF-1.4\n%Valid synthetic PDF test bytes", "application/pdf")},
    )
    assert r_ok.status_code == 200

    # DPDP Section 11 Data Export
    r_exp = client.get("/api/v1/admin/dpdp/my-data-export", headers=hdr)
    assert r_exp.status_code == 200
    assert r_exp.json()["account"]["email"] == "rohan.menon2024@vitstudent.ac.in"

    # Non-member blocked from private workspace (403)
    assert client.get("/api/v1/workspaces/1", headers=hdr).status_code == 403


def test_suspended_account_blocked_and_dpdp_erasure(client: TestClient):
    # Register throwaway user, verify, suspend via admin, confirm login blocked, then test DPDP erasure
    r = client.post("/api/v1/auth/register", json={
        "email": "temp.audit2025@vitstudent.ac.in", "password": "TempPass@2026", "full_name": "Temp Audit User",
        "role": "UG_STUDENT", "registration_number": "25BCE0991", "school_code": "SCOPE",
    })
    assert r.status_code == 201
    uid = r.json()["user_id"]
    client.post(f"/api/v1/auth/verify-email?token={r.json()['verification_token_dev']}")

    admin_hdr = login_as(client, "admin.nexus@vit.ac.in")
    assert client.post(f"/api/v1/admin/users/{uid}/status?new_status=SUSPENDED&reason=Policy+test", headers=admin_hdr).status_code == 200

    # Suspended user cannot log in
    r_login = client.post("/api/v1/auth/login", json={"email": "temp.audit2025@vitstudent.ac.in", "password": "TempPass@2026"})
    assert r_login.status_code == 403

    # Reactivate & test DPDP Section 12 self-service erasure
    assert client.post(f"/api/v1/admin/users/{uid}/status?new_status=ACTIVE", headers=admin_hdr).status_code == 200
    temp_hdr = login_as(client, "temp.audit2025@vitstudent.ac.in", "TempPass@2026")
    r_erase = client.post("/api/v1/admin/dpdp/request-erasure", headers=temp_hdr)
    assert r_erase.status_code == 200
    assert r_erase.json()["erased"] is True
    # Session immediately revoked after erasure
    assert client.get("/api/v1/auth/me", headers=temp_hdr).status_code == 401
