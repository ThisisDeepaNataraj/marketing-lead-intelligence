# Marketing Lead Intelligence Platform (LeadGraph IQ)

An end-to-end, multi-tenant, AI-powered marketing lead intelligence platform that ingests unstructured and semi-structured lead files (CSV, XLSX, XLS, PDF, DOCX, TXT, pasted text), extracts structured leads, entities, and relationships, synchronizes a Neo4j knowledge graph, and delivers marketing analytics, validated natural-language search, evidence-backed AI insights, and exportable reports.

## Architecture Highlights

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS (light & dark navy themes), Cytoscape.js (interactive knowledge graph + PNG export), Recharts (database-backed analytics), Axios (JWT refresh interceptor), React Router.
- **Backend**: Python, Django 5, Django REST Framework, SimpleJWT (with refresh rotation & blacklisting), Celery + Redis, drf-spectacular OpenAPI docs.
- **AI / NLP & Parsing**: Hybrid pipeline combining Regular Expressions, Pandas, PyMuPDF (`pymupdf`) + Tesseract OCR fallback, `python-docx`, spaCy NER (with deterministic linguistic fallback when native DLLs are restricted), Pydantic v2 validation, and a provider-independent LLM layer (`heuristic`, `openai`, `anthropic`, `gemini`, `ollama`).
- **Databases**: PostgreSQL (primary multi-tenant source of truth), Neo4j (knowledge graph with idempotent `MERGE` sync and retry tracking), Redis (Celery broker, result backend, caching).

## Quick Start (Docker Compose — Recommended)

```bash
cp .env.example .env
# Edit .env to set strong DJANGO_SECRET_KEY, POSTGRES_PASSWORD, NEO4J_PASSWORD, and optional LLM API key
docker compose up --build -d
```

Services started:
- Frontend UI: `http://localhost`
- Backend API & Swagger Docs: `http://localhost:8000/api/docs/`
- Neo4j Browser: `http://localhost:7474`

## Local Development Setup (Without Docker)

### 1. Prerequisites
- Python 3.12+ (recommended; verified on Windows with Python 3.14.3 in `.venv`)
- Node.js 20+ and npm
- PostgreSQL 16, Neo4j 5.x, Redis 7.x, and Tesseract OCR (`tesseract` on `PATH` or `TESSERACT_CMD`)

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm   # optional if using Linux/standard host

python manage.py migrate
python manage.py runserver
```

Start Celery worker in a second terminal (requires Redis running):
```bash
cd backend
celery -A config worker --loglevel=info
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Running Automated Tests

### Backend (`pytest`)
```bash
cd backend
# Uses isolated SQLite test DB automatically when DJANGO_ENV=test
$env:DJANGO_ENV="test"   # PowerShell (or: export DJANGO_ENV=test)
python -m pytest
```

### Frontend (`jest` + React Testing Library + `tsc`)
```bash
cd frontend
npm run test          # Runs Jest + React Testing Library
npm run test:vitest   # Alternative Vitest runner (Linux/macOS/Docker)
npm run build         # TypeScript check + Vite production bundle
```

## Synthetic Sample Datasets

Run `sample_data/generate_samples.py` to regenerate the synthetic multi-format datasets in `sample_data/`:
- `leads_enterprise_q1.csv`
- `event_attendees_apac.xlsx`
- `partner_brief_chennai.pdf`
- `webinar_notes_crm.docx`

Upload these files in the **Upload Data** page to walk through the complete workflow:
`Upload -> Extract -> Clean -> Review Duplicates -> Store -> Generate Graph -> Analytics -> AI Insights -> Export`.

## Security Notes
- Never commit `.env` files, API keys, JWT secrets, or real customer PII.
- Every tenant-owned database table and Neo4j query is scoped by `organization_id` and verified against `OrganizationMembership`.
- Natural-language search queries are converted into validated Pydantic `SearchIntentSchema` filters and executed strictly via parameterized Django ORM queries — never raw AI-generated SQL or Cypher.
