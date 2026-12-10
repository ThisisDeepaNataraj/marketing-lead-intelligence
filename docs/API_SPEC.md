# REST API Specification (`/api/v1/`)

Interactive OpenAPI / Swagger documentation is served at `/api/docs/` and schema JSON at `/api/schema/`.

## Authentication & Headers
- Authenticate via `Authorization: Bearer <access_token>`
- Scope multi-tenant requests via `X-Organization-ID: <organization_uuid>` (defaults to the user's default organization; cross-org access is rejected with `403 Forbidden`).

## Endpoints

### Authentication (`/api/v1/auth/`)
- `POST /auth/register/` — Register user, create initial organization + `ADMIN` membership, return JWT pair.
- `POST /auth/login/` — Authenticate email/password, return JWT pair + organizations.
- `POST /auth/token/refresh/` — Rotate refresh token.
- `POST /auth/logout/` — Blacklist refresh token.
- `GET, PATCH /auth/profile/` — Retrieve or update user profile.
- `POST /auth/password/change/` — Update authenticated user's password.

### Organizations (`/api/v1/orgs/`)
- `GET, POST /orgs/` — List user's organizations or create a new organization.
- `GET, POST /orgs/members/` — List members (`HasOrganizationAccess`) or add/update role (`ADMIN` only).
- `PATCH, DELETE /orgs/members/{member_id}/` — Update role or remove member (`ADMIN` only).
- `GET /orgs/audit-logs/` — View organization audit log (`ADMIN` only).

### Uploads & Processing (`/api/v1/uploads/`, `/api/v1/processing/`)
- `GET, POST /uploads/` — List uploads or ingest multi-part `files` / `pasted_text`.
- `GET, DELETE /uploads/{upload_id}/` — Inspect upload metadata + preview, or delete authorized upload.
- `POST /processing/start/` — Queue processing jobs for `upload_ids`.
- `GET /processing/jobs/` & `/processing/jobs/{job_id}/` — Poll job status and extraction counts.
- `GET /processing/jobs/{job_id}/logs/` — Retrieve stage-by-stage execution logs.
- `POST /processing/jobs/{job_id}/retry/` — Retry failed job.

### Leads, Companies & Duplicates (`/api/v1/leads/`, `/api/v1/companies/`, `/api/v1/duplicates/`)
- `GET, POST /leads/` — Filterable (`search`, `name`, `company`, `location`, `industry`, `product`, `source`, `campaign`, `status`, `needs_review`) lead list & manual creation.
- `GET, PATCH, DELETE /leads/{lead_id}/` — Inspect evidence, update status/verification, or delete.
- `GET /companies/` & `/companies/{company_id}/` — Normalized companies and linked leads.
- `GET /campaigns/` & `GET /sources/` — Campaign and marketing source summaries.
- `GET /duplicates/` & `POST /duplicates/{duplicate_id}/resolve/` — Review uncertain matches (`MERGE` or `DISMISS`).

### Knowledge Graph (`/api/v1/graph/`)
- `GET /graph/` — Query org-scoped nodes & edges (`entity_types`, `search`, `limit`).
- `GET /graph/nodes/{node_id}/expand/` — Expand 1-hop neighborhood.
- `GET /graph/search/?q=...` — Search entities in organization.
- `GET /graph/stats/` — Node/edge counts and PG-to-Neo4j sync health.
- `POST /graph/sync/` — Retry syncing pending/failed records to Neo4j.
- `POST /graph/explain/` — Return evidence snippets supporting node relationships.

### Analytics, Search, Insights & Reports
- `GET /analytics/kpis/`, `/analytics/distributions/`, `/analytics/trends/`, `/analytics/funnel/`
- `POST /search/nl/` — Body: `{"query": "..."}` -> returns validated `intent` + matching leads/companies.
- `GET, POST /insights/generate/` — Returns `observed_summary` + evidence-grounded `insights`.
- `GET /reports/leads/export/?export_format=csv|xlsx|pdf`
- `GET /reports/analytics/export/?export_format=pdf|xlsx`
