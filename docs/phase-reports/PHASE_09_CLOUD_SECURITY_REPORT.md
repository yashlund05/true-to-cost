# Phase 9 — Cloud Security Report (Gate C)

- **Cloud Run live IAM / ingress / Secret Manager verification:** **NOT VERIFIED** (no live service deployed; billing disabled).
- **Pre-deployment security posture verified locally & in container (`true-to-cost:phase9`):**
  - Non-root container user `uid=10001(appuser)`, no `.env`/`.git`/keys/`pytest` in image.
  - Zero committed secrets; `.env` verified gitignored (`git check-ignore -v .env`).
  - Note: Rotate the Gemini API key pasted in chat before production deployment and store it only in **Google Secret Manager**.
  - Active `main.py` enforces CSPRNG + SHA-256 expiring/revocable auth, IDOR `403`, rate limiting, upload magic-byte/active-PDF checks, PII redaction, CORS `*` stripping, 5-condition HTTP `403` approval gate, and fail-closed hash-chained audit events.
  - Unmounted routers (`backend/app/routes/{cases,draft}.py`) must remain unmounted until auth/rate-limit/upload guards are wired.
