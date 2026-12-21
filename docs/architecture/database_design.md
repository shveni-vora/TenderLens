# Database Design — TenderLens (MongoDB Atlas)

**Version**: 1.0  
**Last Updated**: 2026-12-18  

---

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o| businesses : owns
    users ||--o{ auth_sessions : signs_in
    users ||--o{ shortlists : saves
    users ||--o{ notifications : receives
    businesses ||--o{ matches : evaluated_for
    data_sources ||--o{ collection_jobs : triggers
    data_sources ||--o{ tenders : supplies
    categories ||--o{ tenders : classifies
    tenders ||--o{ tender_documents : contains
    tenders ||--o{ tender_versions : tracks
    tenders ||--o{ extracted_fields : yields
    tenders ||--o| tender_summaries : summarized_by
    tenders ||--o{ matches : matched_with
    tenders ||--o{ shortlists : shortlisted_in
    collection_jobs ||--o{ processing_logs : emits
```

---

## 2. Collection Schemas, Lifecycle & Indexes (22 Collections)

| # | Collection | Purpose | Unique Keys / Primary Indexes | Lifecycle / Statuses |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `users` | Auth accounts (`customer`, `admin`) | `email` (unique), `role` | `is_active: true/false` |
| 2 | `businesses` | Private business profile, capabilities and tender preferences. Monetary values use Decimal128. | `user_id` (unique), `industry` | `draft`, `active`, `archived` |
| 3 | `tenders` | Canonical tender record (`is_demo` flagged) | `(source_portal, external_id)` (unique), `submission_deadline`, `is_demo`, `status` | `active`, `corrigendum_updated`, `closed`, `cancelled`, `archived` |
| 4 | `tender_documents` | Downloaded NIT/BOQ/ATC PDFs & page counts | `(tender_id, file_hash)` (unique), `tender_id` | `pending`, `downloaded`, `parsed`, `scanned_pdf`, `failed` |
| 5 | `tender_versions` | Historical snapshots when corrigenda arrive | `(tender_id, version_number)` (unique) | `superseded`, `current` |
| 6 | `categories` | Industry, product, and service taxonomy | `slug` (unique), `parent_slug` | `active`, `deprecated` |
| 7 | `extracted_fields` | Page-cited candidates, normalized values and administrator decisions | `(run_id, key)` (unique for extraction runs) | `found`, `missing`, `not_applicable`, `conflict`, `needs_review` |
| 8 | `tender_summaries` | Structured extractive summary + evidence refs | `tender_id` (unique) | `generated`, `stale`, `verified` |
| 9 | `matches` | Business-to-tender match score & gap analysis | `(business_id, tender_id)` (unique), `score` (desc) | `computed`, `stale` |
| 10 | `shortlists` | Owner-private tender notes, tracking state and last reviewed and notified versions | `(user_id, tender_id)` (unique), `(user_id, status, created_at)` | `active`, `archived` |
| 11 | `notifications` | Owner-private deadlines, matches, revisions, cancellations and corrigenda | `(user_id, dedupe_key)` (unique for typed alert keys), `(user_id, is_demo, is_read, created_at)` | `sent`, `read` for in-app delivery |
| 12 | `collection_jobs` | Scheduled & manual ingestion run records | `(source_id, started_at)` | `queued`, `running`, `completed`, `blocked_by_portal`, `failed` |
| 13 | `data_sources` | Registry of portals (GeM, CPPP, State, Upload) | `code` (unique) | `active`, `paused`, `manual_only`, `unavailable` |
| 14 | `processing_logs` | Structured pipeline & error logs | `(job_id, created_at)`, `level` | `INFO`, `WARNING`, `ERROR` |
| 15 | `auth_sessions` | Session ID, owner, rotating refresh digest and expiry | `user_id`, TTL index on `expires_at` | Active until expiration or `revoked_at` |
| 16 | `document_jobs` | Original URL, tender version, processing attempts and outcome | `(tender_id, source_url, tender_version_key)` (unique), `(status, updated_at)` | Discovered, download pending, downloaded, processing, extracted, requires review, failed |
| 17 | `document_pages` | One-based page text, heading and section ranges, table candidates and review codes | `(document_id, extraction_id, page_number)` (unique) | Page records become visible when the artifact publishes the extraction ID |
| 18 | `extraction_runs` | Rule version and document extraction generations for a tender version | `(tender_version_id, extractor_version)` (unique) | `running`, `completed`, `failed` |
| 19 | `tender_insights` | Versioned classification, summaries, and source evidence for one input fingerprint | `(tender_version_id, input_hash)` (unique), `(tender_id, created_at)` | `processing`, `completed`, `failed` |
| 20 | `notification_preferences` | Reminder days and relevance threshold | `_id` is the account ID | Updated independently of the business profile |
| 21 | `automation_state` | Named lease, checkpoint, and active execution ID | `_id` is the job name | Idle or leased until `lease_until` |
| 22 | `automation_runs` | Start and finish timestamps, counters, and failure type | `(job, started_at)`, `started_at` | `running`, `succeeded`, `partial`, `failed`, `abandoned` |

---

## 3. Common Field Standards

- **Identifiers**: MongoDB `ObjectId` `_id` serialized as string `id` at the API boundary.
- **Timestamps**: UTC `created_at` and `updated_at` on all mutable documents.
- **Data Provenance**: `tenders`, `tender_documents`, and `extracted_fields` always carry `source_url`, `is_demo` (`bool`), and `page_number` (where applicable).
- **Schema Validation**: Enforced at the application layer via Pydantic v2 models and optionally at MongoDB collection creation via `$jsonSchema` validators.

MongoDB indexes title, reference, department and external ID for keyword search. Independent multikey indexes cover normalized industry, product, service and location facets. Typed date and Decimal128 fields support range filtering. Personalized filters join current match rows scoped to a business ID, profile timestamp, tender version, pipeline evidence and scoring configuration.
