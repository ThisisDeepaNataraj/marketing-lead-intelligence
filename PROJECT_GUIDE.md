# PROJECT GUIDE — Marketing Lead Intelligence Platform (`LeadGraph IQ`)

> A plain-English guide for fresher developers explaining what this project does, how every piece fits together, how to run it, and what is still incomplete.

---

## 1. WHAT IT DOES

**LeadGraph IQ** takes messy marketing lead data (CSV, Excel, PDF, Word files, text files, or pasted notes) and turns it into clean, organized records.
It extracts people, companies, locations, product interests, and marketing sources, checks for duplicates, and saves them per organization so different companies cannot see each other's data.
It connects those people, companies, and products as an interactive **Knowledge Graph** (using Neo4j or a PostgreSQL/SQLite fallback).
It displays live marketing charts and KPIs on dashboards, supports plain-English search and summary insights, and exports filtered reports to CSV, Excel, and PDF.

---

## 2. TECHNOLOGIES USED

### Backend Libraries (`backend/requirements.txt`)

| Technology | What it is | What it is used for in THIS project | Where it is used (file/folder) | Required or optional to run |
| :--- | :--- | :--- | :--- | :--- |
| **Django (`>=5.1,<6.0`)** | Python web framework | Powers models, ORM, migrations, admin panel, and URL routing | `backend/config/`, `backend/apps/*/models.py` | **Required** |
| **djangorestframework (`>=3.15,<4.0`)** | REST API toolkit for Django | Builds all JSON API views, serializers, pagination, and permissions | `backend/apps/*/views.py`, `serializers.py` | **Required** |
| **djangorestframework-simplejwt[crypto]** | JWT auth plugin for DRF | Issues access/refresh JWT tokens and blacklists refresh tokens on logout | `backend/config/settings.py`, `apps/accounts/views.py` | **Required** |
| **django-cors-headers** | CORS middleware for Django | Lets the React frontend (`localhost:5173`) call the Django API (`localhost:8000`) | `backend/config/settings.py` | **Required** |
| **django-filter** | Filtering library for DRF | Registered as DRF's default filter backend in settings (views mostly use custom `apply_lead_filters` and `Q` filters) | `backend/config/settings.py` | **Required** (referenced in `INSTALLED_APPS`) |
| **drf-spectacular** | OpenAPI 3 schema generator | Automatically generates `/api/schema/` and interactive Swagger UI at `/api/docs/` | `backend/config/settings.py`, `backend/config/urls.py` | **Required** (referenced in `INSTALLED_APPS` & `urls.py`) |
| **celery** | Distributed background task queue | Runs document parsing, extraction, and Neo4j sync asynchronously (`process_uploaded_file_task`) | `backend/config/celery.py`, `apps/ingestion/tasks.py` | **Required** (imported at startup; falls back to in-process sync if Redis is offline) |
| **redis** | Python client for Redis | Used by Celery as broker/result backend configuration | `backend/config/settings.py`, `docker-compose.yml` | **Optional** for local `DJANGO_ENV=test` (in-process fallback works without Redis server); **Required** for async Celery workers |
| **psycopg[binary]** | PostgreSQL driver for Python | Connects Django to PostgreSQL in production/Docker | `backend/config/settings.py` | **Optional** on Windows if `DJANGO_ENV=test` (uses SQLite fallback); **Required** for PostgreSQL |
| **neo4j** | Official Neo4j Bolt Python driver | Connects to Neo4j and runs parameterized `MERGE` / `MATCH` Cypher queries | `backend/apps/graph/neo4j_service.py` | **Required** (imported at module level), though a live Neo4j server is **Optional** (falls back to PostgreSQL graph projection) |
| **pydantic (`>=2.9,<3.0`)** | Data validation library | Validates extracted lead JSON (`ExtractedLeadSchema`), NL search intent (`SearchIntentSchema`), and insights (`AIInsightItemSchema`) | `backend/apps/extraction/schemas.py` | **Required** |
| **pandas** | Tabular data analysis library | Reads `.csv`, `.xlsx`, and `.xls` spreadsheets into clean row dictionaries | `backend/apps/ingestion/parsers.py` | **Required** |
| **openpyxl** | Excel `.xlsx` reader/writer | Engine for Pandas reading `.xlsx` and writing `.xlsx` export workbooks | `apps/ingestion/parsers.py`, `apps/reports/views.py` | **Required** |
| **xlrd** | Legacy Excel `.xls` reader | Engine for Pandas reading older `.xls` files | `backend/apps/ingestion/parsers.py` | **Optional** (only needed if `.xls` files are uploaded, though imported via Pandas at runtime) |
| **pymupdf** | Fast PDF library (`fitz`) | Reads text from PDF pages and renders pages as images for OCR; generates sample PDF | `apps/ingestion/parsers.py`, `sample_data/generate_samples.py` | **Required** |
| **python-docx** | Word `.docx` reader/writer | Extracts paragraphs and tables from `.docx` files and builds sample `.docx` | `apps/ingestion/parsers.py`, `sample_data/generate_samples.py` | **Required** |
| **pytesseract** | Python wrapper for Tesseract OCR | Runs OCR on PDF pages that have less than 20 characters of selectable text | `backend/apps/ingestion/parsers.py` | **Optional** at runtime (only triggers if scanned PDFs are uploaded *and* Tesseract system binary is installed) |
| **Pillow** | Python imaging library | Opens rendered PDF page PNG bytes before passing to `pytesseract` | `backend/apps/ingestion/parsers.py` | **Required** (imported at top of `parsers.py`) |
| **spacy** | Industrial NLP library | Lazy-loaded (`en_core_web_sm`) to tag `PERSON`, `ORG`, `GPE`/`LOC` entities in unstructured text | `backend/apps/extraction/hybrid_extractor.py` | **Optional** (imported lazily inside `try/except`; falls back to regex + linguistic rules if missing/blocked) |
| **rapidfuzz** | Fast fuzzy string matching | Computes `token_sort_ratio` similarity between lead names to flag uncertain duplicates | `backend/apps/leads/cleaning.py` | **Required** |
| **phonenumbers** | Google libphonenumber port | Parses and formats phone numbers into international E.164 format (e.g., `+919840012345`) | `backend/apps/leads/cleaning.py` | **Required** |
| **email-validator** | Email syntax validator | Validates and normalizes email addresses without sending test emails | `backend/apps/leads/cleaning.py` | **Required** |
| **reportlab** | PDF generation library | Generates downloadable PDF lead exports and analytics summary reports | `backend/apps/reports/views.py` | **Required** |
| **httpx** | Modern HTTP client | Sends JSON requests to external LLM APIs (OpenAI, Anthropic, Gemini, Ollama) | `backend/apps/extraction/llm_provider.py` | **Required** (imported at top; network calls only happen if external LLM provider is selected) |
| **python-dotenv** | `.env` loader | Loads environment variables from project root `.env` into Django settings | `backend/config/settings.py` | **Required** |
| **gunicorn** | Production WSGI server | Serves the Django app inside the Docker backend container | `docker/backend.Dockerfile`, `docker-compose.yml` | **Optional** locally (`manage.py runserver` is used instead); **Required** in Docker |
| **whitenoise** | Static file middleware | Serves collected static files directly from Django without needing extra setup | `backend/config/settings.py` | **Required** (configured in `MIDDLEWARE`) |
| **pytest / pytest-django / pytest-cov** | Python testing tools | Runs the 12 backend unit and end-to-end API tests | `backend/pytest.ini`, `backend/apps/*/tests/` | **Optional** to run the app; **Required** to run backend tests |

