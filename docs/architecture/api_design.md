# API Design — TenderLens (`/api/v1`)

**Version**: 1.0  
**Last Updated**: 2026-12-18  
**Documentation**: Auto-generated OpenAPI / Swagger UI at `/docs` and ReDoc at `/redoc`.

---

## 1. API Conventions

- **Base Prefix**: `/api/v1`
- **Authentication**: Bearer JWT (`Authorization: Bearer <token>`)
- **Error Envelope**: Standardized JSON error responses with `code`, `message`, `details`, and `request_id`.
- **Role Guards**: `customer` and `admin` roles enforced via FastAPI dependencies (`require_role`).

---

## 2. Endpoint Inventory

### Health & System (Implemented in Phase 1)
- `GET /api/v1/health` — API status and MongoDB `ping` verification.

### Authentication

| Method and path | Request | Success |
| --- | --- | --- |
| POST `/api/v1/auth/register` | JSON `full_name`, `email`, `password`, optional `company_name` | 201 with current user, access JWT and refresh cookie |
| POST `/api/v1/auth/login` | JSON `email` and `password` | 200 with current user, access JWT and refresh cookie |
| POST `/api/v1/auth/refresh` | Refresh cookie, empty body | 200 with current user, new access JWT and rotated refresh cookie |
| POST `/api/v1/auth/logout` | Refresh cookie or valid access JWT, empty body | 204 with session revocation and cookie removal |
| GET `/api/v1/auth/me` | Bearer access JWT | 200 with current account details |

Token responses return `access_token`, `token_type`, `expires_in` in seconds and `user`. Use `Authorization: Bearer <access_token>` for protected requests. The refresh JWT travels in the host-only `tenderlens_refresh` cookie scoped to the versioned auth paths. The cookie uses HttpOnly and SameSite Strict, with Secure in production. Browser callers use `credentials: "include"` for auth POSTs. Use the same site for the UI and API and list the frontend origin in `CORS_ORIGINS`. Use the same hostname for both local services, such as `localhost`.

The access lifetime defaults to 15 minutes. Sessions expire after seven days by default and refreshing preserves that deadline. Presenting an already rotated refresh token revokes its session. Logout invalidates access and refresh tokens for the presented session. Missing, invalid or revoked credentials return 401. Role or origin denials return 403, duplicate registration returns 409, and validation failures return 422. Registration accepts only customer account fields and requires a password of 12 to 128 characters.

To provision an administrator, run the following command from `backend/` using the backend environment and a trusted terminal. It prompts for the password without echo and creates a new account. An existing email causes the command to exit without changing that account.

```powershell
.\.venv\Scripts\python.exe -m app.modules.create_admin --email ops@example.com --full-name "Operations Administrator"
```

### Private business profile

| Method and path | Result |
| --- | --- |
| POST `/api/v1/businesses/me` | 201 after creating the customer's one profile, or 409 if it already exists |
| GET `/api/v1/businesses/me` | 200 with the customer's profile, or 404 if absent |
| PUT `/api/v1/businesses/me` | 200 with the updated profile, or 404 if absent |

These endpoints require a current customer access token. The server derives the owner from the authenticated account. Admin tokens receive 403. The API accepts only the following profile fields and returns those fields with `id`, `created_at` and `updated_at`. PUT replaces editable values. An omitted optional field is cleared and an omitted list becomes empty.

| Fields | Format |
| --- | --- |
| `name`, `business_type`, `industry` | Text. Only `name` is required. |
| `products`, `services`, `locations`, `certifications`, `technical_capabilities`, `preferred_locations` | Lists of up to 50 text entries |
| `experience_years` | Integer from 0 to 200 |
| `annual_turnover_inr`, `preferred_tender_min_inr`, `preferred_tender_max_inr` | Nonnegative decimal strings in INR, with up to two decimal places. A supplied minimum must be at most the supplied maximum. |
| `registration_status`, `other_registration` | Status of `msme`, `other`, `pending` or `unregistered`. Specify a registration type only with `other`. |

