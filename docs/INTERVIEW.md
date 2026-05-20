# DocMind 面试要点整理
# DocMind Interview Key Points

**版本**：v2.0
**关联文档**：[general_plan.md](general_plan.md)

---

## 一、项目概述（1分钟）

### 1.1 一句话介绍

> DocMind是一个企业级多模态文档智能系统，支持PDF/Word文档的多模态解析（文字+表格+图表）、增量索引与版本管理、多跳推理问答。

### 1.2 核心能力

| 能力 | 说明 |
|------|------|
| 多模态解析 | 文字、表格、图表统一解析 |
| 增量索引 | 文档变更只更新变化部分 |
| 多跳推理 | 复杂问题分解、迭代检索 |
| 版本管理 | 支持时间旅行查询 |
| 引用溯源 | 每个答案标注来源和置信度 |

### 1.3 与其他项目的差异

| 项目 | 核心差异 |
|------|----------|
| MediaRadar | 侧重LangGraph状态机、舆情分析 |
| 智算Excel | 侧重ReAct、工具调用 |
| **DocMind** | 侧重RAG深度（多跳推理+增量索引+多模态） |

---

## 二、核心亮点详解

### 亮点1：多跳推理（最重要，10-15分钟）

**Q：请介绍多跳推理的设计**

#### 2.1.1 为什么需要多跳？

- 复杂问题往往需要多步推理
- 如："2024年供应链变化与图表趋势有什么关系？"需要：
  1. 第一跳：查供应链变化
  2. 第二跳：查图表趋势
  3. 综合回答

#### 2.1.2 问题分解设计

```python
class SubQuestion:
    id: int              # 子问题索引
    text: str            # 子问题文本
    expected_chunk_type: str  # 预期检索类型（text/table/chart）
    depends_on: list[int]  # 依赖的子问题索引
```

**分解Prompt示例**：

```
你是一个问题分解专家。将复杂问题分解为简单的子问题。

示例：
问题：2024年供应链变化与图表趋势有什么关系？
分解：
1. 2024年供应链有哪些主要变化？（预期：text）
2. 图表反映什么趋势？（预期：chart）
3. 两者有什么关系？（预期：无依赖）
```

#### 2.1.3 依赖关系处理

**拓扑排序（Kahn算法）**：

```python
def topological_sort(sub_questions):
    # 构建依赖图
    in_degree = {sq.id: 0 for sq in sub_questions}
    graph = defaultdict(list)
    
    for sq in sub_questions:
        for dep_id in sq.depends_on:
            graph[dep_id].append(sq.id)
            in_degree[sq.id] += 1
    
    # 按入度排序
    queue = deque([id for id, deg in in_degree.items() if deg == 0])
    sorted_ids = []
    
    while queue:
        node = queue.popleft()
        sorted_ids.append(node)
        for neighbor in graph[node]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
```

**循环依赖处理**：打破最后一个依赖

#### 2.1.4 终止条件

```python
MAX_HOPS = 2  # 默认2跳
CONFIDENCE_THRESHOLD = 0.8

def should_terminate(steps):
    # 条件1：达到最大跳数
    if len(steps) >= MAX_HOPS:
        return True, "max_hops"
    
    # 条件2：所有置信度>阈值（OR逻辑）
    if all(step.confidence >= CONFIDENCE_THRESHOLD for step in steps):
        return True, "confidence_threshold"
    
    return False, ""
```

#### 2.1.5 并行执行优化

```python
async def execute_parallel(steps, max_concurrency=3):
    semaphore = asyncio.Semaphore(max_concurrency)
    
    groups = group_by_level(steps)
    for group in groups:
        tasks = [execute_with_semaphore(step) for step in group]
        await asyncio.gather(*tasks)
```

---

**Q：多跳的误差累积问题怎么解决？**

- 每跳有置信度评估
- 低于阈值的中间结果不参与最终推理
- 跳数惩罚：`retrieval_score *= (1 - 0.1 * (reasoning_depth - 1))`

---

**Q：子问题依赖怎么处理？**

- 用拓扑排序按依赖顺序执行
- 前序问题的答案通过context传递给后续问题
- 循环依赖时打破最后一个依赖

---

### 亮点2：增量索引（8-10分钟）

**Q：请介绍增量索引的设计**

#### 2.2.1 为什么需要增量索引？

- 文档更新时全量重建代价高
- 保留版本历史支持时间旅行查询
- 面试差异化：生产级系统必备

#### 2.2.2 指纹检测算法

```python
def compute_fingerprint(doc):
    # 1. 内容hash
    content_hash = MD5(doc.raw_content)
    # 2. 长度
    length = len(doc.raw_content)
    # 3. 关键段落hash（前5个chunk）
    key_hash = MD5("|".join(chunk.content[:200] for chunk in doc.all_chunks[:5]))
    # 4. 最终指纹
    return MD5(f"{content_hash}|{length}|{key_hash}")
```

#### 2.2.3 Chunk级别Diff

```python
def compute_diff(old_chunks, new_chunks):
    old_map = {c.chunk_id: c for c in old_chunks}
    new_map = {c.chunk_id: c for c in new_chunks}
    
    added = [new_chunk for id, new_chunk in new_map.items() if id not in old_map]
    updated = [new_chunk for id, new_chunk in new_map.items() 
               if id in old_map and old_map[id].content_hash != new_chunk.content_hash]
    deleted = [id for id in old_map if id not in new_map]
    
    return DiffResult(added, updated, deleted)
```