### Frontend Libraries (`frontend/package.json`)

| Technology | What it is | What it is used for in THIS project | Where it is used (file/folder) | Required or optional to run |
| :--- | :--- | :--- | :--- | :--- |
| **react & react-dom (`^18.3.1`)** | UI component library | Renders all pages, forms, state, and context providers | `frontend/src/` | **Required** |
| **react-router-dom (`^6.28.0`)** | Client-side router | Handles `/login`, `/register`, protected routes, and navigation across 10 pages | `frontend/src/App.tsx`, `Layout.tsx`, `ProtectedRoute.tsx` | **Required** |
| **axios (`^1.7.9`)** | HTTP client | Calls `/api/v1/*`, attaches `Bearer` token + `X-Organization-ID` header, and auto-refreshes expired tokens | `frontend/src/api/client.ts`, pages & context | **Required** |
| **cytoscape (`^3.30.4`)** | Graph visualization library | Renders interactive Knowledge Graph nodes/edges, zoom/pan, neighborhood highlight, and PNG export | `frontend/src/pages/KnowledgeGraphPage.tsx` | **Required** |
| **recharts (`^2.15.0`)** | React charting library | Draws bar, pie, line, and funnel charts on Dashboard and Analytics pages | `DashboardPage.tsx`, `AnalyticsPage.tsx` | **Required** |
| **lucide-react (`^0.469.0`)** | SVG icon set | Provides sidebar, button, alert, and KPI card icons | All pages and `Layout.tsx` | **Required** |
| **rollup (`npm:@rollup/wasm-node@4.70.2`)** | WebAssembly Rollup override | Replaces native `rollup.win32-x64-msvc.node` so Vite can bundle even if Windows Application Control blocks native `.node` addons | `frontend/package.json` (`dependencies` & `overrides`) | **Required** for Vite build/dev on restricted Windows |
| **vite & @vitejs/plugin-react** | Frontend dev server & bundler | Runs local dev server (`:5173`) with `/api` proxy and builds production `dist/` | `frontend/vite.config.ts`, `docker/frontend.Dockerfile` | **Required** to develop/build frontend |
| **typescript (`^5.7.2`)** | Typed JavaScript compiler | Enforces static types across components, pages, and API payloads | `frontend/tsconfig.json`, `frontend/src/types/index.ts` | **Required** for build (`tsc -b`) |
| **tailwindcss / postcss / autoprefixer** | Utility-first CSS framework | Styles dark navy sidebar, light/dark themes, responsive cards, and forms | `frontend/tailwind.config.js`, `postcss.config.js`, `index.css` | **Required** |
| **jest / ts-jest / jest-environment-jsdom / @types/jest / identity-obj-proxy** | Pure-JS test runner & TS transform | Runs React Testing Library unit tests (`npm test`) cleanly on Windows | `frontend/jest.config.cjs`, `frontend/src/tests/App.test.tsx` | **Optional** to run app; **Required** for `npm test` |
| **vitest / jsdom** | Vite-native test runner | Alternative test runner (`npm run test:vitest`) configured for Linux/Docker | `frontend/vite.config.ts`, `frontend/package.json` | **Optional** |
| **@testing-library/react / jest-dom / user-event** | UI testing helpers | Simulates user typing/clicks and asserts DOM output in `App.test.tsx` | `frontend/src/tests/App.test.tsx`, `setup.ts` | **Optional** to run app; **Required** for frontend tests |

### Databases, Containers & System Tools (`docker-compose.yml` & `docker/`)

| Technology | What it is | What it is used for in THIS project | Where it is used (file/folder) | Required or optional to run |
| :--- | :--- | :--- | :--- | :--- |
| **PostgreSQL (`postgres:16-alpine`)** | Relational SQL database | Primary source of truth for users, organizations, uploads, leads, companies, entities, jobs, and audit logs | `docker-compose.yml`, `backend/config/settings.py` | **Optional** locally when `DJANGO_ENV=test` (SQLite fallback); **Required** in production/Docker |
| **Neo4j (`neo4j:5.24-community`)** | Graph database | Stores nodes (`Person`, `Company`, `Location`, etc.) and relationships for graph queries | `docker-compose.yml`, `apps/graph/neo4j_service.py` | **Optional** (falls back to PostgreSQL/SQLite relationship projection when offline) |
| **Redis (`redis:7-alpine`)** | In-memory key-value store | Message broker and result backend for Celery background tasks | `docker-compose.yml`, `backend/config/settings.py` | **Optional** locally (sync fallback runs in-process); **Required** for background Celery worker |
| **Nginx (`nginx:1.27-alpine`)** | Web server & reverse proxy | Serves built React `dist/` files on port 80 and proxies `/api/` to `backend:8000` | `docker/frontend.Dockerfile`, `docker/nginx.conf` | **Optional** locally (`vite` proxies `/api`); **Required** in Docker |
| **Tesseract OCR (`tesseract-ocr`)** | Open-source OCR engine | Reads text out of scanned/image-only PDF pages | `docker/backend.Dockerfile`, `apps/ingestion/parsers.py` | **Optional** (only needed for scanned PDFs without selectable text) |
| **spaCy `en_core_web_sm`** | Pretrained English NLP model | Recognizes person, org, and place names in prose | `docker/backend.Dockerfile`, `apps/extraction/hybrid_extractor.py` | **Optional** (falls back to regex/linguistic rules if missing) |
| **Docker & Docker Compose** | Container platform | Spins up Postgres, Neo4j, Redis, Django, Celery, and Nginx together | `docker-compose.yml`, `docker/*.Dockerfile` | **Optional** (recommended for full stack, not needed for local SQLite dev run) |

