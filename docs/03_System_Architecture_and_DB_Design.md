# 3. System Architecture & Database Design

## 3.1 Architectural Style: Modular Monolith
Selected a **Modular Monolith** (FastAPI + Python 3.11 + Relational SQL + Semantic ES-Module SPA) over microservices to minimize operational complexity, eliminate distributed transaction failure modes during vacancy recruitment, and enable university IT / student developer handover over a 3–5 year horizon.

| Layer | Local VM / Pilot Stack | Production 40,000+ Scale Stack | Rationale |
| :--- | :--- | :--- | :--- |
| **API & Business Logic** | FastAPI + Uvicorn (2 workers) + Pydantic v2 | FastAPI + 4–8 Uvicorn workers behind Nginx | High async throughput, strict schema validation, native OpenAPI v3 |
| **Relational Database** | SQLite 3 (WAL mode + FTS5 + `BEGIN IMMEDIATE`) | PostgreSQL 16 + PgBouncer + `TSVECTOR` GIN + `FOR UPDATE` | ACID transactional guarantees on vacancy counters; zero NoSQL drift |
| **Caching & Rate Limit** | In-memory sliding window | Redis 7 (rate limiting, session/taxonomy cache, job queue) | Absorbs graVITas/FFCS registration bursts without DB saturation |
| **AI Matching Engine** | In-process NumPy TF-IDF + structured scorer | Same + optional async embedding worker | <15 ms inference, zero external API cost/vendor lock-in, instant deterministic fallback |
| **Frontend UI** | Semantic HTML5 + CSS3 + Vanilla ES Modules | Same served via Nginx/CDN with strict CSP | Zero build-chain rot, tiny payload (<35 KB), WCAG 2.2 AA compliant |

## 3.2 Entity-Relationship (ER) Overview (38 Core Tables + FTS5)
- **Institutional Taxonomy:** `academic_schools (1) -> (N) departments`, `academic_schools (1) -> (N) degree_programmes`, `research_centres`.
- **Identity & Compliance:** `users (1) <-> (1) institutional_identities`, `users (1) -> (N) sessions`, `password_resets`, `dpdp_consents`.
- **Profiles & Skills:** `users (1) <-> (1) student_profiles | faculty_profiles`, `users (M) <-> (N) skills` via `user_skills`.
- **Marketplace & Recruitment:** `users (1) -> (N) projects (1) -> (N) project_roles (1) -> (N) screening_questions`; `project_roles (1) -> (N) applications (1) -> (N) application_answers`; `projects (1) -> (N) team_memberships`, `invitations`, `saved_projects`, `saved_searches`.
- **Workspace & Messaging:** `projects (1) -> (N) workspace_announcements | workspace_discussions | workspace_milestones | workspace_tasks | workspace_resources | workspace_contributions`; `conversations (M) <-> (N) users` via `conversation_participants`, `messages`, `user_blocks`, `notifications`, `notification_preferences`.
- **Governance:** `projects (1) <-> (1) project_showcases`, `reports (1) -> (N) moderation_actions`, `audit_logs`, `platform_settings`.

Full executable DDL is maintained in `db/migrations/001_initial_schema.sql` (SQLite) and `db/migrations/001_initial_schema_pg.sql` (PostgreSQL 16).
