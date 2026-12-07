# ReguFlow Backend API

AI-powered **Regulatory Compliance, Horizon Scanning & Gap Management SaaS Backend** built with **FastAPI**, **PostgreSQL + pgvector**, **Alembic**, **Sentence-Transformers**, and **Google Gemini**.

ReguFlow automates the end-to-end regulatory change lifecycle—from monitoring supervisory feeds and ingesting legal PDFs to extracting clause-level obligations, mapping internal policies, detecting compliance gaps, simulating business risk, and tracking human-approved remediation tasks.

---

## Key Features

- **Authentication & Multi-Tenant Isolation:** Stateless JWT authentication (`HS256`), `pwdlib` cryptographic password hashing, and strict `organization_id` tenant scoping across all endpoints.
- **Horizon Scanning & Change Detection:** Manage regulators, regulatory sources (URL & RSS feeds via `httpx`, `BeautifulSoup4`, `feedparser`), document versions, SHA-256 content change tracking, and AI-powered diff classification.
- **PDF Ingestion & Hybrid Vector Pipeline:**
  - PDF validation (`application/pdf`, `%PDF-` header check, page count check, size limit).
  - Text extraction via **PyMuPDF (`fitz`)**.
  - Overlapping semantic text chunking (`1,200` chars with `200`-char overlap).
  - **Local vector embeddings** using `sentence-transformers/all-MiniLM-L6-v2` (`384` dimensions) stored in PostgreSQL via **`pgvector`**.
- **AI Compliance Engine (Google Gemini):**
  - **RAG Compliance Copilot** (`/api/v1/ai/ask`): Semantic vector search + citation-backed Q&A grounded strictly in uploaded sources.
  - **Obligation Extraction** (`/api/v1/obligations/extract/{document_id}`): Extracts structured legal duties and exact supporting quotes.
  - **AI Policy Alignment** (`/api/v1/policy-mappings/ai-suggest`): Evaluates whether internal policies cover extracted obligations (`covered`, `partially_covered`, `not_covered`) with human Approve/Reject sign-off.
  - **AI Gap Detection** (`/api/v1/gaps/detect`): Analyzes obligations against operational controls to flag compliance gaps.
- **Governance, Risk & Remediation:** Policies, operational controls, control tests, evidence file vault, business impact scoring, corrective action tasks, approval workflows, dashboard summary, and notifications.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Framework** | FastAPI, Starlette, Uvicorn |
| **Language** | Python 3.12 |
| **Database & Vector Store** | PostgreSQL + `pgvector` (`Vector(384)`) |
| **ORM & Migrations** | SQLAlchemy 2.x, Alembic (22 migrations), `psycopg` v3 |
| **Validation & Config** | Pydantic v2, `pydantic-settings`, `python-dotenv` |
| **Document & Feed Parsing** | PyMuPDF (`fitz`), `pypdf`, BeautifulSoup4, `feedparser`, `httpx` |
| **Local Embeddings** | `sentence-transformers/all-MiniLM-L6-v2` |
| **Generative AI** | Google Gemini (`google-genai`) |
| **Security** | `pwdlib` (password hashing), PyJWT (`HS256`) |

---

## Project Structure

```text
reguFlow-backend/
├── app/
│   ├── api/
│   │   ├── dependencies.py          # Auth & current user dependencies
│   │   └── v1/                      # Modular REST API routers (/api/v1/*)
│   │       ├── auth.py
│   │       ├── organizations.py
│   │       ├── regulatory.py
│   │       ├── regulatory_sources.py
│   │       ├── regulatory_documents.py
│   │       ├── documents.py
│   │       ├── document_chunks.py
│   │       ├── document_versions.py
│   │       ├── embeddings.py
│   │       ├── search.py
│   │       ├── rag.py               # /api/v1/ai/ask
│   │       ├── obligations.py
│   │       ├── obligation_extraction.py
│   │       ├── policies.py
│   │       ├── policy_mappings.py
│   │       ├── controls.py
│   │       ├── control_tests.py
│   │       ├── evidence.py
│   │       ├── gaps.py
│   │       ├── business_impacts.py
│   │       ├── corrective_actions.py
│   │       ├── approvals.py
│   │       ├── change_detection.py
│   │       ├── dashboard.py
│   │       └── notifications.py
│   ├── core/
│   │   ├── config.py                # Environment settings (DB, JWT, Gemini, SMTP, Storage)
│   │   ├── database.py              # SQLAlchemy engine & session factory
│   │   └── security.py              # Password hashing & JWT helpers
│   ├── models/                      # SQLAlchemy ORM models (including pgvector chunks)
│   ├── repositories/                # Data access layer
│   ├── schemas/                     # Pydantic request/response schemas
│   ├── services/                    # Business logic, AI, RAG, chunking & fetchers
│   └── main.py                      # FastAPI app entrypoint & CORS config
├── migrations/
│   ├── env.py
│   └── versions/                    # Alembic database migrations
├── storage/                         # Local PDF & audit evidence vault (gitignored)
├── docs/
├── tests/
├── .env.example
├── alembic.ini
└── requirements.txt
```

