# DocMind 版本更新记录
# DocMind Changelog

**版本**：v2.0
**关联文档**：[general_plan.md](general_plan.md)

---

## v2.0 (2026-04-21)

### 主要更新

文档拆分重组，更易于维护和参考：

- 拆分为多个文档：general_plan.md + docs/
- 新增ARCHITECTURE.md（详细架构设计）
- 新增API.md（接口文档）
- 新增DEPLOY.md（部署文档）
- 新增INTERVIEW.md（面试要点）

### 详细变更

| 类型 | 变更内容 |
|------|----------|
| 新增 | 项目结构调整为前后端分离（FastAPI + React） |
| 新增 | 添加MinIO对象存储 |
| 新增 | 添加Docker多容器编排 |
| 更新 | 技术栈更新：Streamlit → React + Ant Design |
| 更新 | 项目文档结构重组 |

---

## v1.2 (2026-04-20)

### 修复的问题

| # | 问题 | 修复方案 |
|---|------|----------|
| 1 | chunk_id生成策略缺失 | 格式：{doc_id}_{chunk_type}_{index} |
| 2 | content_hash计算方式缺失 | MD5(content) |
| 3 | metadata结构不完整 | 定义TextChunkMetadata/TableChunkMetadata/ChartChunkMetadata |
| 4 | MultiModalDocument定义缺失 | 补充完整结构 |
| 5 | ChangeResult结构不完整 | 明确added/updated/deleted/unchanged类型 |
| 6 | VersionInfo结构缺失 | 补充完整字段 |
| 7 | Answer.confidence结构不明确 | 补充score/retrieval_score/self_consistency_score/reasons |
| 8 | DELETE行为不明确 | 软删除，版本历史保留 |
| 9 | 版本对比API缺失 | compare_versions端点 |
| 10 | max_hops默认值不明确 | 默认2跳，最大3跳 |
| 11 | 错误响应格式不统一 | ErrorResponse统一格式 |
| 12 | 没有查询历史删除接口 | delete_history_item |
| 13 | SubQuestion.depends_on类型不明确 | list[int]（索引列表） |
| 14 | 并行执行实现缺失 | asyncio.gather + max_concurrency |
| 15 | context传递方式缺失 | build_context_for_step函数 |
| 16 | 拓扑排序算法缺失 | Kahn算法实现 |
| 17 | 置信度计算公式缺失 | 0.6*检索相关性+0.4*自洽性 |
| 18 | 增量更新Diff无原子性 | batch_upsert + 事务回滚 |
| 19 | query_as_of时间格式不明确 | ISO 8601 UTC |
| 20 | 版本号生成策略缺失 | 自增int |
| 21 | embedding模型没有定义 | text-embedding-3-small, 1536维 |
| 22 | chunk_type枚举值 | "text"/"table"/"chart" |
| 23 | top_k配置不明确 | text:20, table/chart:10 |
| 24 | Qwen-VL prompt模板缺失 | CHART_ANALYSIS_PROMPT定义 |
| 25 | PDF图表提取具体方法 | PyMuPDF实现 |
| 26 | Word图表提取说明缺失 | python-docx表格提取 |
| 27 | section_path生成算法缺失 | 基于标题识别的路径算法 |
| 28 | table_id生成策略缺失 | {doc_id}_table_{index} |
| 29 | token计算方式缺失 | tiktoken计算 |
| 30 | SQLite表结构没有定义 | 完整CREATE TABLE语句 |
| 31 | Qdrant collection配置缺失 | 完整VectorParams配置 |
| 32 | file_store目录结构缺失 | {data_dir}/charts/{doc_id}/{chunk_id}.{ext} |
| 33 | API版本控制缺失 | /api/v1前缀 |
| 34 | rate_limit具体实现缺失 | RateLimiter类实现 |
| 35 | SQL注入防护说明缺失 | 参数化查询规范 |
| 36 | 依赖版本没有精确指定 | requirements.txt精确版本 |
| 37 | Qdrant版本没有指定 | v1.7.0 |
| 38 | 没有日志配置 | setup_logging函数 |
| 39 | 没有性能基准 | PERFORMANCE_TARGETS定义 |
| 40 | 没有单元测试框架说明 | pytest说明 |

---

## v1.1 (2026-04-20)

### 修复的问题

| # | 问题 | 修复方案 |
|---|------|----------|
| 1 | max_hop数值不一致 | 明确默认2跳，扩展3跳 |
| 2 | append-only日志无限增长 | VERSION_RETENTION策略 |
| 3 | 并发更新冲突无处理 | 乐观锁（expected_version） |
| 4 | API密钥硬编码不安全 | 改为环境变量os.getenv |
| 5 | LLM输出格式解析可能失败 | parser.py重试+fallback |
| 6 | Qwen-VL调用缺少错误处理 | 超时+重试+降级策略 |
| 7 | 文件上传安全校验缺失 | validate_file + sanitize_filename |
| 8 | 向量数据库没有持久化 | docker-compose数据卷挂载 |
| 9 | Chunk粒度没有明确定义 | CHUNK_STRATEGY定义 |
| 10 | 没有健康检查接口 | api/health.py |
| 11 | 大文档解析内存问题 | 流式解析+内存检查+GC |
| 12 | 没有分页 | API统一增加分页参数 |
| 13 | RRF权重没有依据说明 | 经验值说明+可配置 |

### 新增模块

| 文件 | 说明 |
|------|------|
| utils/security.py | 文件安全校验 |
| utils/pagination.py | 分页工具 |
| core/indexer/rollback.py | 事务回滚管理 |
| core/reasoner/parser.py | LLM输出解析 |
| api/health.py | 健康检查 |
| storage/minio_store.py | MinIO对象存储 |

---

## v1.0 (2026-04-20)

### 初始版本

初始规划文档，包含：

- 项目定位：多模态RAG深度项目
- 四阶段开发计划
- 技术栈选型
- 文件结构
- 核心模块设计

---

## 未来计划

| 版本 | 计划内容 |
|------|----------|
| v2.1 | 实现Phase 1多模态解析 |
| v2.2 | 实现Phase 2增量索引 |
| v2.3 | 实现Phase 3多跳推理 |
| v2.4 | 实现Phase 4前端+部署 |

---

*文档版本：v2.0*
*创建时间：2026-04-20*
*上次更新：2026-04-21*