**Why each major choice makes sense (1-line reasons):**
- **Django + DRF**: Gives batteries-included auth, ORM migrations, admin UI, and clean REST serialization with strong security defaults.
- **PostgreSQL + Neo4j dual store**: Keeps strict transactional records and tenant filtering in SQL while letting graph traversals live in a native graph database.
- **Celery + Redis**: Prevents large PDF/Excel parsing from timing out web requests.
- **Pydantic + Hybrid Extraction**: Ensures regex/Pandas handle exact fields reliably while any AI output is strictly schema-checked before hitting the database.
- **React + TypeScript + Tailwind + Cytoscape.js + Recharts**: Combines strong type safety, rapid SaaS UI styling, native graph canvas controls, and standard React charts.

---

## 3. FOLDER STRUCTURE

```text
marketing-lead-intelligence/
├── .env.example                 # Template of all environment variables (safe to commit)
├── .gitignore                   # Ignores .env, .venv, node_modules, db.sqlite3, media/
├── README.md                    # Quick-start and testing instructions
├── docker-compose.yml           # Multi-container orchestration (postgres, neo4j, redis, backend, celery_worker, frontend)
├── docker/
│   ├── backend.Dockerfile       # Python 3.12 image + Tesseract + spaCy model + Gunicorn
│   ├── frontend.Dockerfile      # Node 22 build stage + Nginx static serving stage
│   └── nginx.conf               # Proxies /api/ to backend:8000 and serves React SPA routes
├── docs/
│   ├── ARCHITECTURE.md          # Short data-flow and component overview
│   ├── API_SPEC.md              # Endpoint reference summary
│   └── DEPLOYMENT.md            # Production Docker checklist
├── sample_data/
│   ├── generate_samples.py      # Script that builds synthetic CSV, XLSX, PDF, and DOCX test files
│   ├── leads_enterprise_q1.csv  # Sample CSV with duplicates, missing email, and conversion stages
│   ├── event_attendees_apac.xlsx# Sample Excel with overlapping entities and name-only collision
│   ├── partner_brief_chennai.pdf# Sample PDF with unstructured marketing paragraphs
│   └── webinar_notes_crm.docx   # Sample Word doc with prose + embedded table
├── backend/
│   ├── manage.py                # Django CLI entrypoint
│   ├── pytest.ini               # Configures pytest to use config.settings
│   ├── requirements.txt         # All Python dependencies
│   ├── config/
│   │   ├── settings.py          # DB switching (Postgres vs SQLite), JWT, CORS, Celery, Neo4j, LLM config
│   │   ├── celery.py            # Celery app initialization and task auto-discovery
│   │   ├── urls.py              # Root URL router (/api/v1/*, /api/docs/, /admin/)
│   │   ├── wsgi.py / asgi.py    # Web server entrypoints
│   └── apps/
│       ├── accounts/            # User, Organization, OrganizationMembership, AuditLog, JWT auth, RBAC permissions
│       ├── ingestion/           # File validation, CSV/XLSX/XLS/PDF/DOCX/TXT/OCR parsers, ProcessingJob, Celery task
│       ├── extraction/          # Pydantic schemas, LLM adapters, hybrid extractor, entity/relation builder, pipeline runner
│       ├── leads/               # Lead, Company, Campaign, MarketingSource, LeadInterest, DuplicateCandidate, cleaning
│       ├── graph/               # Neo4j driver service (with PG fallback) + graph explore/expand/search/explain APIs
│       ├── analytics/           # KPIs, distributions, monthly trends, and gated conversion funnel endpoints
│       ├── intelligence/        # Validated natural-language search + evidence-based AI insights APIs
│       └── reports/             # CSV, XLSX, and ReportLab PDF export views
└── frontend/
    ├── index.html               # App shell with dark/light FOUC-prevention script
    ├── package.json             # Frontend packages, scripts, and Rollup WASM override
    ├── vite.config.ts           # Vite dev proxy (/api -> 127.0.0.1:8000) and Vitest config
    ├── jest.config.cjs          # Jest + ts-jest test config for Windows compatibility
    ├── tailwind.config.js       # Custom dark navy palette (`navy-700` to `navy-950`) and `darkMode: 'class'`
    └── src/
        ├── App.tsx              # Router setup for public and protected pages
        ├── api/client.ts        # Axios instance adding Bearer token, X-Organization-ID, and 401 token refresh
        ├── context/             # AuthContext (user, tokens, org switcher) & ThemeContext (system/light/dark)
        ├── components/          # Layout (sidebar/nav), ProtectedRoute, StatusBadge, EmptyState
        ├── pages/               # Login, Register + 10 main application pages
        ├── types/index.ts       # TypeScript interfaces matching backend JSON payloads
        └── tests/               # Jest + React Testing Library tests (App.test.tsx)
```

---

## 4. DATA FLOW

Here is the exact code path from uploading a file to seeing charts on the Dashboard:

1. **Upload File (`UploadDataPage.tsx` -> `UploadListCreateView.post`)**
   - Frontend `UploadDataPage.tsx` (`handleUploadSubmit`) sends `multipart/form-data` (`files` and/or `pasted_text`, `auto_process=true`) to `POST /api/v1/uploads/`.
   - `backend/apps/ingestion/views.py` -> `UploadListCreateView.post` calls `validate_uploaded_file` (`backend/apps/ingestion/validators.py`) to check extension, size (<= 25 MB), magic-byte headers (blocks `.exe`/`ELF`/shebangs, verifies `%PDF`, `PK`, OLE2), and SHA-256 hash.
   - Saves the file to `MEDIA_ROOT/uploads/<org_id>/<uuid><ext>`, extracts a quick preview via `parse_document`, and creates an `UploadedFile` record and `AuditLog` entry.

2. **Create & Dispatch Processing Job (`UploadListCreateView.post` -> `dispatch_processing_job`)**
   - When `auto_process` is true, `UploadListCreateView.post` creates a `ProcessingJob` (`status="QUEUED"`) and calls `dispatch_processing_job(job)` in `backend/apps/ingestion/tasks.py`.
   - `dispatch_processing_job` tries `process_uploaded_file_task.delay(str(job.id))` via Celery + Redis. If `CELERY_TASK_ALWAYS_EAGER=True` or Redis is unreachable, it logs a `WARNING` and runs `process_uploaded_file_task.apply(...)` synchronously in the same process.
   - `process_uploaded_file_task` sets job status to `RUNNING` and calls `run_full_extraction_pipeline(job)` in `backend/apps/extraction/pipeline.py`.

