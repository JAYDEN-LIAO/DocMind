# DocMind — 多模态文档智能系统

**版本**：v2.0 | **状态**：开发中

企业级 RAG 系统，融合多模态文档理解、多跳推理、增量索引与置信度评估。

[English](README.md)

## 核心特性

- **多模态解析** — 从 PDF / Word 中提取文字、表格、图表。文字使用 PDFMiner + python-docx，表格使用 pdfplumber（保留合并单元格 / 跨页），图表使用 PyMuPDF 提取 + Qwen-VL-Max 语义描述。
- **增量索引** — 基于指纹（MD5 多重哈希）的变更检测，仅对变化的 chunk 重新索引。完整的版本历史与 diff 追溯。
- **版本管理** — 每个文档的版本快照。支持时间旅行查询（`as_of` 参数）、版本对比与回滚。自动清理过期版本（最多保留 10 个版本 / 30 天）。
- **多跳推理** — LLM 驱动的问题分解，分析子问题依赖关系。拓扑排序（Kahn 算法）支持并行 / 顺序执行。跳间上下文传递。
- **混合检索** — RRF 融合（k=60）：向量检索（文字）+ 表格检索 + 图表检索，可配置权重（文字 0.5、表格 0.3、图表 0.2）。
- **置信度评估** — 综合得分 = 0.6 × 检索相关性 + 0.4 × 答案自洽性，含跳数惩罚因子。
- **安全与限流** — 按端点限流、文件类型/大小校验、文件名防路径穿越。

## 系统架构

```
文档 → 解析器 → 多模态文档 → 索引器 → Qdrant + SQLite + MinIO
                              │
问题 → 检索器 → [文字 / 表格 / 图表] → 推理器 → 答案 + 置信度 + 引用
```

### 五大核心层

| 层级 | 模块 | 职责 |
|------|------|------|
| **解析层** | `core/parser/` | 从 PDF/Word 中提取文字/表格/图表，生成类型化 chunk |
| **索引层** | `core/indexer/` | 指纹检测、增量 diff、版本管理、事务回滚 |
| **检索层** | `core/retriever/` | 向量 + 表格 + 图表三类检索，RRF 融合 |
| **推理层** | `core/reasoner/` | 问题分解、拓扑执行、答案综合 |
| **评估层** | `core/evaluator/` | 检索相关性 × 自洽性 综合评估 |

## 技术栈

| 层级 | 技术选型 |
|------|----------|
| 后端 | Python 3.11+ / FastAPI 0.110+ |
| 前端 | React 18 + Vite + Ant Design 5 |
| 向量数据库 | Qdrant 1.7+ |
| 元数据库 | SQLite3 |
| 对象存储 | MinIO（兼容 S3） |
| 嵌入模型 | text-embedding-3-small（1536 维） |
| 大模型 | GPT-4o / Qwen-Max（推理）+ Qwen-VL-Max（图表理解） |
| 文档解析 | PDFMiner.six、pdfplumber、PyMuPDF、python-docx |
| 容器化 | Docker + Docker Compose |

## 快速启动

### 环境要求

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose

### 开发模式

```bash
# 1. 克隆仓库
git clone https://github.com/your-username/DocMind.git
cd DocMind

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. 安装依赖
pip install -r requirements.txt

# 4. 启动基础设施（Qdrant + MinIO）
docker-compose up -d qdrant minio

# 5. 配置环境变量
cp env.example .env
# 编辑 .env 填入你的 API Key

# 6. 启动后端
uvicorn main:app --reload --port 8000

# 7. 启动前端（另开终端）
cd react
npm install
npm run dev
```

访问 http://localhost:3000 进入前端界面，http://localhost:8000/docs 查看 Swagger 文档。

### 生产模式（Docker 一键启动）

```bash
cp env.example .env
# 编辑 .env 填入 API Key

docker-compose up -d
```

| 服务 | 地址 |
|------|------|
| 后端 API | http://localhost:8000 |
| API 文档（Swagger） | http://localhost:8000/docs |
| 前端界面 | http://localhost:3000 |
| Qdrant 面板 | http://localhost:6333 |
| MinIO 控制台 | http://localhost:9001 |

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/documents/upload` | 上传 PDF/Word 文档 |
| GET | `/api/v1/documents` | 文档列表（分页） |
| GET | `/api/v1/documents/{doc_id}` | 获取文档详情 |
| DELETE | `/api/v1/documents/{doc_id}` | 软删除文档 |
| POST | `/api/v1/documents/{doc_id}/update` | 增量更新（指纹检测） |
| POST | `/api/v1/query` | 多跳问答（支持 `max_hops`、`as_of`） |
| POST | `/api/v1/query/simple` | 单跳问答（无推理） |
| GET | `/api/v1/admin/versions/{doc_id}` | 版本历史 |
| GET | `/api/v1/admin/versions/{doc_id}/compare` | 版本对比 |
| POST | `/api/v1/admin/versions/{doc_id}/rollback` | 版本回滚 |
| GET | `/api/v1/admin/stats` | 系统统计 |
| GET | `/api/v1/health` | 健康检查 |

## 配置说明

复制 `env.example` 为 `.env`：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `LLM_API_KEY` | OpenAI 兼容 API 密钥 | — |
| `LLM_API_BASEURL` | API 端点地址 | `https://api.openai.com/v1` |
| `LLM_MODEL` | 推理模型 | `gpt-4o` |
| `QWEN_API_KEY` | 阿里云 API 密钥（图表理解） | — |
| `QDRANT_HOST` | Qdrant 地址 | `localhost` |
| `QDRANT_PORT` | Qdrant 端口 | `6333` |
| `MINIO_ACCESS_KEY` | MinIO 访问密钥 | `docmind` |
| `MINIO_SECRET_KEY` | MinIO 秘密密钥 | `docmind123` |
| `LOG_LEVEL` | 日志级别 | `INFO` |

