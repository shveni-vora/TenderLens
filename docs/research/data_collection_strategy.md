# Data Collection Strategy — TenderLens

**Research Date**: 2026-12-18  
**Prepared For**: TenderLens  
**Guiding Principle**: Never bypass CAPTCHA, authentication, or rate limits; clearly separate real public data from demonstration/testing data (`is_demo: true/false`); preserve `source_url`, `document_ref`, and `page_number` for every extracted fact.

---

## 1. Recommended Initial MVP Data-Source Scope

Because major NIC GePNIC portals (CPPP, Maharashtra) as well as Gujarat (nProcure) and Karnataka (KPPP) enforce CAPTCHAs on public search and document downloads, attempting to brute-force or bypass them is both non-compliant and technically fragile.

Instead, TenderLens should adopt a **3-Channel Extensible Ingestion Architecture**:

1. **Channel A — Direct Tender Document & Metadata Import (Day-1 Universal Coverage)**:
   - Allow Customers and Admins to upload downloaded NIT/Bid PDFs (from *any* portal: GeM, CPPP, Mahatenders, nProcure, KPPP) or structured CSV/JSON exports.
   - Immediately unlocks **PyMuPDF** page-level extraction, eligibility checks, and business matching for real tenders without touching portal anti-bot defenses.
2. **Channel B — Polite Public-Page / Feed Connectors (GeM & Transparency Portals)**:
   - Implement a modular `BasePortalConnector` interface with strict rate limiting (e.g., 1 request / 3–5 seconds), transparent User-Agent, and automatic backoff on `403`/`429`/`502` or CAPTCHA detection.
   - **Initial Connector**: **GeM Public Bids (`bidplus.gem.gov.in`)** using Playwright/Requests only on publicly accessible, non-CAPTCHA pages, plus optional **Rajasthan SPPP** (`sppp.rajasthan.gov.in`) metadata polling.
3. **Channel C — Clearly Labeled Demonstration Dataset (`is_demo: true`)**:
   - Provide a curated, realistic sample dataset (clearly badged `DEMO` in the UI and API) for offline testing, demos, and onboarding when live portal feeds are rate-limited or unavailable.

---

## 2. Extensible Connector Architecture

```text
ingestion/
├── connectors/
│   ├── base.py          # Abstract BasePortalConnector (fetch_listings, download_doc, health_check)
│   ├── gem.py           # GeM public bid listing connector (rate-limited, CAPTCHA-aborting)
│   ├── sppp_rj.py       # Rajasthan SPPP public notice connector (optional Tier 2)
│   └── manual_import.py # PDF + metadata upload handler (supports CPPP, MH, GJ, KA, etc.)
├── parser/
│   └── pdf_extractor.py # PyMuPDF page-indexed text & field extraction
└── scheduler.py         # APScheduler jobs with job-run logging in MongoDB (ingestion_jobs)
```

### Mandatory Guardrails in Every Connector
- **CAPTCHA / Block Detection**: If any response contains a CAPTCHA challenge, login redirect, or HTTP `403`/`429`, the connector **immediately aborts** that run, logs `status: "blocked_by_portal"` in `ingestion_jobs`, and surfaces the alert in the Admin Console.
- **Provenance**: Every tender record stores `source_portal`, `external_id`, `source_url`, `ingested_at`, and `is_demo`.
- **Idempotency**: Compound unique index on `(source_portal, external_id)` prevents duplicate tenders across scheduled runs.

---

## 3. Long-Term Path for CAPTCHA-Gated Portals

- **Official API / XML Onboarding**: Apply for authorized data-sharing or NIC/GeM partner integration once TenderLens reaches commercial scale.
- **Licensed Aggregator Feeds**: Optionally integrate a commercial B2G data API as a pluggable connector if enterprise customers require automated Pan-India GePNIC coverage.
