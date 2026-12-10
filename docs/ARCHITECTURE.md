# System Architecture

## Overview
The Marketing Lead Intelligence Platform separates transactional storage (PostgreSQL), graph traversal (Neo4j), asynchronous document processing (Celery + Redis), and client visualization (React + Cytoscape.js + Recharts).

## Data Flow
1. **Ingestion (`apps/ingestion`)**: Multipart uploads or pasted text are validated for extension, max file size (`25 MB`), and magic-byte signatures, hashed (`SHA-256`), and persisted to immutable storage under `MEDIA_ROOT/uploads/<organization_id>/`.
2. **Parsing (`apps/ingestion/parsers.py`)**: Format-specific parsers (`pandas` for CSV/XLSX/XLS, `pymupdf` + `pytesseract` OCR for PDF, `python-docx` for DOCX, UTF-8/CP1252 decoder for TXT) produce normalized text blocks and tabular records without executing file contents.
3. **Hybrid Extraction (`apps/extraction/hybrid_extractor.py`)**: Combines Regex (emails, phones, dates), Pandas column mapping, spaCy NER (with pure-Python linguistic fallback when spaCy is unavailable), and the provider-independent LLM adapter (`apps/extraction/llm_provider.py`), validated via Pydantic v2 schemas (`apps/extraction/schemas.py`).
4. **Cleaning & Deduplication (`apps/leads/cleaning.py`)**: Validates emails (`email-validator`), formats phones to E.164 (`phonenumbers`), strips legal suffixes from company names, standardizes city names, and routes uncertain name/fuzzy matches (`RapidFuzz`) to `DuplicateCandidate` (`PENDING`) rather than auto-merging distinct people.
5. **Entity & Relationship Persistence (`apps/extraction/entity_relations.py`)**: Stores `ExtractedEntity` (8 types) and `ExtractedRelationship` (8 types) with source document links, confidence scores, and verbatim evidence snippets.
6. **Neo4j Graph Sync (`apps/graph/neo4j_service.py`)**: Executes idempotent parameterized `MERGE` queries scoped by `organization_id` and tracks `graph_sync_status` (`PENDING`, `SYNCED`, `FAILED`) in PostgreSQL for safe retries. When Neo4j is offline, graph read APIs fall back to a read-only PostgreSQL relationship projection labeled `backend: "postgres_fallback"`.
