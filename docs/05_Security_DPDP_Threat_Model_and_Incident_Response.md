# 5. Security Assessment, DPDP Compliance, Threat Model & Incident Response Plan

## 5.1 Indian DPDP Act 2023 & DPDP Rules 2025 Alignment
Notified via `G.S.R. 846(E)` on 14 November 2025 with Phase 3 substantive obligations commencing 13/14 May 2027 ([MeitY](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa); [PIB 2190655](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2190655)):
- **Standalone Consent Notice (Rule 3):** Presented directly during registration independent of general guidelines, stored in `dpdp_consents` with version tag `v1.0-DPDP-Rules-2025`.
- **Section 9 Under-18 Freshmen Safeguards:** Registration captures under-18 status and requires parent/guardian contact (`parental_consent_status = PENDING`) for Rule 10 verifiable consent unless operated directly by VIT under the [Fourth Schedule Part A Item 3](https://www.dpdpa.com/schedule/schedule4.html) educational institution exemption. Behavioural tracking and targeted advertising are strictly absent platform-wide.
- **Data Principal Rights (Sections 11–14):** Self-service JSON export (`GET /api/v1/admin/dpdp/my-data-export`) and account PII erasure (`POST /api/v1/admin/dpdp/request-erasure`) anonymize identifiers while retaining immutable security audit logs for 1 year per Rule 6(1)(e) ([DPDP Reference Hub Rule 6](https://dpdpservices.in/rules/security-safeguards/)).

## 5.2 OWASP Top 10:2025 & ASVS 5.0.0 Controls
Grounded in [OWASP Top 10:2025](https://top10.owasp.org/2025/0x00_2025-Introduction/) and [OWASP ASVS 5.0.0](https://asvs.owasp.org/):
- **A01 Broken Access Control:** Every endpoint enforces server-side RBAC (`require_roles`), object-level ownership/membership checks, and private project visibility redaction.
- **A04 Cryptographic Failures:** `scrypt` password hashing (`N=16384, r=8, p=1`), 256-bit random session tokens, HttpOnly/SameSite cookies, TLS 1.3 via Nginx.
- **A05 Injection:** 100% parameterized SQL queries (`?`), HTML entity escaping (`sanitize_text`), strict CSP (`default-src 'self'`).
- **A07 Authentication Failures:** 5-attempt lockout, generic login errors (anti-enumeration), CSRF double-submit token validation on cookie mutations.
- **File Upload Safety (ASVS V5):** Extension allowlist (PDF/PNG/JPG), 2 MB cap, magic-byte header verification, and active `<script>` scanning.

## 5.3 Incident Response Plan (DPDP Rule 7 — 72-Hour SLA)
1. **Detection & Containment (0–2 hrs):** Alert triggered from `audit_logs` / Nginx 4xx/5xx anomalies; revoke compromised sessions (`UPDATE sessions SET revoked_at = NOW()`), rotate `VNEXUS_SECRET_KEY`.
2. **Assessment & Forensic Preservation (2–12 hrs):** Snapshot PostgreSQL WAL & audit logs; determine affected Data Principals and PII scope.
3. **Notification (Without Delay / <=72 hrs):** Issue plain-language notice to affected VIT users without delay and submit detailed breach report to the Data Protection Board of India within 72 hours per [DPDP Rule 7](https://www.dpdpa.com/dpdparules/rule7.html).
