# 2. Product Requirements Document (PRD) & Functional Requirements Specification (FRS)

## 2.1 Product Vision & Target Users
Centralized, verified university-wide ecosystem for VIT Vellore's 40,000+ students, faculty, Ph.D. scholars, and administrators across all 17 schools. Multi-campus extensible (campus column in `academic_schools`), initially scoped strictly to VIT Vellore.

## 2.2 Role-Based Access Control (RBAC) Matrix (Enforced Server-Side)
| Role | Create Projects | Apply to Roles | Faculty Endorsement | Verify Identities | Moderation Queue | Univ. Analytics | Policy Settings |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `UG_STUDENT` / `PG_STUDENT` / `PHD_SCHOLAR` | Yes | Yes | No (Independent only) | No | Report only | No | No |
| `FACULTY` | Yes | Yes | Yes (`FACULTY_SUPERVISED` / `INSTITUTION_FUNDED`) | No | Report only | No | No |
| `DEPT_ADMIN` | Yes | Yes | Yes | Yes (School) | Yes | Yes | No |
| `MODERATOR` | Yes | No | No | No | Yes | Read-only | No |
| `UNIV_ADMIN` | Yes | Yes | Yes | Yes (All) | Yes | Yes | Yes |
| `ALUMNI` (Policy-gated) | Yes (Mentorship) | No | No | No | Report only | No | No |

## 2.3 Functional Requirements Traceability
- **FR-01 Auth & Identity:** Domain-checked `@vitstudent.ac.in` / `@vit.ac.in` / `@vitalum.ac.in`, `YYXXX0NNN` Vellore reg-no validator, duplicate prevention, scrypt hashing, session revocation, password reset, `EMAIL_ONLY` vs `ADMIN_VERIFIED` separation, DPDP under-18 parental consent gate.
- **FR-02 Profiles & Talent Directory:** Non-CGPA skill/research profiles, privacy toggles (`show_email=0`, `show_reg_no=0` by default), "Open to Collaboration" status, searchable directory.
- **FR-03 Multi-Role Marketplace:** 18 categories aligned with VIT FFCS 5.0 (MDP, Innovative Design, Capstone, TARP, Faculty Research, Hackathons, Startups), independent role vacancies, screening questions, 5 visibility/IP tiers, drafts/duplicate/archive.
- **FR-04 Concurrency-Safe Applications:** Role-specific application, duplicate prevention (`UNIQUE(role_id, applicant_id)`), magic-byte verified attachments, atomic `BEGIN IMMEDIATE` / `FOR UPDATE` acceptance preventing over-recruitment.
- **FR-05 Explainable Hybrid AI Matching:** TF-IDF NumPy cosine similarity + structured skill/school/commitment scoring with human-readable explanations, deterministic fallback, zero sensitive-attribute scoring, and skill-gap analysis.
- **FR-06 Team Workspace, Messaging, Showcase & Governance:** Private team tasks/milestones/resources/discussions/owner succession, privacy-aware DMs & blocking, faculty-verified showcase with student opt-out, moderation queue/appeals, and privacy-preserving admin analytics.