### Customer Endpoints (Planned — Phases 2–4)
- `GET /api/v1/tenders` — Search & filter tenders (`q`, `category`, `state`, `source`, `is_demo`, `deadline_before`, `page`, `limit`).
- `GET /api/v1/tenders/{id}` — Full tender detail with overview, financials, eligibility, documents, summary, and page-level `extracted_fields`.
- `GET /api/v1/tenders/{id}/analysis` — Detailed eligibility gap analysis & evidence mapping.
- `GET /api/v1/recommended` — Ranked tender recommendations for the user's business profile.
- `GET /api/v1/shortlists` / `POST /api/v1/shortlists` / `PATCH /api/v1/shortlists/{id}` / `DELETE /api/v1/shortlists/{id}` — Shortlist & bid tracking.
- `GET /api/v1/deadlines` — Upcoming submission deadlines & calendar feed.
- `GET /api/v1/notifications` / `PATCH /api/v1/notifications/{id}/read` — Deadline & match alerts.

### Administrative Endpoints (Phase 1 `/admin/overview` Implemented; Operations Planned)
- `GET /api/v1/admin/overview` — System counts (`admin` only).
- `GET /api/v1/admin/sources` / `POST /api/v1/admin/sources` — Data-source registry & status.
- `GET /api/v1/admin/validation` / `PATCH /api/v1/admin/validation/{field_id}` — Review & verify extracted fields.
- `GET /api/v1/admin/users` / `PATCH /api/v1/admin/users/{id}` — User & role management.
- `GET /api/v1/admin/logs` — Processing & system logs.

### Administrative collection

All routes below require an administrator access token.

| Method and path under `/api/v1/admin` | Result |
| --- | --- |
| GET `/sources` | Source capabilities, probe status, last run and active job details |
| POST `/tenders/import?source_code=rajasthan_sppp` | Synchronous manual metadata job with one to 50 rows. Returns a persisted report. |
| POST `/jobs/{source_code}/run` | Runs the enabled adapter. The only network entry point registered in this phase is the opt-in Rajasthan access probe. |
| GET `/jobs` | Recent jobs, optionally filtered by `source_code` and bounded by `limit` |
| GET `/jobs/{job_id}` and GET `/jobs/{job_id}/logs` | Run result and collection events |
| GET `/tenders/{tender_id}/versions` | Immutable tender versions, most recent first |

Import accepts `records` and an optional `is_demo` boolean, which defaults to false. Per row, supply `external_id` and `source_url`. Optional fields include `reference_number`, `title`, `issuing_organization`, `government_department`, `publication_date`, `submission_deadline`, `opening_date`, `location`, `category`, `estimated_value`, `emd_amount`, `status` and `document_urls`. See the [real notice import example](../verification/rajasthan_notice_sample.json).

Use ISO 8601 or common Indian date formats, with an explicit timezone when available. Unzoned times are interpreted as India Standard Time. Dates without a time retain `date_only` precision and use midnight IST for storage. Send INR amounts as strings. The import records document URLs without fetching or uploading files. Missing and unrecognized optional values are null and distinguishable through `field_status`.

A successful trigger creates a job and returns HTTP 201 with its terminal status and its inserted, updated, duplicate, failed-record and per-field missing counts. A batch may be `partial` when only some rows succeed. A CAPTCHA, authentication redirect or access block produces `blocked_by_portal`. A disabled adapter, an already running job, or an attempt within the request interval returns HTTP 409. Source, job and tender identifiers that do not exist return HTTP 404.

The Rajasthan access probe is disabled by default. Set `COLLECTION_ENABLE_RAJASTHAN_PROBE=true` to enable the one-page diagnostic and use `POST /jobs/rajasthan_sppp/run`. Timeouts, request intervals, retry count, backoff and request caps are configured with the collection settings in [the environment template](../../.env.example).

### Administrative document processing

All routes below require an administrator access token and use the `/api/v1/admin` prefix.

