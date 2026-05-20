# DocMind 多模态文档智能系统
# DocMind Multi-Modal Document Intelligence System

**版本**：v2.0
**创建时间**：2026-04-20
**上次更新**：2026-04-21
**状态**：规划完成，已拆分为多个文档

---

## 一、项目定位与目标

### 1.1 项目定位

**企业级多模态RAG深度项目**，主打"多模态理解 + 多跳推理 + 增量索引"

核心差异化：
- 区别于简单的向量检索RAG，强调**推理能力**而非仅检索
- 区别于单模态文档解析，支持**文字+表格+图表**统一理解
- 区别于全量重建的索引，支持**增量更新+版本管理**

### 1.2 简历定位

| 维度 | 描述 |
|------|------|
| **项目名称** | DocMind - 多模态文档智能系统 |
| **核心亮点** | 多跳推理 + 增量索引 + 多模态解析 |
| **技术深度** | L1-L3核心实现 + L4图表理解 |
| **差异化** | 三者合一，形成完整技术闭环 |

### 1.3 面试价值链

```
多跳推理设计（10-15分钟）
    ↓ 问题分解、子问题依赖、终止条件、误差累积
增量索引设计（8-10分钟）
    ↓ 指纹检测、版本管理、时间旅行查询
多模态解析策略（5-8分钟）
    ↓ 表格结构保留、图表语义描述
混合检索融合（5分钟）
    ↓ RRF融合打分
```

---

## 二、技术架构

### 2.1 整体架构

```
用户上传文档（PDF/Word）
         ↓
┌─────────────────────────────────────┐
│         多模态文档解析层              │
│  文字提取 → 表格解析 → 图表理解      │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│         流式增量索引层               │
│  指纹检测 → 增量chunk → 版本管理      │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│         混合检索层                   │
│  向量检索 + 表格检索 + 图表检索       │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│         多跳推理层                   │
│  问题分解 → 迭代检索 → 链式推理      │
└─────────────────────────────────────┘
         ↓
┌─────────────────────────────────────┐
│         置信度评估层                 │
│  检索相关性 × 答案自洽性             │
└─────────────────────────────────────┘
         ↓
       输出回答（带引用 + 置信度）
```

### 2.2 数据流向

```
输入文档
    ↓
DocumentParser → MultiModalDocument
    ↓
IncrementalIndexer → IndexedDocument + VersionHistory
    ↓
HybridRetriever → FusedChunk
    ↓
MultiHopReasoner → ReasoningChain → FinalAnswer
    ↓
ConfidenceEvaluator → AnswerWithConfidence
    ↓
Web API / Web UI
```

### 2.3 核心亮点概览

详见 [docs/INTERVIEW.md](docs/INTERVIEW.md)

| 优先级 | 亮点 | 能讲时长 |
|--------|------|----------|
| **1** | 多跳推理设计 | 10-15分钟 |
| **2** | 增量索引+版本管理 | 8-10分钟 |
| **3** | 多模态解析策略 | 5-8分钟 |
| **4** | 混合检索融合 | 5分钟 |
| **5** | 置信度评估 | 5分钟 |

---

## 三、技术栈

| 层级 | 技术选型 | 说明 |
|------|----------|------|
| **语言** | Python 3.11+ / JavaScript | Python后端 + React前端 |
| **Web框架** | FastAPI 0.110+ | API层 |
| **Web界面** | React 18 + Vite + Ant Design 5 | 前端界面，精美美观 |
| **文档解析** | PDFMiner/six（文字）<br>pdfplumber（表格）<br>PyMuPDF（图表提取）<br>Qwen-VL-Max（图表理解） | 文字提取<br>表格结构保留<br>图表图像提取<br>图表语义描述 |
| **向量数据库** | Qdrant 1.7+（带持久化） | 轻量、支持混合检索 |
| **版本存储** | SQLite3 + MinIO | Python内置无依赖，图表文件存MinIO |
| **对象存储** | MinIO（Docker） | S3兼容，图表等大文件存储 |
| **LLM** | Qwen-Max / GPT-4o（推理）<br>Qwen-VL-Max（图表理解） | 推理用强模型<br>图表理解用多模态 |
| **embedding** | text-embedding-3-small | OpenAI 1536维 |
| **编排框架** | LangChain 0.1+ | 工具调用、Chain组合 |
| **测试框架** | pytest + pytest-asyncio | 单元测试 |
| **日志** | Python logging | 结构化日志 |

---

## 四、文件结构

