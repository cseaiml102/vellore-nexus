# 7. Deployment Strategy, Operations & Infrastructure Cost Estimates (INR)

## 7.1 Environment Promotion Pipeline
1. **Local Dev:** SQLite WAL + `python3 db/seed.py` + `uvicorn --reload`.
2. **Staging:** Docker Compose (`Nginx + FastAPI + PostgreSQL 16 + Redis 7`) on campus VM or Indian cloud region (`ap-south-1` Mumbai / `asia-south1` Mumbai for DPDP data localization).
3. **Production:** 2× stateless FastAPI app instances behind Nginx TLS 1.3 + Managed/On-Prem PostgreSQL 16 (daily encrypted `pg_dump` + WAL archiving) + Redis 7 + S3-compatible object storage (MinIO on-prem or AWS S3 Mumbai).

## 7.2 Estimated Operating Costs in INR (Indicative, 2026 Indian Cloud vs. VIT On-Premises)
| Deployment Tier | Expected Concurrency | Recommended Sizing | Est. Cloud Cost (INR / Month) | VIT On-Premises Server Cost |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1: Departmental Pilot** (SCOPE + SCHEME + SBST, ~2,000 users) | 50–150 concurrent | 1× 4 vCPU / 8 GB RAM app + DB + Redis | **₹6,500 – ₹10,000 / mo** (~₹0.9L/yr) | **₹0 incremental** on existing VIT CTS VM |
| **Phase 2: University-Wide Steady State** (40,000+ registered) | 300–1,000 concurrent | 2× 4 vCPU / 8 GB app + Managed PG 16 (4 vCPU/16 GB) + Redis + S3/Backups | **₹28,000 – ₹45,000 / mo** (~₹4.2L/yr) | **₹0–₹8,000 / mo** (CTS rack + domain/SMTP) |
| **Phase 3: Peak Surge** (graVITas / Hackathon / FFCS Deadlines) | 2,500–5,000 concurrent | Auto-scale to 4× 4 vCPU app nodes + PG read replica (2 weeks/yr) | **+₹8,000 – ₹15,000** burst | Pre-allocated CTS cluster burst |

*Recommendation:* Hosting on **VIT Vellore CTS on-premises infrastructure** eliminates external cloud vendor lock-in, keeps all student PII inside campus boundaries for DPDP compliance, and reduces recurring operating expense to near-zero.