3. **Parsing & Hybrid Extraction (`run_full_extraction_pipeline`)**
   - `parse_document` (`backend/apps/ingestion/parsers.py`) reads rows via Pandas (`CSV`/`XLSX`/`XLS`) or text blocks via `pymupdf` (with `pytesseract` OCR fallback), `python-docx`, or UTF-8 decoding.
   - `extract_leads_hybrid(parsed)` (`backend/apps/extraction/hybrid_extractor.py`) maps tabular columns via `_map_tabular_record` or parses prose via `_extract_from_prose_block` (Regex + optional spaCy + linguistic patterns, and optional `get_llm_provider().extract_leads_from_text`), returning validated `ExtractedLeadSchema` objects (`backend/apps/extraction/schemas.py`).

4. **Cleaning & Normalization (`run_full_extraction_pipeline` -> `apps/leads/cleaning.py`)**
   - Inside `transaction.atomic()`, `run_full_extraction_pipeline` calls:
     - `normalize_email_address` (lowercases + validates syntax via `email_validator`)
     - `normalize_phone_number` (formats to E.164 via `phonenumbers`)
     - `standardize_location` (maps aliases like `bangalore -> Bengaluru`, `madras -> Chennai`)
     - `normalize_company_name` (strips legal suffixes like `Pvt. Ltd.`, `Inc.`, `LLC`)
     - `normalize_person_name` (lowercases and collapses whitespace)

5. **Saving Companies, Sources, Campaigns, Leads & Duplicate Detection**
   - `run_full_extraction_pipeline` runs `get_or_create` on `Company`, `MarketingSource`, and `Campaign` (all scoped by `organization`).
   - Creates the `Lead` row and `LeadInterest` rows, flagging `needs_review=True` if average confidence `< 0.70`, email/phone failed validation, or name is `"Unknown Contact"`.
   - Calls `evaluate_and_record_duplicates(org, lead)` (`backend/apps/leads/cleaning.py`):
     - Exact email or normalized phone match: marks the new `Lead` as `is_duplicate=True`, `lead_status="DUPLICATE"`, links `canonical_lead`, and creates a `DuplicateCandidate` (`status="MERGED"`).
     - Name similarity >= `0.88` (via `rapidfuzz.fuzz.token_sort_ratio`) *without* email/phone match: **does not merge**; marks `needs_review=True` and creates a `DuplicateCandidate` (`status="PENDING"`).
   - Calls `persist_entities_and_relationships` (`backend/apps/extraction/entity_relations.py`) to save `ExtractedEntity` and `ExtractedRelationship` rows, then calls `Neo4jGraphService().sync_organization_records(...)` (`backend/apps/graph/neo4j_service.py`).
   - Finally, `process_uploaded_file_task` marks the job `COMPLETED` (or `PARTIAL` if any `warnings` exist).

6. **Analytics API & Dashboard Charts**
   - `DashboardPage.tsx` (`useEffect`) sends 3 parallel requests using `apiClient`:
     - `GET /api/v1/analytics/kpis/` -> `AnalyticsKPIView.get` (`backend/apps/analytics/views.py`) queries `Lead`, `Company`, `Campaign`, and `MarketingSource` counts (excluding `is_duplicate=True` from active lead counts).
     - `GET /api/v1/analytics/distributions/` -> `AnalyticsDistributionsView.get` aggregates `by_location`, `by_industry`, `by_company`, `by_source`, `by_status`, `by_campaign`, and `top_products` using Django `.values(...).annotate(count=Count("id"))`.
     - `GET /api/v1/processing/jobs/` -> `ProcessingJobListView.get` returns the 5 most recent jobs.
   - `DashboardPage.tsx` renders the 6 KPI cards, a Recharts `<BarChart>` for `by_source`, and the recent processing jobs list.

---

## 5. PAGES

| Page & Route | What it shows | API endpoint(s) it calls |
| :--- | :--- | :--- |
| **Login** (`/login`) | Email & password sign-in form with show-password toggle | `POST /api/v1/auth/login/` (and `GET /api/v1/auth/profile/` via `AuthContext` on reload) |
| **Register** (`/register`) | Full name, organization name, job title, email, password registration form | `POST /api/v1/auth/register/` |
| **Dashboard** (`/`) | Natural-language search bar, 6 KPI cards, `Leads by Marketing Source` bar chart, recent 5 processing jobs | `GET /api/v1/analytics/kpis/`, `GET /api/v1/analytics/distributions/`, `GET /api/v1/processing/jobs/`, `POST /api/v1/search/nl/` |
| **Upload Data** (`/upload`) | Multi-file drag-and-drop uploader, pasted text form, upload history table, delete button, text preview pane | `GET /api/v1/uploads/`, `POST /api/v1/uploads/`, `DELETE /api/v1/uploads/{id}/` |
| **Data Processing** (`/processing`) | Pending duplicate review queue (`Confirm Duplicate` / `Keep Separate`), jobs table, `Retry` button, execution logs panel | `GET /api/v1/processing/jobs/`, `GET /api/v1/duplicates/?status=PENDING`, `GET /api/v1/processing/jobs/{id}/logs/`, `POST /api/v1/processing/jobs/{id}/retry/`, `POST /api/v1/duplicates/{id}/resolve/` |
| **Leads** (`/leads`) | Search bar, location filter, status filter, leads table with review warning icon, side panel with evidence snippet & Qualify/Unqualify buttons | `GET /api/v1/leads/`, `PATCH /api/v1/leads/{id}/` |
| **Companies** (`/companies`) | Searchable grid of normalized company cards with graph sync status, side panel listing linked leads | `GET /api/v1/companies/`, `GET /api/v1/companies/{id}/` |
| **Knowledge Graph** (`/graph`) | Interactive Cytoscape.js graph canvas, entity-type filter chips, search, zoom/fit controls, PNG download, inspector panel with `Expand Connected Nodes` | `GET /api/v1/graph/`, `GET /api/v1/graph/nodes/{id}/expand/`, `POST /api/v1/graph/explain/` |
| **Analytics** (`/analytics`) | Date-range picker (`From`/`To`), 7 KPI cards, 7 Recharts charts (location, industry, source, status pie, monthly line, top companies, campaign performance) + conditional conversion funnel | `GET /api/v1/analytics/kpis/`, `GET /api/v1/analytics/distributions/`, `GET /api/v1/analytics/trends/`, `GET /api/v1/analytics/funnel/` |
| **AI Insights** (`/insights`) | `Regenerate Insights` button and cards separating `Observed Database Evidence`, `AI Interpretation`, and `Recommended Action` | `POST /api/v1/insights/generate/` |
| **Reports** (`/reports`) | Location/source/status filter inputs and download buttons for Filtered Leads (`CSV`, `XLSX`, `PDF`) and Analytics Summary (`PDF`, `XLSX`) | `GET /api/v1/reports/leads/export/`, `GET /api/v1/reports/analytics/export/` |
| **Settings** (`/settings`) | 3-state appearance toggle (`system`/`light`/`dark`), user profile form, create organization form, team members list + `ADMIN` add/update role form | `GET /api/v1/orgs/members/`, `PATCH /api/v1/auth/profile/`, `POST /api/v1/orgs/`, `POST /api/v1/orgs/members/` |

