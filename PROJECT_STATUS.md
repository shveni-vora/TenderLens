# TenderLens — Project Status

**Current Phase**: Customer workspace and scheduled automation
**Last Updated**: 2026-12-21

---

## Completed Features

### Customer workspace and scheduled automation

- Indexed keyword search supports tender metadata, classifications, INR ranges, IST dates, and current private match filters with server pagination and sorting.
- The customer dashboard, search, shortlist, calendar and notification feed use live APIs. Shortlists support private notes, tracking status, modification history and expiry. The calendar distinguishes date-only milestones from precise deadlines.
- In-app alerts cover new relevant tenders, deadline reminders, shortlisted modifications, cancellations and explicitly identified corrigenda. MongoDB stores customer preferences and deduplicates alerts.
- A separate APScheduler worker runs permitted collection, PDF and extraction processing, recommendation refresh and reminders. MongoDB stores leases, checkpoints and execution history, which administrators can inspect under Scheduled Jobs. [Scheduling and hosting guide](docs/architecture/scheduling.md)
- Verification passed for 62 backend tests with MongoDB 8.0 enabled, eight frontend tests and the production build. All four worker CLI jobs persisted execution records in a disposable MongoDB database.

### Business-to-tender matching

- Mandatory eligibility checks are independent of the configured relevance score. Missing and conflicting evidence require verification.
- Customer recommendations and live tender details show personalized scores, checks and source citations. The active list excludes expired tenders by default and supports relevance and eligibility filters.
- The [matching verification report](docs/verification/business_matching.md) records the results from three fictional profiles and three official tender notices.

### Tender classification and summarization

- Evidence-aware rules classify tenders across 15 industries and six dimensions. Each automatically generated summary uses cited excerpts and validated extraction results.
- The admin API exposes generation and retrieval. A versioned cache reuses unchanged evidence and refreshes after document or reviewer changes.
- The [evaluation report](docs/verification/tender_insights.md) records classification results, summary accuracy, citation checks, and examples from three official tender PDFs.

### Rule-based information extraction

- The extraction engine produces evidence-backed candidates for 24 financial, date, eligibility and technical fields. It validates typed values, preserves conflicts, and distinguishes missing and explicitly inapplicable fields.
- Administrators can run extraction on a tender version, inspect supporting pages and record review decisions with an audit history.
- A labelled sample of three official PDF pages scored 27 of 31 exact checks and recovered 15 of 19 labelled values. See the [field-level evaluation](docs/verification/information_extraction.md) for the misses and scope of the sample.

### Document processing

- Administrators can discover the document links for a tender version, download and process each permitted PDF, inspect page evidence and retry failed jobs.
- PDF files are stored privately by SHA-256. MongoDB stores lifecycle metadata, logs and bounded page text, headings and table candidates.
- PyMuPDF processed two official Rajasthan notice PDFs. One page yielded usable text and five pages required OCR or manual review. See the [verification report](docs/verification/document_processing.md).

### Tender collection

- Administrators can import official notice metadata, inspect source health and job logs, and view tender revisions.
- The Rajasthan access probe is opt-in and verified to stop at the CAPTCHA. The reusable static adapter supports reviewed listing, pagination and detail routes. No unattended government portal collector is enabled.
- A real MongoDB verification imported two official Rajasthan notices, detected two duplicates on replay and recorded zero failed records. See the [verification report](docs/verification/collection_engine.md) for missing fields and source restrictions.

### Architecture Documentation (`docs/architecture/`)
- `docs/architecture/system_architecture.md`: End-to-end layered architecture & monorepo layout with Mermaid diagram.
- `docs/architecture/database_design.md`: MongoDB ER diagram, lifecycle statuses, and indexes for 22 collections.
- `docs/architecture/api_design.md`: Versioned `/api/v1` REST API contracts and RBAC rules.
- `docs/architecture/data_flow.md`: Ingestion, PyMuPDF page-evidence, and corrigendum conflict sequence diagram.
- `docs/architecture/security_design.md`: Argon2id, JWT, RBAC, and portal compliance controls.

### Research Documentation (`docs/research/`)
- Market Research & Business Analysis: `competitor_analysis.md`, `market_research.md`, `problem_statement.md`, `product_differentiators.md`.
- Data-Source Feasibility Research: `data_source_feasibility.md`, `portal_comparison.md`, `data_collection_strategy.md`, `data_source_risks.md`.

### Backend (`backend/` & `scripts/`)
- FastAPI app (`/api/v1`, Swagger `/docs`, ReDoc `/redoc`), structured JSON logging (`app/core/logging.py`), centralized exception handlers with `X-Request-ID` (`app/core/exceptions.py`).
- Argon2id + JWT authentication & `customer`/`admin` RBAC (`app/api/routes/auth.py`, `admin.py`, `health.py`).
- MongoDB collection schemas and indexes, 15 domain module boundaries, and `scripts/verify_db.py`.

### Frontend (`frontend/`)
- Enterprise SaaS navy/slate/teal UI with light & dark mode (`ThemeContext`), collapsible sidebar (`AppShell`), `TenderCard`, loading skeletons, empty states, and error states.
- **5 Public Pages**: Landing (`/`), About (`/about`), Features (`/features`), Login (`/login`), Register (`/register`).
- **10 Customer Portal Pages**: Overview (`/dashboard`), Discover (`/tenders`), Tender Details (`/tenders/:id`), AI Analysis (`/analysis`), Recommended (`/recommended`), Shortlisted (`/shortlisted`), Deadline Calendar (`/deadlines`), Business Profile (`/profile`), Notifications (`/notifications`), Settings (`/settings`).
- **9 Administrative Portal Pages**: Admin Overview (`/admin` with Recharts), Tenders (`/admin/tenders`), Data Sources (`/admin/sources`), Doc Processing (`/admin/processing`), Extraction Validation (`/admin/validation`), Collection Jobs (`/admin/jobs`), User Management (`/admin/users`), System Logs (`/admin/logs`), Settings (`/admin/settings`).
- All non-API tender/pipeline views use clearly badged `DEMO` fixtures.
- Vitest covers public routing, recommendation filters, tender search, saving and editing a shortlist, opening version history, changing reminders and reading notifications.

---

## Known Limitations

- Set `TENDERLENS_TEST_MONGODB_URI` to enable native MongoDB verification of keyword indexing, catalog filters and the customer workspace. The test uses a disposable database and imports two verified Rajasthan notice records.
- The APScheduler collection run currently records zero permitted sources. Official notices can be imported manually and enter scheduled PDF processing where their document links are permitted.
- The legacy AI Analysis preview and several administrative screens still use labelled demo data.

## Authentication and profile verification

- Sixteen automated backend tests and four frontend tests passed. The TypeScript and Vite production build passed.
- The separate MongoDB 8.0 schema test passed against a disposable local database.
- Headless Chrome completed registration, profile creation, reload with session restoration, profile editing, logout, login and a read of the saved profile against the running API and local MongoDB.

---

## Pending Tasks

- Connect remaining legacy administrative screens to existing pipeline APIs.
- Enable unattended portal adapters after obtaining and verifying source authorization.
