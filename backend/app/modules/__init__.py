"""Independent domain module boundaries for TenderLens.

Planned modules:
- auth_rbac: Authentication & role-based authorization
- user_management: User lifecycle & admin controls
- business_profile: MSME/company profile & capability store
- tender_collection: Compliant portal adapters & scheduler
- document_download: Document fetching & hash deduplication
- pdf_processing: PyMuPDF page-indexed text extraction
- information_extraction: Regex & rule-based field extractors
- tender_classification: Industry, product & geography taxonomy
- intelligent_summarization: Extractive page-cited summaries
- business_matching: Scikit-learn TF-IDF & eligibility matcher
- search_filtering: Keyword & multi-facet tender search
- shortlisting: Saved tenders & bid status workflow
- deadline_tracking: Submission & EMD calendar tracking
- notifications: Deadline & match alerts
- admin_monitoring: Source health, validation & processing logs
"""

DOMAIN_MODULES = [
    "auth_rbac",
    "user_management",
    "business_profile",
    "tender_collection",
    "document_download",
    "pdf_processing",
    "information_extraction",
    "tender_classification",
    "intelligent_summarization",
    "business_matching",
    "search_filtering",
    "shortlisting",
    "deadline_tracking",
    "notifications",
    "admin_monitoring",
]