*(Note: `Layout.tsx` also calls `POST /api/v1/auth/logout/` on Sign Out, and `api/client.ts` calls `POST /api/v1/auth/token/refresh/` on 401 responses.)*

---

## 6. API ENDPOINTS

All `/api/v1/` endpoints (except health, register, login, and token refresh) require `Authorization: Bearer <access>` and resolve the tenant via `X-Organization-ID` header (or `org_id` query param, falling back to default org).

### System & Docs
| Method | URL | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health/` | Runs `SELECT 1` and returns database health (`ok` or `degraded`) |
| `GET` | `/api/schema/` | Returns OpenAPI 3 JSON schema (`drf-spectacular`) |
| `GET` | `/api/docs/` | Serves interactive Swagger UI |
| `GET` | `/admin/` | Django built-in Admin site |

### Authentication & Organizations (`apps/accounts`)
| Method | URL | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register/` | Creates `User`, initial `Organization`, and `ADMIN` membership; returns JWT pair |
| `POST` | `/api/v1/auth/login/` | Authenticates email/password; returns JWT pair, user profile, and active org ID |
| `POST` | `/api/v1/auth/logout/` | Blacklists submitted refresh token and writes `AuditLog` |
| `POST` | `/api/v1/auth/token/refresh/` | Rotates refresh token and returns new access token |
| `GET`, `PATCH` | `/api/v1/auth/profile/` | Reads or updates `full_name` and `job_title` |
| `POST` | `/api/v1/auth/password/change/` | Verifies current password and sets new password *(backend only — no UI form yet)* |
| `GET`, `POST` | `/api/v1/orgs/` | Lists user's organizations or creates a new organization as `ADMIN` |
| `GET`, `POST` | `/api/v1/orgs/members/` | Lists org members or adds/updates a registered user's role (`ADMIN` only for `POST`) |
| `PATCH`, `DELETE` | `/api/v1/orgs/members/<uuid:member_id>/` | Changes member role or removes member (`ADMIN` only; blocks removing last admin; *no UI buttons yet*) |
| `GET` | `/api/v1/orgs/audit-logs/` | Paginated `AuditLog` list (`ADMIN` only; *no UI viewer yet*) |

### Uploads & Processing (`apps/ingestion`)
| Method | URL | Purpose |
| :--- | :--- | :--- |
| `GET`, `POST` | `/api/v1/uploads/` | Lists org uploads (paginated) or ingests multipart `files` / `pasted_text` |
| `GET`, `DELETE` | `/api/v1/uploads/<uuid:upload_id>/` | Returns upload details/preview or deletes file from disk and DB |
| `POST` | `/api/v1/processing/start/` | Queues `ProcessingJob`s for a list of `upload_ids` *(no UI trigger for manual batch start yet)* |
| `GET` | `/api/v1/processing/jobs/` | Lists processing jobs for the active organization |
| `GET` | `/api/v1/processing/jobs/<uuid:job_id>/` | Returns single job details and extracted counts |
| `GET` | `/api/v1/processing/jobs/<uuid:job_id>/logs/` | Returns ordered stage-by-stage `ProcessingLog` entries for a job |
| `POST` | `/api/v1/processing/jobs/<uuid:job_id>/retry/` | Increments `retry_count` and re-runs the extraction pipeline |

### Leads, Companies, Duplicates & Reference (`apps/leads`)
| Method | URL | Purpose |
| :--- | :--- | :--- |
| `GET`, `POST` | `/api/v1/leads/` | Filters/lists leads (`search`, `name`, `company`, `location`, `industry`, `product`, `source`, `campaign`, `status`, `needs_review`) or manually creates a lead *(no manual create modal in UI yet)* |
| `GET`, `PATCH`, `DELETE` | `/api/v1/leads/<uuid:lead_id>/` | Fetches single lead, updates fields/verification, or deletes lead *(no delete button in UI yet)* |
| `GET` | `/api/v1/companies/` | Lists normalized companies with annotated `lead_count` |
| `GET` | `/api/v1/companies/<uuid:company_id>/` | Returns company details and its linked leads |
| `GET`, `POST` *(POST: `resolve`)* | `/api/v1/duplicates/` and `/api/v1/duplicates/<uuid:duplicate_id>/resolve/` | Lists duplicate candidates (`?status=PENDING`) and resolves via `MERGE` or `DISMISS` |
| `GET` | `/api/v1/campaigns/` | Lists campaigns with `lead_count` *(no dedicated UI page yet)* |
| `GET` | `/api/v1/sources/` | Lists marketing sources with `lead_count` *(no dedicated UI page yet)* |

### Knowledge Graph (`apps/graph`)
| Method | URL | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/graph/` | Returns graph `nodes`, `edges`, and `stats` (`entity_types`, `search`, `limit`) |
| `GET` | `/api/v1/graph/nodes/<str:node_id>/expand/` | Expands 1-hop neighbors for `node_id` from PostgreSQL |
| `GET` | `/api/v1/graph/search/` | Searches `ExtractedEntity` records by `q` *(no separate UI call)* |
| `GET` | `/api/v1/graph/stats/` | Returns node/edge counts and PG-to-Neo4j sync health *(no separate UI call)* |
| `POST` | `/api/v1/graph/sync/` | Retries syncing pending/failed PG records to Neo4j *(no UI button yet)* |
| `POST` | `/api/v1/graph/explain/` | Returns stored relationship statements and source snippets for `node_id` |

### Analytics, Intelligence & Reports (`apps/analytics`, `apps/intelligence`, `apps/reports`)
| Method | URL | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/analytics/kpis/` | Returns 7 KPI totals + `needs_review_count` (optional `date_from`/`date_to`) |
| `GET` | `/api/v1/analytics/distributions/` | Returns top locations, industries, companies, sources, statuses, campaigns, products |
| `GET` | `/api/v1/analytics/trends/` | Returns monthly `leads` and `qualified` counts |
| `GET` | `/api/v1/analytics/funnel/` | Returns conversion-stage counts, or `available: false` if `conversion_stage` is empty |
| `POST` | `/api/v1/search/nl/` | Parses natural-language `query` into `SearchIntentSchema` and returns matching leads or companies |
| `GET`, `POST` | `/api/v1/insights/generate/` | Computes DB stats and returns evidence-backed marketing insights |
| `GET` | `/api/v1/reports/leads/export/` | Downloads filtered leads as `csv`, `xlsx`, or `pdf` (`export_format` or `format` query param) |
| `GET` | `/api/v1/reports/analytics/export/` | Downloads KPI + source + processing job summary as `pdf` or `xlsx` |