| Method and path | Result |
| --- | --- |
| POST `/tenders/{tender_id}/documents/discover` | Registers the collected document URLs for the current tender version. Repeating discovery for the same version returns the existing jobs. |
| GET `/document-jobs` | Lists document jobs, with optional `tender_id`, `status` and `limit` filters. |
| GET `/document-jobs/{job_id}` | Returns status, attempts, evidence counts, original URLs and available file metadata. |
| POST `/document-jobs/{job_id}/process` | Processes a discovered document and returns the resulting job. |
| POST `/document-jobs/{job_id}/retry` | Retries a failed or abandoned job. An active or completed job returns HTTP 409. |
| GET `/document-jobs/{job_id}/logs` | Returns lifecycle events and failure or review codes. |
| GET `/document-jobs/{job_id}/pages` | Lists extracted page metadata. Supports `after` as a one-based page cursor and `limit`. |
| GET `/document-jobs/{job_id}/pages/{page_number}` | Returns normalized page text, headings, page-local section ranges, table candidates and an evidence reference. |

Documents move from `discovered` through `download_pending`, `downloaded` and `processing` to `extracted`, `requires_review` or `failed`. Processing is started explicitly per document. Jobs can return partial evidence with `requires_review`. Each page reference includes the document ID, original URL and one-based page number. The engine stores files on disk by hash, reuses duplicate content, and stores page records separately in MongoDB. The `DOCUMENT_*` settings in [the environment template](../../.env.example) control approved prefixes, storage and processing limits.

### Administrative extraction review

All routes use the `/api/v1/admin` prefix and require an administrator access token.

| Method and path | Result |
| --- | --- |
| POST `/tenders/{tender_id}/extraction-runs` | Runs extraction for the current tender version or the specified `version_id` query parameter. Repeating the same rules and document evidence returns the existing run. |
| GET `/extraction-runs` | Lists recent runs. Supports `tender_id` and `limit`. |
| GET `/extraction-runs/{run_id}` | Returns rule version, source inputs, page count, coverage flag and run status. |
| GET `/extraction-runs/{run_id}/fields` | Returns the results with their candidates and citations. Supports filtering by machine `status`. |
| PATCH `/extraction-runs/{run_id}/fields/{field_key}/review` | Records `accept_candidate`, `requires_review`, or `reject`. All decisions require a reason. Acceptance requires a validated candidate ID from the field. |

Machine statuses are `found`, `missing`, `not_applicable`, `conflict`, and `needs_review`. Candidate evidence includes the source URL, document ID, original excerpt and one-based page number. The candidate also carries its original and normalized values, method, validation status and rule-based confidence indicator. INR amounts use decimal strings. Dates include a precision label and a local clock time when explicitly available. Missing or unresolved values have a null selected value. Review decisions and reviewer history are separate from machine results.

Extraction uses published page generations scoped to the requested tender version. Incomplete documents or processing limits set `incomplete_evidence`. The [evaluation report](../verification/information_extraction.md) contains the labelled sample and actual field-level results.

### Administrative tender insights

Both routes require an administrator access token and accept an optional `version_id` query parameter.

| Method and path | Result |
| --- | --- |
| POST `/api/v1/admin/tenders/{tender_id}/insights` | Generates or reuses classification and summaries for the selected tender version. Returns `cache_hit` and records the rule versions and document hashes. |
| GET `/api/v1/admin/tenders/{tender_id}/insights` | Returns the completed insights for the current evidence. Returns 404 if that evidence has no generated result. |

Multi-label classifications are available for industry, product, service, location, department and procurement type. Each label includes its matching evidence or appears as `Unclassified` when evidence is insufficient. The automatically generated summary returns card, overview, finance, eligibility, technical, deadline and source-condition sections. It also exposes evidence coverage and unresolved fields. Document citations include the document ID, original URL and one-based page number. Registry metadata is identified separately.

