# Vellore Nexus — VIT Vellore Interdisciplinary Collaboration Platform (Provisional)

> **Institutional Status Notice:** Provisional campus pilot concept built for review by the Head of Department (HOD) and Vellore Institute of Technology (VIT), Vellore administration. Not officially endorsed by VIT until institutional approval is granted. All seeded demo accounts and projects are clearly marked as synthetic (`is_synthetic_seed = 1`).

## Quick Start (Local Development)

```bash
# 1. Seed the local SQLite WAL + FTS5 database (all 17 VIT Vellore schools, 14 research centres, synthetic demo accounts)
python3 db/seed.py

# 2. Run the automated test suite (Auth, RBAC, Concurrency Race-Condition, AI Matching, Security, DPDP)
python3 tests/run_tests.py

# 3. Start the live FastAPI + SPA server
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000/` in your browser. Synthetic demo password: `DemoPass@2026`.

## Production Deployment (40,000+ Registered Users)

```bash
cp .env.example .env
# Edit .env with strong secrets, PostgreSQL password, and institutional SMTP/SSO credentials
docker compose up -d --build
```

## Documentation Index (`docs/`)
1. `docs/01_University_Research_and_Problem_Validation.md` — Verified VIT Vellore institutional research, r/Vit pain points, 7-platform benchmark, DPDP/OWASP/WCAG baselines.
2. `docs/02_PRD_and_Functional_Requirements_Spec.md` — Full PRD, user stories, 8-role RBAC matrix, and functional requirements traceability.
3. `docs/03_System_Architecture_and_DB_Design.md` — Modular monolith architecture, ER diagram, data dictionary, and SQLite→PostgreSQL migration path.
4. `docs/04_UI_UX_Design_System.md` — Restrained academic design system, 25-view inventory, and WCAG 2.2 AA checklist.
5. `docs/05_Security_DPDP_Threat_Model_and_Incident_Response.md` — STRIDE threat model, OWASP Top 10:2025 / ASVS 5.0.0 controls, DPDP Act 2023 & Section 9 under-18 compliance, incident response playbook.
6. `docs/06_Testing_Security_and_Load_Benchmark_Report.md` — Automated test results (8/8 passed), concurrency race-condition proof, and actual measured VM load benchmark vs production targets.
7. `docs/07_Deployment_Operations_and_INR_Cost_Estimates.md` — Local/staging/prod deployment, backups, DR, and INR cost estimates (departmental pilot, university-wide, peak surge, on-prem).
8. `docs/08_User_Admin_Developer_and_Handover_Manuals.md` — Student/Faculty guide, Admin manual, Developer guide, and 5-year institutional handover plan.
9. `docs/09_Production_Readiness_and_Institutional_Dependencies.md` — Honest feature classification matrix, production-readiness checklist, and institutional dependencies (VIT CTS SSO, SMTP, DPO sign-off, hosting).
