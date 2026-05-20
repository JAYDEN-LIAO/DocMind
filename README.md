# DocMind — Multi-Modal Document Intelligence System

**Version**: v2.0 | **Status**: In Development

Enterprise-grade RAG system with multi-modal document understanding, multi-hop reasoning, incremental indexing, and confidence scoring.

[中文文档](README_CN.md)

## Features

- **Multi-modal Parsing** — Extract text, tables, and charts from PDF / Word documents. Text via PDFMiner + python-docx, tables via pdfplumber (preserving merged cells / spanning), charts via PyMuPDF + Qwen-VL-Max semantic description.
- **Incremental Indexing** — Fingerprint-based change detection (MD5 multi-hash). Only changed chunks are re-indexed. Full version history with diff tracking.
- **Version Control** — Version snapshots per document. Time-travel queries (`as_of` parameter). Version comparison and rollback support. Auto-cleanup of old versions.
- **Multi-hop Reasoning** — LLM-driven question decomposition into sub-questions with dependency analysis. Topological sort (Kahn's algorithm) for parallel / sequential execution. Context passing between hops.
- **Hybrid Retrieval** — Reciprocal Rank Fusion (RRF, k=60) combining vector search (text), table retrieval, and chart retrieval with configurable weights (text=0.5, table=0.3, chart=0.2).
- **Confidence Scoring** — Composite score = 0.6 × retrieval relevance + 0.4 × answer self-consistency, with hop-depth penalty.
- **Rate Limiting & Security** — Per-endpoint rate limiting, file type/size validation, filename sanitization against path traversal.

## Architecture

```
Document → Parser → MultiModalDocument → Indexer → Qdrant + SQLite + MinIO
                                          │
Query → Retriever → [Text / Table / Chart chunks] → Reasoner → Answer + Confidence + Citations
```

### 5 Core Layers

| Layer | Module | Responsibility |
|-------|--------|----------------|
| **Parser** | `core/parser/` | Extract text/table/chart from PDF/Word into typed chunks |
| **Indexer** | `core/indexer/` | Fingerprint detection, incremental diff, version management, rollback |
| **Retriever** | `core/retriever/` | Vector + table + chart retrieval with RRF fusion |
| **Reasoner** | `core/reasoner/` | Question decomposition, topological execution, answer synthesis |
| **Evaluator** | `core/evaluator/` | Confidence scoring with retrieval × self-consistency |

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.11+ / FastAPI 0.110+ |
| Frontend | React 18 + Vite + Ant Design 5 |
| Vector DB | Qdrant 1.7+ |
| Metadata DB | SQLite3 |
| Object Storage | MinIO (S3-compatible) |
| Embeddings | text-embedding-3-small (1536d) |
| LLM | GPT-4o / Qwen-Max (reasoning) + Qwen-VL-Max (chart understanding) |
| Parsing | PDFMiner.six, pdfplumber, PyMuPDF, python-docx |
| Containerization | Docker + Docker Compose |

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose

### Development Mode

```bash
# 1. Clone the repository
git clone https://github.com/your-username/DocMind.git
cd DocMind

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start infrastructure (Qdrant + MinIO)
docker-compose up -d qdrant minio

# 5. Configure environment
cp env.example .env
# Edit .env with your API keys

# 6. Start backend
uvicorn main:app --reload --port 8000

# 7. Start frontend (another terminal)
cd react
npm install
npm run dev
```

Visit http://localhost:3000 for the UI, http://localhost:8000/docs for Swagger.

### Production Mode (Docker)

```bash
cp env.example .env
# Edit .env with your API keys

docker-compose up -d
```

| Service | URL |
|---------|-----|
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| Frontend UI | http://localhost:3000 |
| Qdrant Dashboard | http://localhost:6333 |
| MinIO Console | http://localhost:9001 |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/documents/upload` | Upload PDF/Word document |
| GET | `/api/v1/documents` | List documents (paginated) |
| GET | `/api/v1/documents/{doc_id}` | Get document details |
| DELETE | `/api/v1/documents/{doc_id}` | Soft-delete document |
| POST | `/api/v1/documents/{doc_id}/update` | Incremental update (fingerprint detection) |
| POST | `/api/v1/query` | Multi-hop QA with `max_hops`, `as_of` |
| POST | `/api/v1/query/simple` | Single-hop QA (no reasoning) |
| GET | `/api/v1/admin/versions/{doc_id}` | Version history |
| GET | `/api/v1/admin/versions/{doc_id}/compare` | Diff between versions |
| POST | `/api/v1/admin/versions/{doc_id}/rollback` | Rollback to version |
| GET | `/api/v1/admin/stats` | System statistics |
| GET | `/api/v1/health` | Health check |

## Configuration

Copy `env.example` to `.env`:

| Variable | Description | Default |
|----------|-------------|---------|
| `LLM_API_KEY` | OpenAI-compatible API key | — |
| `LLM_API_BASEURL` | API base URL | `https://api.openai.com/v1` |
| `LLM_MODEL` | Model for reasoning | `gpt-4o` |
| `QWEN_API_KEY` | Alibaba Cloud API key (chart analysis) | — |
| `QDRANT_HOST` | Qdrant host | `localhost` |
| `QDRANT_PORT` | Qdrant port | `6333` |
| `MINIO_ACCESS_KEY` | MinIO access key | `docmind` |
| `MINIO_SECRET_KEY` | MinIO secret key | `docmind123` |
| `LOG_LEVEL` | Logging level | `INFO` |

### Key Parameters (`config.py`)

| Parameter | Value | Description |
|-----------|-------|-------------|
| `MAX_HOPS` | 2 (max 3) | Default reasoning hops |
| `CONFIDENCE_THRESHOLD` | 0.8 | Confidence threshold for early termination |
| `RRF_K` | 60 | RRF fusion constant |
| `FUSION_WEIGHTS` | text=0.5, table=0.3, chart=0.2 | Retrieval fusion weights |
| `CHUNK_MAX_TOKENS` | 512 | Max tokens per chunk |
| `VERSION_RETENTION` | 10 versions / 30 days | Version cleanup policy |
| `MAX_FILE_SIZE` | 50 MB | Upload limit |
| `ALLOWED_EXTENSIONS` | .pdf, .docx, .doc | Allowed file types |

## Project Structure

```
DocMind/
├── api/                  # FastAPI route layer
│   ├── document.py       #   Document CRUD + upload
│   ├── query.py          #   Multi-hop / simple QA
│   ├── admin.py          #   Version history, diff, stats
│   └── health.py         #   Health check
├── core/                 # Core business logic
│   ├── parser/           #   Multi-modal document parsing
│   │   ├── document_parser.py  # Orchestrator
│   │   ├── text_parser.py      # PDFMiner + python-docx
│   │   ├── table_parser.py     # pdfplumber (structure-preserving)
│   │   └── chart_parser.py     # PyMuPDF + Qwen-VL-Max
│   ├── indexer/          #   Incremental indexing + versioning
│   │   ├── fingerprint.py      # MD5 multi-hash fingerprint
│   │   ├── incremental.py      # Document index/update orchestration
│   │   ├── diff.py             # Chunk-level diff algorithm
│   │   ├── version_mgr.py      # Version CRUD + cleanup
│   │   └── rollback.py         # Transaction rollback
│   ├── retriever/        #   Hybrid retrieval layer
│   │   ├── vector_store.py     # Vector similarity search
│   │   ├── table_retriever.py  # Table-specific retrieval
│   │   ├── chart_retriever.py  # Chart-specific retrieval
│   │   └── fusion.py           # RRF fusion + fallback
│   ├── reasoner/         #   Multi-hop reasoning
│   │   ├── types.py            # SubQuestion, ReasoningChain
│   │   ├── decomposer.py       # LLM question decomposition
│   │   ├── executor.py         # Topological execution engine
│   │   ├── parser.py           # LLM output parser
│   │   └── synthesizer.py      # Answer synthesis
│   └── evaluator/        #   Confidence evaluation
│       └── confidence.py       # Retrieval × self-consistency
├── models/               # Pydantic data models
│   ├── chunk.py          #   TextChunk, TableChunk, ChartChunk
│   ├── document.py       #   Document, MultiModalDocument
│   ├── query.py          #   QueryRequest/Response, ConfidenceScore
│   ├── version.py        #   VersionInfo, DiffResult, ChangeResult
│   └── error.py          #   ErrorResponse, ErrorCodes
├── storage/              # Storage layer
│   ├── qdrant_store.py   #   Qdrant vector DB client
│   ├── sqlite_store.py   #   SQLite metadata store
│   └── minio_store.py    #   MinIO object storage (charts/images)
├── services/             # Business logic orchestration
│   └── rag_service.py    #   End-to-end RAG pipeline
├── utils/                # Utilities
│   ├── logging.py        #   Structured logging
│   ├── security.py       #   File validation, sanitization
│   ├── pagination.py     #   Unified pagination
│   ├── rate_limit.py     #   In-memory rate limiter
│   └── text.py           #   Token counting, text splitting
├── react/                # React frontend (Vite + Ant Design 5)
│   ├── src/pages/        #   DocumentList, DocumentUpload, QueryPage, VersionHistory
│   ├── src/components/   #   Sidebar, shared components
│   └── src/services/     #   API client
├── docs/                 # Documentation
│   ├── ARCHITECTURE.md   #   Detailed architecture design
│   ├── API.md            #   API reference
│   ├── DEPLOY.md         #   Deployment guide
│   ├── INTERVIEW.md      #   Interview talking points
│   └── CHANGELOG.md      #   Changelog
├── main.py               # FastAPI entry point
├── config.py             # Centralized configuration
├── docker-compose.yml    # Docker Compose orchestration
├── Dockerfile.backend    # Backend Docker image
├── requirements.txt      # Python dependencies
├── env.example           # Environment variables template
└── CLAUDE.md             # Claude Code guidance
```

## Documentation

- [Architecture Design](docs/ARCHITECTURE.md) — Data models, algorithms, formulas
- [API Reference](docs/API.md) — Complete API specification
- [Deployment Guide](docs/DEPLOY.md) — Docker, production setup
- [Interview Points](docs/INTERVIEW.md) — Key talking points for technical interviews

## Development Phases

| Phase | Timeline | Deliverables |
|-------|----------|-------------|
| Phase 1 | Week 1–2 | Multi-modal parsing (text/table/chart) |
| Phase 2 | Week 3–4 | Incremental indexing + version control |
| Phase 3 | Week 5–6 | Multi-hop reasoning pipeline |
| Phase 4 | Week 7–8 | React UI + Docker deployment |

## License

MIT
