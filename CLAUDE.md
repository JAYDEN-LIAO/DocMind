# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

DocMind is a multi-modal document intelligence system (RAG with reasoning). It parses PDF/Word documents into text, table, and chart chunks, indexes them with version control, and answers questions via multi-hop reasoning with confidence scoring.

**Tech Stack**: Python 3.11+ (FastAPI) / React 18 (Vite) / Qdrant (vector DB) / MinIO (object storage)

## Key Commands

```bash
# Start infrastructure
docker-compose up -d qdrant minio

# Run backend (from project root)
uvicorn main:app --reload --port 8000

# Run tests
pytest tests/ -v

# Build Docker images
docker build -f Dockerfile.backend -t docmind-backend .
docker build -f Dockerfile.frontend -t docmind-frontend .
```

## Architecture

The system has 5 core layers:

1. **Multi-modal Parser** (`core/parser/`) - Extracts text/table/chart from PDF/Word using PDFMiner, pdfplumber, PyMuPDF, Qwen-VL
2. **Incremental Indexer** (`core/indexer/`) - Fingerprint detection, diff computation, version management with SQLite + Qdrant
3. **Hybrid Retriever** (`core/retriever/`) - Vector + table + chart retrieval with RRF fusion (k=60, weights: text=0.5, table=0.3, chart=0.2)
4. **Multi-hop Reasoner** (`core/reasoner/`) - Question decomposition, topological sort, parallel execution, context passing
5. **Confidence Evaluator** (`core/evaluator/`) - Score = 0.6×retrieval + 0.4×self_consistency, with hop penalty

## Core Configuration

| Setting | Value |
|---------|-------|
| Max hops | 2 (default), 3 (limit) |
| Confidence threshold | 0.8 |
| Chunk max tokens | 512 |
| RRF K | 60 |
| Version retention | 10 versions max, 30 days |

## API Structure

All APIs under `/api/v1/`:
- `POST /documents/upload` - Upload PDF/Word
- `POST /documents/{id}/update` - Incremental update (fingerprint detection)
- `POST /query` - Multi-hop QA with `max_hops`, `as_of` (time travel)
- `GET /admin/versions/{doc_id}` - Version history
- `GET /admin/versions/{doc_id}/compare?from_version=X&to_version=Y` - Diff view

## Data Flow

```
Document → Parser → MultiModalDocument → Indexer → Qdrant + SQLite
                                        ↓
Query → Retriever → [text/table/chart chunks] → Reasoner → Answer + Confidence
```

## Development Phases

- **Phase 1** (Week 1-2): Multi-modal parsing (text/table/chart)
- **Phase 2** (Week 3-4): Incremental indexing + versioning
- **Phase 3** (Week 5-6): Multi-hop reasoning pipeline
- **Phase 4** (Week 7-8): React UI + Docker deployment

See `general_plan.md` and `docs/ARCHITECTURE.md` for detailed designs, data models, and algorithms.