The cache is scoped to a tender version and covers document hashes, page processing generations, extraction inputs, effective review decisions, and classifier and summarizer versions. Subsequent reads of the same completed results do not process PDF pages again. Concurrent requests for a snapshot already being generated return HTTP 409. See the [real-document evaluation](../verification/tender_insights.md).

### Customer tender matching

These endpoints use the signed-in customer's active business profile. Responses with private match explanations use `Cache-Control: no-store`.

| Method and path | Result |
| --- | --- |
| GET `/api/v1/matches` | Scored candidate list with optional `min_score`, `eligibility`, `include_expired` and `limit`. The default window contains current tenders with known deadlines. |
| GET `/api/v1/tenders/{tender_id}/match` | Public tender details and the current customer's matching explanation. Historical notices can be inspected here. |

Eligibility uses `meets_verified_requirements`, `does_not_meet_requirements` or `requires_verification`. The result includes individual checks, profile declarations where comparable, missing requirements, concerns and source evidence. Relevance contains a 0 to 100 score, the weighted breakdown, matching capabilities and reasons. A failed check keeps its fail status at every relevance score.

The list returns `profile_required` and an empty array if the customer has no active profile. The detail route returns public metadata with a null match in that case. Candidate counts and the candidate window flag describe the search scope. The [scoring and verification report](../verification/business_matching.md) explains the formula, default deadline behavior and limits.

### Customer search and workspace

These routes require a customer access token. Shortlists, saved notes, notification preferences, notification history, and personalized search use the authenticated customer's identity. List endpoints return `items`, `page`, `limit`, and `total`.

| Method and path | Result |
| --- | --- |
| GET `/api/v1/tenders` | Search published records. Supports `q`, `title`, `reference`, `department`, `industry`, `product_category`, `service_category`, `location`, `source`, `status`, `value_min`, `value_max`, `emd_min`, `emd_max`, `published_from`, `published_to`, `deadline_from`, `deadline_to`, `eligibility`, and `min_score`. |
| GET `/api/v1/shortlists` | Saved tenders with notes, tracking status, milestone dates, and an indicator for unseen modifications. |
| GET, PUT, PATCH, DELETE `/api/v1/shortlists/{tender_id}` | Read saved state, save idempotently, edit `notes` or `tracking_status`, set `mark_seen`, or remove. Removal returns 204. Saving again restores notes and tracking status. |
| GET `/api/v1/shortlists/{tender_id}/versions` | Page through recorded versions with changed field names, source and corrigendum links, and submission dates. |
| GET `/api/v1/deadlines` | `start` and `end` select up to 94 inclusive IST dates. Returns calendar `items`, the next ten `upcoming` milestones, and a count of saved tenders with an unverified submission date. |
| GET, PUT `/api/v1/notification-preferences` | Read or replace `reminder_days` and `match_threshold`. Defaults are 7, 3 and 1 days, with a relevance threshold of 60. An empty list disables deadline reminders. |
| GET `/api/v1/notifications` | Page through private alerts with `unread_only` and a total `unread` count. |
| PATCH `/api/v1/notifications/{notification_id}/read` | Mark an owned notification as read. Returns 204. |
| GET `/api/v1/admin/automation/runs` | Administrator-only paged history of worker job status, timings and counters. |

Search uses MongoDB's text index for `q` and case-insensitive prefixes for title, reference, and department. It applies inclusive INR and IST date bounds. An amount filter requires a known amount. Sort choices are `newest`, `deadline`, `value_asc`, `value_desc`, `keyword` and `relevance`. `keyword` requires `q`. Relevance and eligibility filtering use current cached matches for the caller's business. A profile edit or evidence revision can temporarily remove a result until scoring refreshes. The recommendation engine uses a bounded candidate window.

Shortlist tracking values are `saved`, `reviewing`, `preparing`, `submitted`, and `passed`. The modification marker tracks the latest version explicitly reviewed by the customer. Reminders use local calendar days, and a date-only submission remains due through its local date. Manual imports support explicit `corrigendum_urls` alongside `document_urls`. A source must identify the corrigendum to trigger that notification type.
