# Data Source Risks & Mitigations — TenderLens

**Research Date**: 2026-12-18  
**Prepared For**: TenderLens  

---

## 1. Risk Register

| Risk ID | Category | Description | Likelihood | Impact | Mitigation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **R1** | **Legal / Compliance** | Portal Terms of Use prohibit automated scraping or bypassing CAPTCHAs (GeM, CPPP, GePNIC, KPPP, nProcure). | High | Critical | Never bypass CAPTCHAs/auth; classify CAPTCHA-gated portals as `Manual import only`; use low-rate polite polling only on unrestricted public pages. |
| **R2** | **Technical / Anti-Bot** | WAFs, IP throttling, `403`/`502` responses, or sudden CAPTCHA insertion on GeM/SPPP. | High | High | Implement circuit breakers in connectors: abort immediately on CAPTCHA/`403`/`429`, log in `ingestion_jobs`, and fall back to manual PDF upload. |
| **R3** | **SSL / Network Issues** | Indian state portals (e.g., `tender.nprocure.com` observed `2026-12-18`) can have incomplete intermediate SSL certificate chains in Python `certifi`. | Medium | Medium | Do not blindly disable SSL verification (`verify=False`) in production; document CA bundle requirements or rely on manual upload for affected portals. |
| **R4** | **HTML / DOM Fragility** | Portals frequently change Tapestry/ASP.NET/SPA layouts or XHR payloads without notice. | High | Medium | Isolate each portal in its own `BasePortalConnector` adapter with schema validation and automated smoke tests. |
| **R5** | **PDF Quality & Scanned NITs** | Some state/CPPP tender notices are scanned image PDFs rather than selectable text, causing empty PyMuPDF text extraction. | Medium | High | Detect low-text-density PDFs (`chars_per_page < threshold`) and flag them explicitly as `"scanned_pdf_requires_review"` instead of silently returning empty/wrong fields. |
| **R6** | **Conflicting / Stale Data** | Corrigenda change deadlines or EMD amounts after initial publication. | High | High | Track `corrigendum` documents, preserve conflicting values with source page references, and surface `"needs_verification"` flags in the UI. |
| **R7** | **Demo vs. Real Data Mixing** | Accidental display of mock/test tenders alongside real government tenders. | Medium | Critical | Enforce a mandatory boolean `is_demo` field in MongoDB schemas, API responses, and distinct UI badges. |

---

## 2. Verification & Monitoring Plan

- **Admin Ingestion Dashboard**: Display per-source health (`last_run_at`, `status`, `records_ingested`, `error_reason`).
- **Pre-Flight Checks**: Before enabling any scheduled connector, run a single-page health check verifying HTTP status, absence of CAPTCHA, and expected DOM/JSON structure.
