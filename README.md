# TenderLens

AI-powered Indian government tender intelligence platform helping businesses discover, understand, analyze, and shortlist relevant tenders from GeM, CPPP, and state e-procurement portals.

## Architecture & Documentation

- **Architecture Docs (`docs/architecture/`)**: [System Architecture](docs/architecture/system_architecture.md), [Database Design](docs/architecture/database_design.md), [API Design](docs/architecture/api_design.md), [Data Flow](docs/architecture/data_flow.md), [Security Design](docs/architecture/security_design.md)
- **Research Docs (`docs/research/`)**: Competitor analysis, market research, problem statement, product differentiators, and portal data-source feasibility assessments.

## Technology Stack

- **Frontend (`frontend/`)**: React 19, TypeScript, Vite, Tailwind CSS v4, shadcn/ui-style primitives, Lucide React, Recharts, Vitest
- **Backend (`backend/`)**: Python FastAPI, PyMongo (MongoDB Atlas), Argon2 (`argon2-cffi`), JWT (`PyJWT`), Pydantic Settings, Pytest

## Setup & Verification Commands

The [collection API](docs/architecture/api_design.md#administrative-collection) documents manual metadata import and monitoring. The [collection verification report](docs/verification/collection_engine.md) records the real-data sample and source restrictions. Install the dependencies from `backend/requirements.txt` after updating an existing environment.

The [document processing API](docs/architecture/api_design.md#administrative-document-processing) describes discovery, processing, retries and page evidence. The [document verification report](docs/verification/document_processing.md) records extraction rates and scan limitations.

The [tender insights API](docs/architecture/api_design.md#administrative-tender-insights) provides classification and automatically generated summaries. The [real-document evaluation](docs/verification/tender_insights.md) includes measured results and example outputs.

The [customer matching API](docs/architecture/api_design.md#customer-tender-matching) supplies recommendations and tender match explanations. The [matching report](docs/verification/business_matching.md) documents the weighted formula, eligibility assumptions and official-notice verification.

### 1. Backend Setup, DB Verification & Tests

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
# Edit .env with your MONGODB_URI and JWT_SECRET_KEY
.\.venv\Scripts\python.exe -m pytest -v
```

Verify MongoDB connectivity and collection indexes:

```powershell
.\backend\.venv\Scripts\python.exe scripts\verify_db.py
```

Run the API server (Swagger UI at `http://localhost:8000/docs`):

```powershell
cd backend
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup, Tests & Build

```powershell
cd frontend
npm install
copy .env.example .env
npm test
npm run build
npm run dev
```

### 3. Background worker

Run the worker in a separate terminal with the same MongoDB settings as FastAPI. The root `.env.example` lists the scheduling variables for the root `.env` file.

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.modules.automation.worker
# Run one job and write its result to the same execution history
.\.venv\Scripts\python.exe -m app.modules.automation.worker --once reminders
```

The customer dashboard, tender discovery, shortlist, calendar and notification feed use the live API. The admin **Scheduled Jobs** page shows persistent execution history. See the [customer API](docs/architecture/api_design.md#customer-search-and-workspace) and [worker operations guide](docs/architecture/scheduling.md).