#### 2.2.4 原子性保证

```python
def update_document(doc_id, new_doc):
    tx_id = rollback_manager.begin_transaction(doc_id)
    
    try:
        # Batch操作保证原子性
        qdrant_store.batch_upsert(chunks)
        version_manager.add(doc_id, fingerprint, chunks)
        rollback_manager.commit(tx_id)
    except:
        rollback_manager.rollback(tx_id)
        raise
```

#### 2.2.5 版本清理策略

```python
VERSION_RETENTION = {
    "max_versions_per_chunk": 10,  # 最多保留10个版本
    "keep_last_n_days": 30         # 只保留30天内版本
}
```

---

**Q：时间旅行查询怎么实现？**

```python
def query_as_of(query, timestamp, doc_ids):
    # 1. 获取timestamp前的版本
    versions = version_manager.get_versions_before(doc_ids, timestamp)
    latest = versions[0]
    
    # 2. 获取该版本的chunks
    version_chunks = sqlite_store.get_chunks_at_version(latest.version_id)
    
    # 3. 检索
    return hybrid_retriever.search(query, chunk_ids=[c.chunk_id for c in version_chunks])
```

---

### 亮点3：多模态解析（5-8分钟）

**Q：表格解析时表头怎么保留？**

```python
class TableChunk:
    header_row: list[str]  # 表头行
    data_rows: list[list[str]]  # 数据行
    
    @property
    def content(self):
        # 转可检索文本：表头 | 数据行1\n...
        header = " | ".join(self.header_row)
        rows = [" | ".join(row) for row in self.data_rows]
        return f"{header}\n{rows.join('\n')}"
```

**跨页表格合并**：通过table_id判断是否同一表格

---

**Q：图表描述怎么存？**

```python
class ChartChunk:
    raw_image_path: str  # MinIO存储路径
    llm_description: str  # Qwen-VL生成的描述
    
    @property
    def content(self):
        return self.llm_description  # 用描述作为可检索内容
```

---

### 亮点4：混合检索融合（5分钟）

**Q：RRF融合原理？**

```python
def reciprocal_rank_fusion(result_lists, weights, k=60):
    """score = Σ weight[type] / (k + rank[type])"""
    fused = {}
    
    for chunk_type, results in result_lists.items():
        weight = weights.get(chunk_type, 1.0)
        for rank, chunk in enumerate(results, 1):
            score = weight / (k + rank)
            fused[chunk.chunk_id].score += score
    
    return sorted(fused.values(), key=lambda x: x.score, reverse=True)
```

**权重配置**：text=0.5, table=0.3, chart=0.2

---

### 亮点5：置信度评估（5分钟）

**Q：置信度怎么量化？**

```python
def calculate_confidence(retrieval_scores, self_consistency_score):
    # 检索相关性：top-5平均
    retrieval_score = mean(top5(retrieval_scores))
    
    # 综合得分
    confidence = 0.6 * retrieval_score + 0.4 * self_consistency_score
    
    return min(max(confidence, 0.0), 1.0)
```

---

## 三、技术细节问答

### Q：为什么选择Qdrant？

- 轻量，Docker一行启动
- 支持混合检索（向量+metadata）
- Python客户端友好
- 社区活跃

### Q：为什么不用LangChain？

- 方案设计时过于定制化，LangChain反而是限制
- 多跳推理的依赖处理需要自定义
- Phase 1先保证核心链路，Phase 2再考虑编排框架

### Q：SQLite在高并发下够用吗？

- 当前单实例部署，SQLite完全够用
- 设计上预留了切换PostgreSQL的接口
- 版本查询是读多写少场景，SQLite读性能很好

### Q：Qwen-VL成本怎么控制？

- 速率限制：5次/分钟
- 重试用指数退避
- 降级策略：失败后用规则解析

---

## 四、项目架构设计问题

### Q：整体架构？

```
文档上传 → 多模态解析 → 增量索引 → 混合检索 → 多跳推理 → 置信度评估 → 响应
```

### Q：各层怎么协同？

| 协作点 | 说明 |
|--------|------|
| 多模态→索引 | 图表描述、表格结构都作为独立chunk |
| 增量→推理 | 新文档不影响正在进行的推理 |
| 多模态→多跳 | 问题分解时判断查什么类型的chunk |

### Q：最大的技术挑战？

- **多跳推理的误差累积**：通过置信度加权过滤
- **增量更新的原子性**：batch操作+事务回滚
- **图表的语义鸿沟**：描述可能与实际数据不完全一致，用双路检索互补

---

## 五、面试反问准备

当面试官问"你有什么问题要问"时：

1. **技术方向**：
   - "你们在RAG场景下有哪些实践经验？"
   - "多跳推理在真实业务中用量大吗？"

2. **团队协作**：
   - "你们是怎么分工的？"
   - "开发流程是什么样的？"

3. **职业发展**：
   - "这个岗位的技术成长路径是什么？"

---

*文档版本：v2.0*
*创建时间：2026-04-20*
*上次更新：2026-04-21*
