# 6. Automated Testing, Security Verification & Load Benchmark Report

## 6.1 Automated Test Suite Results (`python3 tests/run_tests.py`)
**Result: 8 / 8 Automated Test Suites PASSED (0 Failures)** on isolated synthetic SQLite WAL database:
1. `test_health_and_owasp_security_headers` — Verified `/api/v1/health` and `CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`.
2. `test_registration_validation_and_duplicate_prevention` — Verified `@vitstudent.ac.in` enforcement, `YYXXX0NNN` Vellore reg-no regex (rejecting `1xxx` Chennai series), blocked `UNIV_ADMIN` self-reg (403), DPDP Section 9 minor parent-email gate, duplicate 409 rejection, and email verification.
3. `test_rbac_and_privacy_defaults` — Verified students get 403 on `/api/v1/admin/analytics` and `/api/v1/moderation/queue`; peer profile queries hide `email` and `registration_number` by default.
4. `test_private_project_visibility_and_expired_deadlines` — Verified student endorsement spoofing downgraded to `INDEPENDENT_STUDENT`, `INVITATION_ONLY` project returns 403 to outsiders, expired deadlines excluded from active discovery and blocked on apply.
5. `test_concurrent_vacancy_acceptance_race_condition` — **6 concurrent threads** fired simultaneous `ACCEPTED` decisions on a **1-vacancy role**: **strictly 1 succeeded (200)** and **5 were rejected (409 Conflict)**, proving zero over-recruitment under race conditions.
6. `test_hybrid_matching_fallback_and_skill_gaps` — Verified explainable `HYBRID_AI` recommendations, automatic `DETERMINISTIC_FALLBACK` mode, and missing-skill coverage calculation.
7. `test_security_sqli_xss_uploads_and_dpdp_rights` — Verified SQLi payload neutralization, `<script>` escaping, magic-byte rejection of malicious `.pdf` (400), acceptance of valid PDF (200), non-member workspace 403, and DPDP Section 11 JSON export.
8. `test_suspended_account_blocked_and_dpdp_erasure` — Verified admin suspension blocks login (403) and DPDP Section 12 erasure anonymizes PII and immediately revokes active sessions (401).

## 6.2 Actual Measured VM Load Benchmark vs. Production Targets
*Measured on sandbox VM (2 vCPU, 7.8 GiB RAM, 2 Uvicorn workers, SQLite WAL, synchronous per-request HTTP connections) — strictly separated from production targets:*

| Scenario | Total Requests | Measured Throughput | Measured P50 (ms) | Measured P95 (ms) | Measured P99 (ms) | Error Rate |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **50 Concurrent** | 200 | 27.8 req/s | 1,804.5 ms | 2,303.9 ms | 2,392.1 ms | **0.0%** |
| **100 Concurrent** | 400 | 29.1 req/s | 2,133.2 ms | 3,848.5 ms | 4,483.2 ms | **0.0%** |
| **250 Concurrent** | 600 | 28.4 req/s | 3,899.3 ms | 8,208.5 ms | 10,393.9 ms | **0.0%** |
| **500 Concurrent** | 800 | 28.6 req/s | 3,823.6 ms | 8,387.9 ms | 11,198.5 ms | **0.0%** |

![Measured Load Benchmark](assets/load_benchmark.png)

### Workload Model & Production Capacity Targets (40,000+ Registered Users)
- **Normal Daily Usage:** ~1,500–3,000 DAU (~50–150 concurrent users, ~25–60 req/s).
- **Peak Academic / graVITas Hackathon Surge:** ~2,500–5,000 concurrent users (~200–500 req/s read-heavy).
- **Production SLA Targets (PostgreSQL 16 + PgBouncer + Redis 7 + 8 Uvicorn workers across 2× 4-vCPU nodes):** P95 < 250 ms for cached discovery/profile reads, P95 < 500 ms for transactional writes, <0.1% error rate.
- **Note on 1,000–5,000 Concurrent Testing:** Because this offline 2-vCPU VM saturates SQLite WAL at ~29 req/s, full 1,000–5,000 concurrent testing must be executed on the staged PostgreSQL 16 + Redis deployment using `k6` or `Locust` prior to university-wide launch.