### 核心参数（`config.py`）

| 参数 | 值 | 说明 |
|------|-----|------|
| `MAX_HOPS` | 2（最大 3） | 默认推理跳数 |
| `CONFIDENCE_THRESHOLD` | 0.8 | 置信度阈值（提前终止） |
| `RRF_K` | 60 | RRF 融合常数 |
| `FUSION_WEIGHTS` | text=0.5, table=0.3, chart=0.2 | 检索融合权重 |
| `CHUNK_MAX_TOKENS` | 512 | 每个 chunk 最大 token 数 |
| `VERSION_RETENTION` | 10 版本 / 30 天 | 版本保留策略 |
| `MAX_FILE_SIZE` | 50 MB | 上传大小限制 |
| `ALLOWED_EXTENSIONS` | .pdf, .docx, .doc | 允许的文件类型 |

## 项目结构

```
DocMind/
├── api/                  # FastAPI 路由层
│   ├── document.py       #   文档 CRUD + 上传
│   ├── query.py          #   多跳/简单问答
│   ├── admin.py          #   版本历史、对比、统计
│   └── health.py         #   健康检查
├── core/                 # 核心业务逻辑
│   ├── parser/           #   多模态文档解析
│   │   ├── document_parser.py  # 编排器
│   │   ├── text_parser.py      # PDFMiner + python-docx
│   │   ├── table_parser.py     # pdfplumber（保留结构）
│   │   └── chart_parser.py     # PyMuPDF + Qwen-VL-Max
│   ├── indexer/          #   增量索引 + 版本管理
│   │   ├── fingerprint.py      # MD5 多重哈希指纹
│   │   ├── incremental.py      # 文档索引/更新编排
│   │   ├── diff.py             # Chunk 级 diff 算法
│   │   ├── version_mgr.py      # 版本 CRUD + 清理
│   │   └── rollback.py         # 事务回滚
│   ├── retriever/        #   混合检索层
│   │   ├── vector_store.py     # 向量相似度检索
│   │   ├── table_retriever.py  # 表格专用检索
│   │   ├── chart_retriever.py  # 图表专用检索
│   │   └── fusion.py           # RRF 融合 + 降级
│   ├── reasoner/         #   多跳推理
│   │   ├── types.py            # SubQuestion, ReasoningChain
│   │   ├── decomposer.py       # LLM 问题分解
│   │   ├── executor.py         # 拓扑执行引擎
│   │   ├── parser.py           # LLM 输出解析
│   │   └── synthesizer.py      # 答案综合
│   └── evaluator/        #   置信度评估
│       └── confidence.py       # 检索 × 自洽性
├── models/               # Pydantic 数据模型
│   ├── chunk.py          #   TextChunk, TableChunk, ChartChunk
│   ├── document.py       #   Document, MultiModalDocument
│   ├── query.py          #   QueryRequest/Response, ConfidenceScore
│   ├── version.py        #   VersionInfo, DiffResult, ChangeResult
│   └── error.py          #   ErrorResponse, ErrorCodes
├── storage/              # 存储层
│   ├── qdrant_store.py   #   Qdrant 向量数据库客户端
│   ├── sqlite_store.py   #   SQLite 元数据存储
│   └── minio_store.py    #   MinIO 对象存储（图表/图像）
├── services/             # 业务编排
│   └── rag_service.py    #   端到端 RAG 管线
├── utils/                # 工具函数
│   ├── logging.py        #   结构化日志
│   ├── security.py       #   文件校验、安全过滤
│   ├── pagination.py     #   统一分页
│   ├── rate_limit.py     #   内存速率限制
│   └── text.py           #   Token 计算、文本分割
├── react/                # React 前端（Vite + Ant Design 5）
│   ├── src/pages/        #   DocumentList, DocumentUpload, QueryPage, VersionHistory
│   ├── src/components/   #   Sidebar, 共享组件
│   └── src/services/     #   API 客户端
├── docs/                 # 项目文档
│   ├── ARCHITECTURE.md   #   详细架构设计
│   ├── API.md            #   API 参考文档
│   ├── DEPLOY.md         #   部署指南
│   ├── INTERVIEW.md      #   面试要点整理
│   └── CHANGELOG.md      #   版本更新记录
├── main.py               # FastAPI 入口
├── config.py             # 集中配置
├── docker-compose.yml    # Docker Compose 编排
├── Dockerfile.backend    # 后端 Docker 镜像
├── requirements.txt      # Python 依赖
├── env.example           # 环境变量模板
└── CLAUDE.md             # Claude Code 指引
```

## 文档

- [架构设计](docs/ARCHITECTURE.md) — 数据模型、算法、公式详解
- [API 参考](docs/API.md) — 完整接口规范
- [部署指南](docs/DEPLOY.md) — Docker、生产环境部署
- [面试要点](docs/INTERVIEW.md) — 技术面试核心讲解要点

## 开发阶段

| 阶段 | 时间 | 核心交付物 |
|------|------|-----------|
| Phase 1 | 第 1–2 周 | 多模态文档解析（文字/表格/图表） |
| Phase 2 | 第 3–4 周 | 增量索引 + 版本管理 |
| Phase 3 | 第 5–6 周 | 多跳推理管线 |
| Phase 4 | 第 7–8 周 | React 前端 + Docker 部署 |

## 许可

MIT