---

## 7. DATABASE

### Relational Models (`PostgreSQL` in production/Docker; `SQLite` fallback when `DJANGO_ENV=test` or `DATABASE_URL` is empty)

1. **Accounts (`apps/accounts/models.py`)**
   - `User` (`users`): UUID primary key, unique `email` (`USERNAME_FIELD`), `full_name`, `job_title`.
   - `Organization` (`organizations`): UUID PK, `name`, unique auto-generated `slug`, `settings_json`.
   - `OrganizationMembership` (`organization_memberships`): links `User` <-> `Organization` (unique pair) with `role` (`ADMIN`, `ANALYST`, `REVIEWER`, `VIEWER`) and `is_default`.
   - `AuditLog` (`audit_logs`): optional FK to `Organization` and `User`, stores `action`, `resource_type`, `resource_id`, `ip_address`, `metadata_json`.

2. **Ingestion (`apps/ingestion/models.py`)**
   - `UploadedFile` (`uploaded_files`): FK to `Organization` and `User` (`uploaded_by`), stores `original_filename`, `storage_path`, `file_type`, `file_size_bytes`, `sha256_hash`, `raw_text_preview`, `status`.
   - `ProcessingJob` (`processing_jobs`): FK to `Organization` and `UploadedFile`, tracks `celery_task_id`, `status`, `progress_pct`, counts (`records_extracted`, `entities_created`, `relationships_created`, `duplicates_found`), `retry_count`, `error_summary`.
   - `ProcessingLog` (`processing_logs`): FK to `Organization` and `ProcessingJob`, logs `level`, `stage`, `message`, `details_json`.

3. **Leads & Entities (`apps/leads/models.py` & `apps/extraction/models.py`)**
   - `Company` (`companies`): FK to `Organization`, unique `(organization, normalized_name)`, `industry`, `location`, `graph_sync_status`.
   - `Campaign` (`campaigns`): FK to `Organization`, unique `(organization, normalized_name)`, `channel`, `status`.
   - `MarketingSource` (`marketing_sources`): FK to `Organization`, unique `(organization, normalized_name)`, `category`.
   - `Lead` (`leads`): FK to `Organization`, optional FKs to `Company`, `MarketingSource`, `Campaign`, `UploadedFile` (`source_file`), and self-FK `canonical_lead` (for duplicates). Stores contact info, `lead_status`, `conversion_stage`, `interaction_date`, `confidence_score`, `needs_review`, `is_duplicate`, `source_snippet`, `graph_sync_status`.
   - `LeadInterest` (`lead_interests`): FK to `Organization` and `Lead`, unique `(organization, lead, normalized_product)`, stores `product_or_service`.
   - `DuplicateCandidate` (`duplicate_candidates`): FK to `Organization`, `lead_a`, `lead_b`, `reviewed_by` (`User`), tracks `match_reason`, `similarity_score`, `status` (`PENDING`, `MERGED`, `DISMISSED`).
   - `ExtractedEntity` (`extracted_entities`): FK to `Organization`, `UploadedFile`, `verified_by`; stores `entity_type` (8 choices), `raw_value`, `normalized_value`, `source_snippet`, `confidence_score`, `extraction_method`, `linked_record_id`.
   - `ExtractedRelationship` (`extracted_relationships`): FK to `Organization`, `UploadedFile`, `source_entity` -> `target_entity` (`ExtractedEntity`), `relationship_type` (8 choices), `source_snippet`, `graph_sync_status`.

### Graph Model (`Neo4j` in `apps/graph/neo4j_service.py`)
- **Node Labels**: `Person`, `Company`, `Location`, `Product`, `Industry`, `Campaign`, `MarketingSource` (note: `JOB_TITLE` is stored in PostgreSQL `ExtractedEntity`, not mapped in `ENTITY_TO_NODE_LABEL`, so it is skipped during Neo4j sync and fallback projection).
- **Relationship Types**: `WORKS_AT`, `LOCATED_IN`, `INTERESTED_IN`, `ACQUIRED_THROUGH`, `BELONGS_TO`, `GENERATED_BY`, `RESPONDED_TO`, `ASSOCIATED_WITH`.
- **Isolation & Link to SQL**: Every Neo4j node and relationship carries `organization_id`, `canonical_key` (`<ENTITY_TYPE>:<normalized_value>`), and `pg_id` / `pg_relationship_id`.

---

## 8. UNSTRUCTURED DATA AND AI

Here is the honest breakdown of what is **real** vs **rule-based fallback / placeholder** in the actual codebase:

### What is Real
- **File Parsing (`backend/apps/ingestion/parsers.py`)**: Real parsing via `pandas` (CSV/XLS/XLSX), `pymupdf` (PDF text extraction + rendering pages to PNG), `pytesseract` (real OCR if Tesseract system binary is installed), and `python-docx` (Word paragraphs and tables).
- **Pydantic Validation (`backend/apps/extraction/schemas.py`)**: All extracted leads, entities, relationships, NL search intents, and insights are strictly validated with Pydantic v2 models.
- **External LLM Adapter (`backend/apps/extraction/llm_provider.py` -> `HttpJSONLLMProvider`)**: Real `httpx.post` calls to OpenAI (`gpt-4o-mini`), Anthropic (`claude-3-5-sonnet-latest`), Gemini (`gemini-2.0-flash`), or local Ollama (`llama3.1`) when `LLM_PROVIDER` and the matching API key are set in `.env`. Untrusted document text is wrapped in `<untrusted_source_text>...</untrusted_source_text>` tags.
- **spaCy NER (`backend/apps/extraction/hybrid_extractor.py` -> `get_spacy_nlp`)**: Real `spacy.load("en_core_web_sm")` call to extract `PERSON`, `ORG`, and `GPE`/`LOC` entities when `spacy` and its English model can load in the host Python environment.