---

## Local Setup & Installation

### 1. Prerequisites
- Python **3.11+** (3.12 recommended)
- PostgreSQL with the **`pgvector`** extension enabled
- Google Gemini API Key (for AI extraction, mapping, gap detection, and RAG Copilot)

### 2. Clone & Create Virtual Environment
```bash
git clone <your-repository-url>
cd reguFlow-backend

python -m venv venv
# Windows (PowerShell)
.\venv\Scripts\activate
# Linux / macOS
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```

Example `.env`:
```ini
APP_NAME=reguFlow
APP_ENV=development
DEBUG=True
API_V1_STR=/api/v1

SECRET_KEY=replace-with-a-secure-random-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

HOST=0.0.0.0
PORT=8000

DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/reguflow_db
BACKEND_CORS_ORIGINS=["http://localhost:3000","http://localhost:8000"]

DOCUMENT_STORAGE_PATH=storage/documents
MAX_DOCUMENT_SIZE_MB=10

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.8-flash

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_EMAIL=your_email@gmail.com
SMTP_USE_TLS=True
```

### 5. Create Database & Run Migrations
Create an empty PostgreSQL database (with `pgvector` extension):
```sql
CREATE DATABASE reguflow_db;
\c reguflow_db
CREATE EXTENSION IF NOT EXISTS vector;
```

Run Alembic migrations to create all tables automatically:
```bash
alembic upgrade head
```

### 6. Start the Development Server
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- **API Base URL:** `http://localhost:8000/api/v1`
- **Swagger UI Docs:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/health` and `http://localhost:8000/health/db`

---

## Core API Endpoint Groups

All protected routes require `Authorization: Bearer <access_token>` and `organization_id` scope.

| Module | Base Prefix | Purpose |
|---|---|---|
| **Auth** | `/api/v1/auth` | Registration, login, JWT token & current user |
| **Organizations** | `/api/v1/organizations` | Multi-tenant workspace creation & listing |
| **Documents & Vectors** | `/api/v1/documents` | PDF upload, text extract, chunking & embeddings |
| **Search & AI Copilot** | `/api/v1/search`, `/api/v1/ai` | Semantic vector search & citation-backed RAG Q&A |
| **Regulatory Horizon** | `/api/v1/regulatory*`, `/api/v1/change-detection` | Regulators, RSS/URL sources, updates & version diff AI |
| **Obligations** | `/api/v1/obligations`, `/api/v1/obligation-extraction` | AI clause extraction & obligation catalog |
| **Policies & Mappings** | `/api/v1/policies`, `/api/v1/policy-mappings` | Policy CRUD, AI alignment & human review sign-off |
| **Controls & Evidence** | `/api/v1/controls`, `/api/v1/control-tests`, `/api/v1/evidence` | Control directory, test results & audit proof files |
| **Gaps & Business Impact** | `/api/v1/gaps`, `/api/v1/business-impacts` | AI gap detection & multi-factor risk scoring |
| **Tasks & Approvals** | `/api/v1/corrective-actions`, `/api/v1/approvals` | Remediation tasks & reviewer approval workflows |
| **Dashboard & Alerts** | `/api/v1/dashboard`, `/api/v1/notifications` | Organization KPI summary & notification feed |

---

## Security & AI Guardrails

- **Untrusted Data Isolation:** AI prompts treat ingested document text strictly as untrusted data to prevent prompt injection.
- **Citation-Grounded Outputs:** RAG responses and obligation extractions enforce exact source references and return `null` rather than fabricating legal clauses or deadlines.
- **Human-in-the-Loop:** Policy alignment mappings and remediation closures support explicit reviewer approval states.
- **File Integrity:** Uploaded PDFs are validated for MIME type, `%PDF-` signature, size caps, and tracked via SHA-256 checksums.
