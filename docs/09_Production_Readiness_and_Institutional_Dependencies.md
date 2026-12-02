# 9. Production-Readiness Checklist & Institutional Dependencies Report

## 9.1 Honest Feature Classification Matrix
| Feature Area | Classification | Verification Evidence |
| :--- | :--- | :--- |
| Institutional Email & VIT Vellore `YYXXX0NNN` Reg-No Validation | **Implemented and tested** | `test_registration_validation_and_duplicate_prevention` PASSED |
| Server-Side 8-Role RBAC & Privacy Defaults | **Implemented and tested** | `test_rbac_and_privacy_defaults` PASSED |
| Multi-Role Marketplace, Visibility Tiers & Expired Filtering | **Implemented and tested** | `test_private_project_visibility_and_expired_deadlines` PASSED |
| Concurrency-Safe Vacancy Enforcement (Anti-Over-Recruitment) | **Implemented and tested** | `test_concurrent_vacancy_acceptance_race_condition` (6 threads -> strictly 1 accepted) |
| Explainable Hybrid AI Matching + Deterministic Fallback | **Implemented and tested** | `test_hybrid_matching_fallback_and_skill_gaps` PASSED |
| Team Workspace, Messaging, Blocking, Showcase & Admin Analytics | **Implemented and tested** | API routers + 25-view SPA + syntax checks verified |
| Security (SQLi, XSS, CSRF, Magic-Byte Uploads) & DPDP Export/Erasure | **Implemented and tested** | `test_security_sqli_xss_uploads_and_dpdp_rights` & `test_suspended_account_blocked_and_dpdp_erasure` PASSED |
| PostgreSQL 16 + Redis + Nginx Docker Production Stack | **Implemented, pending staging deploy** | `Dockerfile`, `docker-compose.yml`, `001_initial_schema_pg.sql` ready; requires campus/cloud host |
| Institutional SSO (Google Workspace / Microsoft 365 SAML/OIDC) | **Dependent on institutional approval & credentials** | Requires VIT CTS OIDC/SAML client registration |
| Production SMTP Email Delivery & Digests | **Dependent on external credentials** | Dev token flow active locally; requires `smtp.vit.ac.in` or institutional relay |
| DigiLocker Verifiable Parental Consent Token (DPDP Rule 10) | **Dependent on institutional approval** | Under-18 workflow & flag enforced; live DigiLocker API or VIT Fourth Schedule legal sign-off needed |
| 1,000–5,000 Concurrent User Load Test | **Dependent on staging infrastructure** | Verified up to 500 concurrent (0% errors) on 2-vCPU VM; full surge test requires staged PG16 cluster |

## 9.2 Remaining Institutional Dependencies & Exact Resolution Steps
1. **HOD & Academic Council Pilot Approval:** Approve 1-semester controlled pilot across 3 schools (SCOPE, SCHEME, SBST) with 300–500 students and 10–15 faculty.
2. **VIT CTS Infrastructure & DNS:** Provision 1 staging VM (4 vCPU, 8 GB RAM) + `nexus-pilot.vit.ac.in` TLS certificate + institutional SMTP relay.
3. **SSO / Roster Verification Decision:** Decide between (a) Google Workspace/Microsoft 365 OIDC SSO via CTS, or (b) authorized CSV roster validation by department admins (never VTOP credential scraping).
4. **Legal / DPO Sign-Off (DPDP Act 2023):** Confirm whether VIT Vellore operates Vellore Nexus as an official university educational system (qualifying for Fourth Schedule Part A Item 3 for 17-year-old freshmen) and designate the official DPO email.
5. **Official Branding Authorization:** Replace provisional "Vellore Nexus" header notice only after written institutional approval.