### What is Rule-Based / Heuristic Fallback (and Limitations)
- **Default AI Mode (`LLM_PROVIDER=heuristic` in `.env.example` and `settings.py`)**: By default, **no external LLM API is called**. `HeuristicLLMProvider` runs 100% locally without AI models:
  - **Unstructured Text Extraction (`_extract_from_prose_block`)**: Uses Python regexes for emails, phones, dates, and English phrasing patterns (`"works at ..."`, `"in <City>"`, `"interested in ..."`, `"campaign: ..."`) plus hardcoded lists of 13 `KNOWN_SOURCES` (like LinkedIn, Google Ads, Webinar) and 12 `KNOWN_INDUSTRIES` (like FinTech, SaaS, Healthcare). If spaCy fails to load (for example on Windows hosts where Application Control blocks `spacy`/`cymem` DLLs), it relies purely on these regexes.
  - **LLM Extraction Usage**: Even when a real LLM provider *is* configured, `extract_leads_hybrid` (`hybrid_extractor.py` lines 300–304) only calls `provider.extract_leads_from_text(block)` if `_extract_from_prose_block` returned **zero** leads (`if llm_leads and not block_leads:`). It does not enrich partial regex matches with the LLM.
  - **Natural-Language Search (`NaturalLanguageSearchView` + `HeuristicLLMProvider.parse_search_intent`)**: In default `heuristic` mode, it parses questions with regex patterns (`from/in <Location>`, `working at <Company>`, `interested in <Product>`) and keyword matching. Importantly, **it never executes AI-generated SQL or Cypher** — it maps `SearchIntentSchema` strictly to safe Django ORM `.filter(...)` calls.
  - **AI Insights (`AIInsightsView` + `HeuristicLLMProvider.generate_insights`)**: In default `heuristic` mode, `generate_insights` formats SQL `Count` aggregates into fixed Python f-string templates (top source, top location, top industry, low-qualification campaign, top product).
  - **Not implemented**: Semantic embeddings, vector search, custom-trained ML classifiers, and executing graph-specific Cypher queries from NL search (`target == "graph"` in `SearchIntentSchema` falls through to the `leads` query).

---

## 9. HOW TO RUN

### Option A: Full Stack with Docker Compose (Recommended)
Runs PostgreSQL 16, Neo4j 5.24, Redis 7, Django (`gunicorn`), Celery worker, spaCy, Tesseract OCR, and React + Nginx.

```powershell
cd D:\Development\marketing-lead-intelligence
Copy-Item .env.example .env
# Optional: edit .env to change passwords or set LLM_PROVIDER + API key
docker compose up --build -d
```
- **Frontend UI**: `http://localhost`
- **Backend Swagger Docs**: `http://localhost:8000/api/docs/`
- **Neo4j Browser**: `http://localhost:7474`

### Option B: Local Development Without Docker (Windows PowerShell)

#### 1. Backend & Database
If you want PostgreSQL/Neo4j/Redis locally, install them and configure `.env`. To run immediately with **SQLite** and **in-process synchronous extraction** (zero external DBs required):

```powershell
cd D:\Development\marketing-lead-intelligence\backend

# Create a fresh venv if moved from another drive:
# & "C:\Users\ELCOT\AppData\Local\Python\bin\python.exe" -m venv .venv
# .\.venv\Scripts\python.exe -m pip install -r requirements.txt

$env:DJANGO_ENV = "test"
$env:CELERY_TASK_ALWAYS_EAGER = "True"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```
Backend runs at `http://127.0.0.1:8000` (Swagger docs at `http://127.0.0.1:8000/api/docs/`).

*(Optional, if Redis is running locally: start Celery in a second terminal with `.\.venv\Scripts\python.exe -m celery -A config worker --loglevel=info`.)*

#### 2. Frontend
```powershell
cd D:\Development\marketing-lead-intelligence\frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173` and `vite.config.ts` automatically proxies `/api` requests to `http://127.0.0.1:8000`.

#### 3. Running Automated Tests
```powershell
# Backend tests (12 tests)
cd D:\Development\marketing-lead-intelligence\backend
$env:DJANGO_ENV = "test"
.\.venv\Scripts\python.exe -m pytest

# Frontend tests (3 tests) + TypeScript check
cd D:\Development\marketing-lead-intelligence\frontend
npm test
.\node_modules\.bin\tsc.cmd --noEmit
```

### Environment Variables (`.env.example` & `backend/config/settings.py`)
- **Django**: `DJANGO_ENV` (`development` / `production` / `test`), `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`
- **PostgreSQL**: `DATABASE_URL`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`
- **Neo4j**: `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`
- **Redis & Celery**: `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `CELERY_TASK_ALWAYS_EAGER`
- **Uploads & OCR**: `MEDIA_ROOT`, `MAX_UPLOAD_SIZE_MB`, `TESSERACT_CMD`
- **AI / LLM**: `LLM_PROVIDER` (`heuristic`, `openai`, `anthropic`, `gemini`, `ollama`), `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OLLAMA_BASE_URL`
- **Security & Frontend**: `JWT_ACCESS_TOKEN_MINUTES`, `JWT_REFRESH_TOKEN_DAYS`, `RATE_LIMIT_PER_MINUTE`, `VITE_API_BASE_URL`

---

## 10. LIMITATIONS

1. **Neo4j not configured or offline by default**: `settings.py` defaults `NEO4J_PASSWORD` to `""`. When Neo4j is not running or has no password, `Neo4jGraphService.sync_organization_records` marks `graph_sync_status="FAILED"` on leads/companies/relationships and appends a warning. Graph viewing still works because `query_graph` falls back to PostgreSQL/SQLite (`backend: "postgres_fallback"`).
2. **Processing jobs end as `PARTIAL`**: In `backend/apps/ingestion/tasks.py`, any non-empty `warnings` list marks the `ProcessingJob` as `PARTIAL` and `UploadedFile` as `PARTIAL`. Whenever Neo4j is unreachable or a scanned PDF lacks Tesseract OCR, jobs finish as `PARTIAL` even though PostgreSQL records succeeded.
3. **Campaigns showing `0`**: `_map_tabular_record` only creates a `Campaign` if a CSV/XLSX column matches `campaign` / `campaign_name`, and `_extract_from_prose_block` only matches `"campaign: ..."`, `"webinar: ..."`, or `"event: ..."`. Text like `"discovered our company through LinkedIn"` extracts a `MarketingSource` (`LinkedIn`) but leaves `Campaign` empty (`0`).
4. **Windows Application Control restrictions**: On locked-down Windows hosts, native `.pyd` extensions for `spacy` (`cymem`/`maps`) and `psycopg_binary` (`pq`) can be blocked by Windows policy. `spacy` gracefully falls back to regex/linguistic rules, and `DJANGO_ENV=test` falls back to SQLite; full native execution requires Docker/Linux. (`frontend/package.json` already overrides `rollup` to `@rollup/wasm-node` for Vite compatibility.)
5. **Synchronous upload fallback without Redis**: If Redis is down, `dispatch_processing_job` runs the entire extraction pipeline synchronously inside the `POST /api/v1/uploads/` HTTP request.
6. **`GraphNodeExpandView` quirks (`apps/graph/views.py`)**:
   - `expand` always queries PostgreSQL (`backend="postgres_fallback"`) rather than Neo4j.
   - If Neo4j *is* live, `GraphExploreView` assigns nodes a `canonical_key` like `"PERSON:john"`, whereas `GraphNodeExpandView` filters `Q(source_entity_id=node_id)` on a Django `UUIDField`, which raises a UUID validation error for non-UUID IDs.
