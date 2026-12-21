# Data Flow — TenderLens

**Version**: 1.0  
**Last Updated**: 2026-12-18  

---

## 1. End-to-End Tender Ingestion & Intelligence Flow

```mermaid
sequenceDiagram
    participant Source as Portal / Manual Upload
    participant Job as Collection Engine
    participant Doc as Document Processor (PyMuPDF)
    participant Intel as Intelligence Engine
    participant DB as MongoDB Atlas
    participant UI as Customer / Admin UI

    Source->>Job: Public listing or uploaded NIT/BOQ PDF
    Job->>Job: Check CAPTCHA / rate limit / schema
    Job->>DB: Upsert tender (is_demo, source_url) + log collection_job
    Job->>Doc: Pass PDF file reference
    Doc->>Doc: Extract text per page (1..N), check text density
    Doc->>DB: Store tender_documents (parsed or scanned_pdf)
    Doc->>Intel: Page-indexed text
    Intel->>Intel: Regex/Rules -> Value, EMD, Deadlines, Eligibility
    Intel->>Intel: Scikit-learn TF-IDF -> Category & Business Match
    Intel->>DB: Save extracted_fields (with page_number), tender_summaries, matches
    DB->>UI: Render Tender Card, Detail Sections & Page Evidence
```

---

## 2. Corrigendum & Conflict Handling Flow

1. When an updated notice or corrigendum arrives for an existing `(source_portal, external_id)`, a snapshot is appended to `tender_versions`.
2. If an extracted field (e.g., `submission_deadline` or `emd_amount`) differs from the previous version, both values are preserved in `extracted_fields` with `validation_status: "conflicting"` and their respective `document_ref` and `page_number`.
3. The Admin **Extraction Validation** queue highlights conflicts for review, and the Customer UI displays a clear verification badge.
