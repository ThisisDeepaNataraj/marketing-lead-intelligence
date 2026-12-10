# Production Deployment Guide

## 1. Environment Configuration
1. Copy `.env.example` to `.env`.
2. Set `DJANGO_ENV=production` and `DJANGO_DEBUG=False`.
3. Generate a strong random `DJANGO_SECRET_KEY` (50+ characters).
4. Configure `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` to your production domain(s).
5. Set strong credentials for `POSTGRES_PASSWORD` and `NEO4J_PASSWORD`.
6. To enable an external LLM provider, set `LLM_PROVIDER` (`openai` | `anthropic` | `gemini` | `ollama`) and the corresponding API key (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or `GEMINI_API_KEY`). Leave `LLM_PROVIDER=heuristic` for zero-key deterministic extraction.

## 2. Containerized Deployment (Docker Compose)
```bash
docker compose build
docker compose up -d postgres neo4j redis
# Wait for healthchecks, then start backend, celery_worker, and frontend
docker compose up -d
```

## 3. Database Migrations & Admin Bootstrap
```bash
docker compose exec backend python manage.py migrate --noinput
docker compose exec backend python manage.py createsuperuser
```

## 4. Production Hardening Checklist
- Terminate TLS (HTTPS) in front of the Nginx container (e.g., cloud load balancer or Caddy/Traefik).
- Restrict Neo4j Bolt (`7687`), PostgreSQL (`5432`), and Redis (`6379`) ports to private VPC/internal Docker networks in production.
- Back up `postgres_data`, `neo4j_data`, and `media_data` volumes on an automated schedule.
- Monitor Celery worker logs (`docker compose logs -f celery_worker`) and `/api/v1/health/`.