7. **NL Search `target="graph"`**: `SearchIntentSchema` defines `target: Literal["leads", "companies", "graph"]`, but `NaturalLanguageSearchView` only branches on `companies` and treats `graph` the same as `leads`.
8. **Backend endpoints with no Frontend UI ("not implemented" in UI)**:
   - Change password (`POST /api/v1/auth/password/change/`)
   - Edit/remove org members (`PATCH`/`DELETE /api/v1/orgs/members/{id}/`)
   - Audit log viewer (`GET /api/v1/orgs/audit-logs/`)
   - Manual lead creation modal and lead delete button on `LeadsPage`
   - Start processing button for `auto_process=false` uploads (`POST /api/v1/processing/start/`) and Neo4j retry sync button (`POST /api/v1/graph/sync/`)
   - Entity-level verification queue (`ExtractedEntity.needs_verification`), dedicated Campaigns/Sources pages, and Forgot Password / Email Verification flows.

---

## 11. INTERVIEW QUESTIONS

1. **Q: How does this app prevent one company (organization) from seeing another company's leads?**
   **A:** Every tenant table (`Lead`, `Company`, `UploadedFile`, `ExtractedEntity`, `ProcessingJob`, etc.) has an `organization` foreign key. All protected views inherit `OrganizationScopedMixin` (`apps/accounts/permissions.py`), which calls `resolve_organization_membership(request)` using the `X-Organization-ID` header, verifies the user actually has an `OrganizationMembership` row (raising `403 Forbidden` otherwise), and filters every queryset and Neo4j query by `organization` / `organization_id`.

2. **Q: Why do you store data in both PostgreSQL and Neo4j instead of just one database?**
   **A:** PostgreSQL is the transactional source of truth for auth, uploads, audit logs, deduplication, and SQL analytics aggregations (`Count`, `TruncMonth`). Neo4j stores the connected entity graph (`Person -> WORKS_AT -> Company -> LOCATED_IN -> Location`) for graph traversals. Each PG record tracks `graph_sync_status` (`PENDING`, `SYNCED`, `FAILED`), and if Neo4j is offline, graph APIs transparently fall back to a PostgreSQL relationship projection.

3. **Q: Why did you choose a hybrid extraction pipeline instead of sending everything straight to an LLM?**
   **A:** Sending raw tables or prose directly to an LLM is slower, costs money, and risks hallucinating emails or phone numbers. In `hybrid_extractor.py`, Pandas handles structured CSV/Excel columns deterministically, Regex extracts exact emails/phones/dates, spaCy/linguistic rules extract entities offline, and Pydantic (`ExtractedLeadSchema`) validates the final structure.

4. **Q: What happens if a natural-language search query is malicious or tries SQL/Cypher injection?**
   **A:** `NaturalLanguageSearchView` (`apps/intelligence/views.py`) never lets an LLM write SQL or Cypher. The query is parsed into a strict Pydantic `SearchIntentSchema` (`person_name`, `company_name`, `location`, etc.), and those fields are passed solely to parameterized Django ORM `.filter(...__icontains=...)` calls.

5. **Q: How do you handle duplicate leads without accidentally merging two different people who share the same name?**
   **A:** In `apps/leads/cleaning.py` (`evaluate_and_record_duplicates`), automatic `DUPLICATE` marking only happens on an exact normalized email or exact E.164 phone match. If two leads only share a similar name (`rapidfuzz.fuzz.token_sort_ratio >= 0.88`) without matching email/phone, it **never** auto-merges them—it creates a `PENDING` `DuplicateCandidate` for a human reviewer on the Data Processing page.

6. **Q: How do you protect the backend against malicious file uploads or prompt injection inside documents?**
   **A:** `validate_uploaded_file` (`apps/ingestion/validators.py`) enforces allowed extensions, a 25 MB size cap, and magic-byte header checks (blocking executables like `MZ`, `\x7fELF`, `#!`, and verifying `%PDF`/`PK`/OLE2 signatures), then saves files under UUID filenames outside executable paths. When passing text to an LLM (`llm_provider.py`), text is wrapped inside `<untrusted_source_text>` tags with instructions to treat it strictly as data.

7. **Q: What happens when a user uploads a file if Redis or Celery is not running?**
   **A:** `dispatch_processing_job` (`apps/ingestion/tasks.py`) tries `process_uploaded_file_task.delay(...)`. If the Redis broker is unreachable, it catches the exception, logs a warning to `ProcessingLog`, and runs `process_uploaded_file_task.apply(...)` synchronously in-process so the upload still gets processed.

8. **Q: Why does the Analytics page sometimes hide the Conversion Funnel chart?**
   **A:** `AnalyticsFunnelView` (`apps/analytics/views.py`) checks `leads.exclude(conversion_stage="").exists()`. If no uploaded records contain `conversion_stage` values, it returns `{"available": False, "stages": []}`, and `AnalyticsPage.tsx` does not render the funnel chart rather than showing fake numbers.

9. **Q: How does JWT authentication and token refresh work between React and Django?**
   **A:** Django uses `djangorestframework-simplejwt` with `ROTATE_REFRESH_TOKENS=True` and `BLACKLIST_AFTER_ROTATION=True`. On the frontend (`src/api/client.ts`), an Axios request interceptor injects `Authorization: Bearer <access>` and `X-Organization-ID`, and a response interceptor catches `401` errors, shares a single refresh promise to call `/api/v1/auth/token/refresh/`, updates `localStorage`, and retries the failed request.

10. **Q: If you had another sprint on this project, what would you fix or finish first?**
    **A:** First, fix `GraphNodeExpandView` to query Neo4j when active and handle `canonical_key` IDs safely without failing `UUIDField` validation. Second, wire the remaining backend-only features into the UI (change password, member delete/role update, audit logs, `POST /graph/sync/` retry button, and `target="graph"` NL search). Third, integrate LLM enrichment cleanly for partial prose extractions instead of only calling the LLM when rule extraction returns zero leads.