```
docmind/
├── api/                          # FastAPI路由层
│   ├── __init__.py
│   ├── document.py               # 文档上传/查询API
│   ├── query.py                  # 问答API
│   ├── admin.py                  # 管理API（版本对比等）
│   └── health.py                 # 健康检查API
│
├── core/                         # 核心业务逻辑
│   ├── __init__.py
│   ├── parser/                   # 多模态文档解析
│   │   ├── __init__.py
│   │   ├── text_parser.py
│   │   ├── table_parser.py
│   │   ├── chart_parser.py
│   │   └── document_parser.py
│   ├── indexer/                  # 增量索引层
│   │   ├── __init__.py
│   │   ├── fingerprint.py
│   │   ├── incremental.py
│   │   ├── version_mgr.py
│   │   ├── diff.py
│   │   └── rollback.py
│   ├── retriever/                # 检索层
│   │   ├── __init__.py
│   │   ├── vector_store.py
│   │   ├── table_retriever.py
│   │   ├── chart_retriever.py
│   │   └── fusion.py
│   ├── reasoner/                 # 多跳推理层
│   │   ├── __init__.py
│   │   ├── types.py
│   │   ├── decomposer.py
│   │   ├── parser.py
│   │   ├── executor.py
│   │   └── synthesizer.py
│   └── evaluator/
│       ├── __init__.py
│       └── confidence.py
│
├── models/                       # 数据模型
│   ├── __init__.py
│   ├── chunk.py
│   ├── document.py
│   ├── query.py
│   └── version.py
│
├── storage/                     # 存储层
│   ├── __init__.py
│   ├── qdrant_store.py
│   ├── sqlite_store.py
│   └── minio_store.py
│
├── services/
│   ├── __init__.py
│   └── rag_service.py
│
├── react/                       # React前端
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   └── services/
│   ├── package.json
│   ├── vite.config.js
│   ├── Dockerfile.frontend
│   └── Dockerfile.backend
│
├── utils/
│   ├── __init__.py
│   ├── security.py
│   ├── pagination.py
│   ├── rate_limit.py
│   └── logging.py
│
├── docs/                        # 项目文档
│   ├── ARCHITECTURE.md          # 详细架构设计
│   ├── API.md                   # API接口文档
│   ├── DEPLOY.md                # 部署文档
│   ├── INTERVIEW.md             # 面试要点整理
│   └── CHANGELOG.md            # 版本更新记录
│
├── README.md                    # 项目说明（英文）
├── README_CN.md                # 项目说明（中文）
├── docker-compose.yml
├── env.example
├── config.py
├── main.py
└── requirements.txt
```

---

## 五、快速参考

### 5.1 核心配置

| 配置项 | 值 |
|--------|-----|
| 多跳默认跳数 | 2跳（最大3跳） |
| 置信度阈值 | 0.8 |
| RRF K值 | 60 |
| 融合权重 | text=0.5, table=0.3, chart=0.2 |
| Chunk最大token | 512 |
| 版本保留策略 | 最多10个版本，保留30天 |

### 5.2 Docker容器

| 容器 | 端口 | 说明 |
|------|------|------|
| backend | 8000 | FastAPI |
| frontend | 3000 | React+Nginx |
| qdrant | 6333 | 向量数据库 |
| minio | 9000 | 对象存储 |

### 5.3 API端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/v1/documents/upload | 上传文档 |
| GET | /api/v1/documents | 文档列表 |
| DELETE | /api/v1/documents/{doc_id} | 删除文档 |
| POST | /api/v1/query | 问答 |
| GET | /api/v1/admin/versions/{doc_id} | 版本历史 |
| GET | /health | 健康检查 |

详细API见 [docs/API.md](docs/API.md)

### 5.4 详细设计

| 主题 | 文档 |
|------|------|
| 数据模型、算法、公式 | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| API接口详细定义 | [docs/API.md](docs/API.md) |
| 部署配置、Docker | [docs/DEPLOY.md](docs/DEPLOY.md) |
| 面试要点、问答预判 | [docs/INTERVIEW.md](docs/INTERVIEW.md) |
| 版本变更记录 | [docs/CHANGELOG.md](docs/CHANGELOG.md) |

---

## 六、面试核心亮点

详见 [docs/INTERVIEW.md](docs/INTERVIEW.md)

---

## 七、开发阶段

详见 [docs/ARCHITECTURE.md#十五各阶段详细任务](docs/ARCHITECTURE.md#十五各阶段详细任务)

| 阶段 | 时间 | 核心交付物 |
|------|------|-----------|
| Phase 1 | Week 1-2 | 多模态文档解析 |
| Phase 2 | Week 3-4 | 增量索引+版本管理 |
| Phase 3 | Week 5-6 | 多跳推理Pipeline |
| Phase 4 | Week 7-8 | React前端+Docker部署 |

---

*文档版本：v2.0*
*创建时间：2026-04-20*
*上次更新：2026-04-21*
