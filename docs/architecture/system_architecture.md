# System Architecture — TenderLens

**Version**: 1.0  
**Last Updated**: 2026-12-18  

---

## 1. High-Level Architecture

TenderLens follows a modular, layered architecture separating data collection, document processing, lightweight deterministic/NLP intelligence, REST APIs, and dual-role SaaS portals (Customer & Admin).

```mermaid
flowchart LR
    subgraph Sources["Public Procurement Sources"]
        GeM["GeM (gem.gov.in)"]
        CPPP["CPPP (eprocure.gov.in)"]
        States["State Portals (MH / GJ / KA / RJ)"]
        Manual["Manual PDF & CSV Upload"]
    end

    subgraph Ingestion["Data Collection Engine"]
        Adapters["Portal Adapters (Rate-Limited, CAPTCHA-Safe)"]
        Scheduler["APScheduler Jobs"]
        Validator["Schema & Provenance Validator"]
    end

    subgraph Processing["Document Processing Engine"]
        Downloader["Document Downloader"]
        PyMuPDF["PyMuPDF Page Extractor"]
        Cleaner["Text Cleaner & Evidence Mapper"]
    end

    subgraph Intelligence["Tender Intelligence Engine"]
        Extractor["Regex & Rule Extractors"]
        Classifier["Industry & Geography Classifier"]
        Summarizer["Extractive Summarizer (Page-Cited)"]
        Matcher["TF-IDF & Eligibility Matcher (Scikit-learn)"]
    end

    DB[("MongoDB Atlas (14 Collections)")]

    subgraph Backend["FastAPI Backend (/api/v1)"]
        Auth["Argon2 + JWT Auth & RBAC"]
        API["Versioned REST APIs"]
        Logging["Structured Logging & Exception Handlers"]
    end

    subgraph Frontend["React + TypeScript + Vite SaaS UI"]
        Public["Public Marketing & Auth Pages"]
        Customer["Customer Portal (10 Pages)"]
        Admin["Admin Console (9 Pages)"]
    end

    GeM --> Adapters
    CPPP --> Manual
    States --> Manual
    Manual --> Validator
    Adapters --> Scheduler --> Validator
    Validator --> Downloader --> PyMuPDF --> Cleaner
    Cleaner --> Extractor --> Classifier --> Summarizer --> Matcher
    Matcher --> DB
    Validator --> DB
    DB <--> Backend
    Backend <--> Frontend
```

---

## 2. Monorepo Structure

```text
TenderLens/
├── backend/
│   ├── app/
│   │   ├── api/            # Versioned routes & RBAC dependencies
│   │   ├── core/           # Config, security, structured logging, exceptions
│   │   ├── db/             # MongoDB connection, 14 collection schemas & indexes
│   │   ├── modules/        # Independent domain modules (15 planned domains)
│   │   ├── schemas/        # Pydantic request/response contracts
│   │   └── main.py         # FastAPI app factory & Swagger setup
│   └── tests/              # Pytest suite
├── frontend/
│   └── src/
│       ├── components/     # Reusable UI, layout, sidebar, TenderCard
│       ├── context/        # AuthContext, ThemeContext (light/dark)
│       ├── data/           # Clearly labeled DEMO fixtures
│       ├── lib/            # Typed API client & utilities
│       └── pages/          # Public (5), Customer (10), Admin (9)
├── docs/
│   ├── architecture/       # System, DB, API, Data Flow, Security docs
│   └── research/           # Market & Data-Source Feasibility research
├── scripts/                # Operational & DB verification scripts
├── tests/                  # Cross-system / E2E test directory
├── .env.example
└── .gitignore
```

---

## 3. Core Architectural Constraints

- **Zero Paid AI APIs & No Vector DBs**: Extraction and matching use Regex, deterministic rules, and Scikit-learn TF-IDF.
- **Compliance-First Ingestion**: CAPTCHA-gated portals (CPPP, Maharashtra, Gujarat, Karnataka) are supported via manual upload (`Manual import only`), while GeM/transparency feeds use polite, circuit-broken polling.
- **Page-Level Evidence**: Every extracted field references `source_url`, `document_ref`, and `page_number`.
- **Demo vs. Real Separation**: `is_demo` boolean is enforced across database, API, and UI badges.
