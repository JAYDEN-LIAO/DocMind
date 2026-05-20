# DocMind 架构设计文档
# DocMind Architecture Design Document

**版本**：v2.0
**关联文档**：[general_plan.md](general_plan.md)

---

## 一、数据模型完整定义

### 1.1 Chunk与Metadata

```python
# models/chunk.py

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import hashlib

class ChunkType(str, Enum):
    TEXT = "text"
    TABLE = "table"
    CHART = "chart"

class TextChunkMetadata(BaseModel):
    """文字chunk的metadata"""
    page_number: int = Field(..., description="页码，从1开始")
    section_path: str = Field(default="", description="章节路径，格式：1.1.3")
    font_size: Optional[float] = None
    is_heading: bool = False
    heading_level: Optional[int] = None  # 1-6，对应h1-h6

class TableChunkMetadata(TextChunkMetadata):
    """表格chunk的metadata"""
    table_id: str = Field(..., description="表格唯一ID，格式：{doc_id}_table_{index}")
    row_count: int
    column_count: int
    has_merged_cells: bool = False

class ChartChunkMetadata(TextChunkMetadata):
    """图表chunk的metadata"""
    chart_id: str = Field(..., description="图表唯一ID，格式：{doc_id}_chart_{index}")
    raw_image_path: str = Field(..., description="原始图像路径")
    chart_type: Optional[str] = None  # "line", "bar", "pie", "scatter", "other"
    llm_description: str = ""

class Chunk(BaseModel):
    """Chunk基类"""
    chunk_id: str = Field(..., description="Chunk唯一ID，格式：{doc_id}_{chunk_type}_{index}")
    doc_id: str
    chunk_type: ChunkType
    content: str = Field(..., description="可检索的文本内容")
    metadata: TextChunkMetadata | TableChunkMetadata | ChartChunkMetadata
    content_hash: str = Field(..., description="内容MD5 hash，用于diff")
    token_count: int = Field(default=0, description="token数量")
    
    @staticmethod
    def compute_content_hash(content: str) -> str:
        """计算内容MD5 hash"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()

class TextChunk(Chunk):
    """文字Chunk"""
    chunk_type: ChunkType = ChunkType.TEXT
    metadata: TextChunkMetadata

class TableChunk(Chunk):
    """表格Chunk"""
    chunk_type: ChunkType = ChunkType.TABLE
    metadata: TableChunkMetadata
    header_row: list[str] = Field(default_factory=list, description="表头行")
    data_rows: list[list[str]] = Field(default_factory=list, description="数据行")
    
    @property
    def content(self) -> str:
        """表格的可检索文本：表头 + 分隔符 + 数据行"""
        header = " | ".join(self.header_row)
        rows = [" | ".join(row) for row in self.data_rows]
        return f"{header}\n{'\n'.join(rows)}"

class ChartChunk(Chunk):
    """图表Chunk"""
    chunk_type: ChunkType = ChunkType.CHART
    metadata: ChartChunkMetadata

def generate_chunk_id(doc_id: str, chunk_type: ChunkType, index: int) -> str:
    """生成Chunk ID
    
    格式：{doc_id}_{chunk_type}_{index}
    示例：doc_001_text_0, doc_001_table_0, doc_001_chart_0
    """
    return f"{doc_id}_{chunk_type.value}_{index}"
```

### 1.2 Document结构

```python
# models/document.py

from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime

class DocumentMetadata(BaseModel):
    """文档级别元数据"""
    author: Optional[str] = None
    title: Optional[str] = None
    created_date: Optional[datetime] = None
    page_count: int = 0
    file_size: int = 0  # bytes
    
class Document(BaseModel):
    """文档完整结构"""
    doc_id: str = Field(..., description="文档唯一ID")
    name: str = Field(..., description="文件名")
    chunks: list[Chunk] = Field(default_factory=list, description="所有chunks")
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    is_deleted: bool = Field(default=False, description="软删除标记")
    deleted_at: Optional[datetime] = None
    
class MultiModalDocument(BaseModel):
    """解析后的多模态文档（中间态）"""
    doc_id: str
    name: str
    raw_content: bytes = Field(..., description="原始文件内容")
    text_chunks: list[TextChunk] = Field(default_factory=list)
    table_chunks: list[TableChunk] = Field(default_factory=list)
    chart_chunks: list[ChartChunk] = Field(default_factory=list)
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    
    @property
    def all_chunks(self) -> list[Chunk]:
        """所有类型的chunks合并"""
        return [*self.text_chunks, *self.table_chunks, *self.chart_chunks]
    
    @property
    def chunk_count(self) -> int:
        return len(self.all_chunks)
```

### 1.3 版本相关结构

```python
# models/version.py

from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime

class VersionInfo(BaseModel):
    """版本信息"""
    version_id: str = Field(..., description="版本ID，格式：{doc_id}_v{version_number}")
    doc_id: str
    version_number: int = Field(..., description="自增版本号，从1开始")
    fingerprint: str = Field(..., description="该版本的文档指纹")
    created_at: datetime = Field(default_factory=datetime.now)
    total_chunk_count: int = Field(default=0, description="该版本总chunk数")
    changed_chunk_count: int = Field(default=0, description="相比上一版本变化数")

class DiffResult(BaseModel):
    """Diff结果"""
    added: list[Chunk] = Field(default_factory=list, description="新增的chunks")
    updated: list[Chunk] = Field(default_factory=list, description="更新的chunks（含新content_hash）")
    deleted: list[str] = Field(default_factory=list, description="删除的chunk_id列表")
    unchanged: list[Chunk] = Field(default_factory=list, description="未变化的chunks")

class ChangeResult(BaseModel):
    """变更检测结果"""
    change_type: str = Field(..., description="new/updated/unchanged")
    fingerprint: str
    diff: Optional[DiffResult] = None  # unchained时为None
    
class ChunkVersion(BaseModel):
    """单个chunk的版本历史"""
    id: str  # 格式：{chunk_id}_v{version_number}
    chunk_id: str
    version_number: int
    content: str
    content_hash: str
    created_at: datetime
```

### 1.4 Query与Answer结构

```python
# models/query.py

from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime

class ConfidenceScore(BaseModel):
    """置信度评分"""
    score: float = Field(..., ge=0.0, le=1.0, description="综合置信度，0-1")
    retrieval_score: float = Field(default=0.0, ge=0.0, le=1.0, description="检索相关性得分")
    self_consistency_score: float = Field(default=0.0, ge=0.0, le=1.0, description="答案自洽性得分")
    reasons: list[str] = Field(default_factory=list, description="置信度说明")
    
    def __init__(
        retrieval_scores: list[float] | None = None,
        self_consistency_score: float = 0.0,
        **kwargs
    ):
        """计算综合置信度：0.6 * 检索相关性 + 0.4 * 自洽性"""
        retrieval_score = 0.0
        if retrieval_scores:
            # 取top-5的平均相似度
            top_scores = sorted(retrieval_scores, reverse=True)[:5]
            retrieval_score = sum(top_scores) / len(top_scores) if top_scores else 0.0
        
        # 综合得分
        score = 0.6 * retrieval_score + 0.4 * self_consistency_score
        score = min(max(score, 0.0), 1.0)  # 截断到[0, 1]
        
        # 生成原因说明
        reasons = []
        if retrieval_score > 0.8:
            reasons.append("检索相关性高")
        elif retrieval_score < 0.5:
            reasons.append("检索相关性低，可能影响答案准确性")
        if self_consistency_score > 0.8:
            reasons.append("答案自洽性强")
        elif self_consistency_score < 0.5:
            reasons.append("答案存在不一致")
            
        super().__init__(
            score=score,
            retrieval_score=retrieval_score,
            self_consistency_score=self_consistency_score,
            reasons=reasons,
            **kwargs
        )

class Citation(BaseModel):
    """引用来源"""
    chunk_id: str
    page: int
    excerpt: str = Field(..., description="原文摘录，限制100字以内")
    score: float = Field(default=0.0, description="该引用的相关度")

class SubQuestion(BaseModel):
    """子问题"""
    id: int = Field(..., description="子问题索引，从0开始")
    text: str = Field(..., description="子问题文本")
    expected_chunk_type: str = Field(default="text", description="预期检索的chunk类型")
    depends_on: list[int] = Field(default_factory=list, description="依赖的子问题索引列表，空列表表示无依赖")

class ReasoningStep(BaseModel):
    """推理步骤"""
    sub_question: SubQuestion
    retrieved_chunks: list[Citation] = Field(default_factory=list)
    partial_answer: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    executed: bool = Field(default=False, description="是否已执行")

class ReasoningChain(BaseModel):
    """推理链"""
    question: str
    steps: list[ReasoningStep] = Field(default_factory=list)
    final_answer: str = ""
    terminated_reason: Optional[str] = None  # "max_hops" / "confidence_threshold" / "completed"

class Answer(BaseModel):
    """完整回答"""
    answer: str
    confidence: ConfidenceScore
    citations: list[Citation] = Field(default_factory=list)
    reasoning_chain: ReasoningChain
    
class QueryRequest(BaseModel):
    """查询请求"""
    question: str = Field(..., min_length=1, max_length=2000)
    doc_ids: list[str] = Field(..., min_length=1, description="要查询的文档ID列表")
    max_hops: int = Field(default=2, ge=1, le=3, description="最大跳数，默认2跳，最大3跳")
    as_of: Optional[datetime] = Field(default=None, description="时间旅行查询时间点")

class QueryResponse(BaseModel):
    """查询响应"""
    answer: str
    confidence: ConfidenceScore
    citations: list[Citation]
    reasoning_chain: ReasoningChain
```

### 1.5 Error Response结构

```python
# models/error.py

from typing import Optional, Any
from pydantic import BaseModel

class ErrorDetail(BaseModel):
    """错误详情"""
    code: str = Field(..., description="错误码，如DOCUMENT_NOT_FOUND")
    message: str = Field(..., description="人类可读的错误消息")
    details: Optional[Any] = Field(default=None, description="额外错误详情")

class ErrorResponse(BaseModel):
    """统一错误响应格式"""
    error: ErrorDetail

# 预定义错误码
class ErrorCodes:
    DOCUMENT_NOT_FOUND = "DOCUMENT_NOT_FOUND"
    DOCUMENT_CONFLICT = "DOCUMENT_CONFLICT"
    INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    PARSE_FAILED = "PARSE_FAILED"
    INDEX_FAILED = "INDEX_FAILED"
    QUERY_FAILED = "QUERY_FAILED"
    VERSION_NOT_FOUND = "VERSION_NOT_FOUND"
    INVALID_PARAMETER = "INVALID_PARAMETER"
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
```

---

## 二、Chunk粒度与解析策略

### 2.1 Chunk粒度策略

```python
# config.py

CHUNK_STRATEGY = {
    "text": {
        "mode": "by_paragraph",      # 按段落切分，保持语义完整
        "max_tokens": 512,           # 最大token数
        "overlap_tokens": 50,        # 相邻chunk重叠token数
        "min_tokens": 50             # 太小则合并到上一个chunk
    },
    "table": {
        "mode": "by_table",          # 一个表格一个chunk
        "preserve_header": True,      # 保留表头关系
        "handle_spanning": "merge"    # 跨页表格合并为一个chunk
    },
    "chart": {
        "mode": "by_chart"            # 一个图表一个chunk
    }
}

# 表格跨页检测策略
TABLE_SPANNING_CONFIG = {
    "page_gap_threshold": 0.15,  # 表格距页面底部<15%认为可能跨页
    "merge_strategy": "same_table_id"  # 通过table_id判断是否同一表格
}

# Token计算
TOKEN_CONFIG = {
    "model": "cl100k_base",  # tiktoken编码
    "max_chunk_tokens": 512
}
```

### 2.2 section_path生成算法

```python
# core/parser/text_parser.py

def generate_section_path(page_elements: list[PageElement]) -> str:
    """根据页面元素生成section_path
    
    格式：1.1.3（章.节.小节）

    算法：
    1. 遍历页面元素，识别标题（字号>正文且加粗）
    2. 根据缩进级别确定层级
    3. 构建路径
    """
    section_path = ""
    heading_stack = []
    
    for elem in page_elements:
        if elem.is_heading:
            level = elem.heading_level  # 1-6
            # 更新栈：保持同级别的标题，弹出更深级别的
            while len(heading_stack) >= level:
                heading_stack.pop()
            heading_stack.append(elem.text[:20])  # 截断20字
            
            # 生成路径字符串
            path_parts = [str(i+1) for i in range(len(heading_stack))]
            section_path = ".".join(path_parts)
    
    return section_path
```

### 2.3 table_id和chart_id生成策略

```python
# core/parser/table_parser.py

def generate_table_id(doc_id: str, table_index: int) -> str:
    """生成表格ID
    
    格式：{doc_id}_table_{table_index}
    table_index：文档内表格序号，从0开始
    """
    return f"{doc_id}_table_{table_index}"

def generate_chart_id(doc_id: str, chart_index: int) -> str:
    """生成图表ID
    
    格式：{doc_id}_chart_{chart_index}
    chart_index：文档内图表序号，从0开始
    """
    return f"{doc_id}_chart_{chart_index}"
```

### 2.4 token计算

```python
# utils/text.py

import tiktoken

def count_tokens(text: str, model: str = "cl100k_base") -> int:
    """计算文本token数"""
    encoding = tiktoken.get_encoding(model)
    return len(encoding.encode(text))

def split_by_tokens(text: str, max_tokens: int, overlap_tokens: int = 0) -> list[str]:
    """按token数分割文本
    
    用于处理超长chunk：
    1. 按段落分割
    2. 如果段落超过max_tokens，继续按句子分割
    3. 相邻chunk重叠overlap_tokens
    """
    encoding = tiktoken.get_encoding("cl100k_base")
    tokens = encoding.encode(text)
    
    if len(tokens) <= max_tokens:
        return [text]
    
    chunks = []
    start = 0
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        chunk_tokens = tokens[start:end]
        chunk_text = encoding.decode(chunk_tokens)
        chunks.append(chunk_text)
        
        # 下一个chunk从当前位置向前移动（重叠部分）
        start = end - overlap_tokens if overlap_tokens > 0 else end
    
    return chunks
```

### 2.5 Word文档表格提取

```python
# core/parser/table_parser.py

def extract_tables_from_docx(doc_path: str) -> list[TableChunk]:
    """从Word文档提取表格
    
    使用python-docx：
    1. 遍历document.tables
    2. 每行转为list[str]
    3. 第一行识别为表头
    4. 处理合并单元格（用空字符串填充）
    """
    from docx import Document
    
    tables = []
    doc = Document(doc_path)
    
    for idx, table in enumerate(doc.tables):
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(cells)
        
        if rows:
            header_row = rows[0]
            data_rows = rows[1:]
            
            table_chunk = TableChunk(
                chunk_id=generate_table_id(doc_id, idx),
                doc_id=doc_id,
                content="",
                metadata=TableChunkMetadata(...),
                header_row=header_row,
                data_rows=data_rows
            )
            tables.append(table_chunk)
    
    return tables
```

### 2.6 PDF图表提取

```python
# core/parser/chart_parser.py

def extract_images_from_pdf(pdf_path: str, doc_id: str) -> list[dict]:
    """从PDF提取图像
    
    使用PyMuPDF (fitz)：
    1. 遍历每页
    2. 获取页面上所有图像
    3. 提取图像块（block）信息
    4. 判断是否为图表（非照片/截图）
    
    判断逻辑：
    - 图表通常有特定宽高比（如4:3, 16:9）
    - 图表通常是矢量图转换的位图，有规则边缘
    - 照片更可能是不规则尺寸
    """
    import fitz  # PyMuPDF
    
    images = []
    doc = fitz.open(pdf_path)
    
    for page_num, page in enumerate(doc):
        image_list = page.get_images(full=True)
        for img_index, img in enumerate(image_list):
            xref = img[0]
            base_image = doc.extract_image(xref)
            
            # 判断是否为图表
            if is_chart_image(base_image):
                images.append({
                    "page": page_num + 1,
                    "xref": xref,
                    "image_bytes": base_image["image"],
                    "ext": base_image["ext"],
                    "width": base_image["width"],
                    "height": base_image["height"],
                    "image_path": save_chart_image(doc_id, page_num, img_index, base_image)
                })
    
    return images

def is_chart_image(image_data: dict) -> bool:
    """判断是否为图表图像（非照片）
    
    启发式规则：
    - 宽高比：常见图表比例(4:3, 16:9, 1:1)更可能是图表
    - 图像尺寸：太小(<100px)或太大(>4000px)不太可能是图表
    - 文件类型：PNG/SVG更可能是图表，JPEG更可能是照片
    """
    width = image_data.get("width", 0)
    height = image_data.get("height", 0)
    ext = image_data.get("ext", "")
    
    # 尺寸检查
    if width < 100 or height < 100:
        return False
    if width > 4000 or height > 4000:
        return False
    
    # 宽高比检查
    ratio = width / height if height > 0 else 0
    common_ratios = [4/3, 16/9, 1/1, 3/4, 9/16]
    for r in common_ratios:
        if abs(ratio - r) < 0.1:
            return True
    
    return False
```

---

## 三、多跳推理层详细设计

### 3.1 拓扑排序算法

```python
# core/reasoner/executor.py

from collections import deque, defaultdict

def topological_sort(sub_questions: list[SubQuestion]) -> list[SubQuestion]:
    """拓扑排序（ Kahn算法）
    
    输入：子问题列表（含depends_on依赖关系）
    输出：按依赖顺序排好的子问题列表
    
    循环依赖处理：
    - 检测到循环依赖时，打破其中一个依赖边
    - 策略：移除最后一个依赖关系（按插入顺序）
    
    返回：排好序的SubQuestion列表
    """
    # 构建依赖图
    in_degree = {sq.id: 0 for sq in sub_questions}
    graph = defaultdict(list)
    
    for sq in sub_questions:
        for dep_id in sq.depends_on:
            if dep_id in in_degree:
                graph[dep_id].append(sq.id)
                in_degree[sq.id] += 1
    
    # 检测循环依赖
    for sq in sub_questions:
        if _has_cycle(sq.id, graph, set()):
            # 打破循环：移除最后一个依赖
            if sq.depends_on:
                sq.depends_on.pop()
    
    # Kahn算法
    queue = deque([id for id, deg in in_degree.items() if deg == 0])
    sorted_ids = []
    
    while queue:
        node = queue.popleft()
        sorted_ids.append(node)
        for neighbor in graph[node]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
    
    # 构建返回结果
    id_to_sq = {sq.id: sq for sq in sub_questions}
    return [id_to_sq[id] for id in sorted_ids if id in id_to_sq]

def _has_cycle(node: int, graph: dict, visited: set) -> bool:
    """检测从node开始的循环"""
    if node in visited:
        return True
    visited.add(node)
    for neighbor in graph.get(node, []):
        if _has_cycle(neighbor, graph, visited):
            return True
    return False
```

### 3.2 并行执行策略

```python
# core/reasoner/executor.py

import asyncio

async def execute_parallel(
    steps: list[ReasoningStep],
    max_concurrency: int = 3
) -> list[ReasoningStep]:
    """并行执行无依赖的子问题
    
    参数：
    - steps：推理步骤列表
    - max_concurrency：最大并发数（避免API过载）
    
    策略：
    1. 按依赖关系分组
    2. 同一组内无依赖的步骤并行执行
    3. 下一组等待上一组全部完成
    """
    semaphore = asyncio.Semaphore(max_concurrency)
    
    async def execute_with_semaphore(step: ReasoningStep) -> ReasoningStep:
        async with semaphore:
            return await execute_step(step)
    
    # 按层级分组执行
    groups = _group_by_level(steps)
    results = []
    
    for group in groups:
        group_tasks = [execute_with_semaphore(step) for step in group]
        group_results = await asyncio.gather(*group_tasks, return_exceptions=True)
        
        for i, result in enumerate(group_results):
            if isinstance(result, Exception):
                group[i].executed = False
                group[i].partial_answer = f"Error: {str(result)}"
            results.append(group[i])
    
    return results

def _group_by_level(steps: list[ReasoningStep]) -> list[list[ReasoningStep]]:
    """按层级分组，无依赖的步骤在同一组"""
    levels = []
    remaining = steps.copy()
    
    while remaining:
        ready = []
        not_ready = []
        
        for step in remaining:
            deps_done = all(
                steps[dep_id].executed 
                for dep_id in step.sub_question.depends_on
            )
            if deps_done:
                ready.append(step)
            else:
                not_ready.append(step)
        
        if not ready:
            ready = [remaining[0]]
            not_ready = remaining[1:]
        
        levels.append(ready)
        remaining = not_ready
    
    return levels
```

### 3.3 Context传递方式

```python
# core/reasoner/executor.py

def build_context_for_step(
    current_sq: SubQuestion,
    previous_steps: list[ReasoningStep]
) -> str:
    """构建传递给当前步骤的context
    
    格式：
    【上下文】
    之前的子问题及答案：
    - 子问题1的答案：xxx
    - 子问题2的答案：xxx
    
    当前问题：{current_sq.text}
    """
    if not previous_steps:
        return current_sq.text
    
    context_parts = ["【上下文】", "之前的子问题及答案："]
    
    for step in previous_steps:
        if step.executed and step.partial_answer:
            context_parts.append(
                f"- {step.sub_question.text}：{step.partial_answer}"
            )
    
    context_parts.append(f"\n当前问题：{current_sq.text}")
    
    context = "\n".join(context_parts)
    
    # 截断避免过长（保留最近3个步骤，最多1000字）
    if len(context) > 1000:
        context = context[:1000] + "..."
    
    return context
```

### 3.4 置信度计算公式

```python
# core/evaluator/confidence.py

def calculate_confidence(
    retrieval_scores: list[float],
    self_consistency_score: float,
    reasoning_depth: int,
    max_hops: int = 2
) -> ConfidenceScore:
    """计算综合置信度
    
    公式：
    confidence = 0.6 * retrieval_score + 0.4 * self_consistency_score
    
    其中：
    - retrieval_score = mean(top-5 similarity scores)
    - self_consistency_score = 多跳答案之间的一致性
    
    调整因子：
    - 跳数越多，penalty = 1 - (reasoning_depth / (max_hops + 1))
    - retrieval_score *= (1 - 0.1 * (reasoning_depth - 1))
    """
    # 检索相关性：取top-5的平均
    sorted_scores = sorted(retrieval_scores, reverse=True)
    top5 = sorted_scores[:5] if sorted_scores else []
    retrieval_score = sum(top5) / len(top5) if top5 else 0.0
    
    # 跳数惩罚
    hop_penalty = 1.0 - (reasoning_depth / (max_hops + 1)) * 0.1
    retrieval_score *= hop_penalty
    
    # 综合得分
    confidence = 0.6 * retrieval_score + 0.4 * self_consistency_score
    confidence = min(max(confidence, 0.0), 1.0)
    
    # 生成原因说明
    reasons = []
    if retrieval_score > 0.8:
        reasons.append("检索相关性高")
    elif retrieval_score < 0.5:
        reasons.append("检索相关性低，可能影响答案准确性")
    if self_consistency_score > 0.8:
        reasons.append("答案自洽性强")
    elif self_consistency_score < 0.5:
        reasons.append("答案存在不一致")
    if reasoning_depth > 1:
        reasons.append(f"多跳推理（{reasoning_depth}跳）")
    
    return ConfidenceScore(
        score=confidence,
        retrieval_score=retrieval_score,
        self_consistency_score=self_consistency_score,
        reasons=reasons
    )

def calculate_self_consistency(
    reasoning_steps: list[ReasoningStep]
) -> float:
    """计算答案自洽性
    
    多个子问题的答案之间是否一致
    简化版：检查答案中是否有矛盾关键词
    """
    if len(reasoning_steps) < 2:
        return 1.0
    
    answers = [step.partial_answer for step in reasoning_steps if step.partial_answer]
    
    # 简化：检查答案长度一致性
    avg_len = sum(len(a) for a in answers) / len(answers)
    len_variance = sum((len(a) - avg_len) ** 2 for a in answers) / len(answers)
    
    # 方差越小一致性越高
    consistency = 1.0 / (1.0 + len_variance / 1000)
    
    return min(max(consistency, 0.0), 1.0)
```

### 3.5 终止条件

```python
# core/reasoner/executor.py

MAX_HOPS = 2           # 默认2跳
MAX_HOPS_LIMIT = 3      # 最大3跳（扩展）
CONFIDENCE_THRESHOLD = 0.8

def should_terminate(
    reasoning_steps: list[ReasoningStep],
    reason: str = ""
) -> tuple[bool, str]:
    """判断是否终止推理
    
    逻辑：OR逻辑，满足任一条件即终止
    1. 达到最大跳数（len(steps) >= MAX_HOPS）
    2. 所有已执行步骤的置信度都 > CONFIDENCE_THRESHOLD
    
    返回：(是否终止, 终止原因)
    """
    # 条件1：达到最大跳数
    if len(reasoning_steps) >= MAX_HOPS:
        return True, "max_hops"
    
    # 条件2：所有置信度高于阈值
    if reasoning_steps:
        all_confident = all(
            step.confidence >= CONFIDENCE_THRESHOLD
            for step in reasoning_steps
            if step.executed
        )
        if all_confident and len(reasoning_steps) >= 1:
            return True, "confidence_threshold"
    
    return False, reason
```

---

## 四、增量索引层详细设计

### 4.1 指纹算法

```python
# core/indexer/fingerprint.py

import hashlib
from dataclasses import dataclass

@dataclass
class FingerprintResult:
    content_hash: str  # MD5(文档全文)
    length: int        # 文档长度
    key_hash: str      # MD5(前5个chunk内容拼接)
    fingerprint: str   # 最终指纹

def compute_fingerprint(doc: MultiModalDocument) -> FingerprintResult:
    """计算文档指纹
    
    算法：
    1. content_hash = MD5(doc.raw_content)
    2. length = len(doc.raw_content)
    3. key_hash = MD5(拼接前5个chunk的内容，用|分隔）
    4. fingerprint = MD5(f"{content_hash}|{length}|{key_hash}")
    
    说明：
    - 使用MD5而非SimHash，因为增量场景下需要精确检测变化
    - SimHash用于文档相似度（判断是否需要做增量更新）
    - key_hash取前5个chunk是为了快速检测内容结构性变化
    """
    raw_content = doc.raw_content.decode('utf-8', errors='ignore')
    
    # 1. 内容hash
    content_hash = hashlib.md5(raw_content.encode('utf-8')).hexdigest()
    
    # 2. 长度
    length = len(raw_content)
    
    # 3. 关键段落hash（前5个chunk）
    key_chunks = doc.all_chunks[:5]
    key_content = "|".join(chunk.content[:200] for chunk in key_chunks)
    key_hash = hashlib.md5(key_content.encode('utf-8')).hexdigest()
    
    # 4. 最终指纹
    fingerprint_input = f"{content_hash}|{length}|{key_hash}"
    fingerprint = hashlib.md5(fingerprint_input.encode('utf-8')).hexdigest()
    
    return FingerprintResult(
        content_hash=content_hash,
        length=length,
        key_hash=key_hash,
        fingerprint=fingerprint
    )

def compute_similarity(fp1: str, fp2: str) -> float:
    """计算两个指纹的相似度（SimHash距离）
    
    用于判断文档是否需要做增量更新
    返回：相似度 0-1，1表示完全相同
    """
    if fp1 == fp2:
        return 1.0
    
    # 简化：比较前16位（hex）
    fp1_short = fp1[:16]
    fp2_short = fp2[:16]
    
    # 统计不同位数
    diff_count = sum(c1 != c2 for c1, c2 in zip(fp1_short, fp2_short))
    similarity = 1.0 - (diff_count / 16)
    
    return similarity
```

### 4.2 Diff算法

```python
# core/indexer/diff.py

class ChunkDiffCalculator:
    """Chunk级别Diff算法"""
    
    SIMILARITY_THRESHOLD = 0.9  # 相似度>0.9认为没变
    
    def compute_diff(
        old_chunks: list[Chunk],
        new_chunks: list[Chunk]
    ) -> DiffResult:
        """计算两个chunk列表的差异
        
        算法：
        1. 建立old_map和new_map（以chunk_id为key）
        2. 遍历new_map：
           - id不在old_map → added
           - content_hash不等 → updated
           - content_hash相等 → unchanged
        3. 遍历old_map：
           - id不在new_map → deleted
        """
        old_map = {c.chunk_id: c for c in old_chunks}
        new_map = {c.chunk_id: c for c in new_chunks}
        
        added = []
        updated = []
        unchanged = []
        
        for chunk_id, new_chunk in new_map.items():
            if chunk_id not in old_map:
                added.append(new_chunk)
            elif old_map[chunk_id].content_hash != new_chunk.content_hash:
                updated.append(new_chunk)
            else:
                unchanged.append(new_chunk)
        
        deleted = [
            chunk_id for chunk_id in old_map
            if chunk_id not in new_map
        ]
        
        return DiffResult(
            added=added,
            updated=updated,
            deleted=deleted,
            unchanged=unchanged
        )
```

### 4.3 增量更新原子性

```python
# core/indexer/incremental.py

class IncrementalIndexer:
    """增量索引（带原子性保证）"""
    
    def update_document(self, doc_id: str, new_doc: MultiModalDocument) -> dict:
        """增量更新文档
        
        处理流程（原子操作）：
        1. 获取当前版本信息（含version_number）
        2. 计算指纹和diff
        3. 开启事务
        4. 更新Qdrant（batch操作）
        5. 保存新版本到SQLite
        6. 提交事务（失败则回滚）
        """
        # 1. 获取当前状态
        current = self.get_document_info(doc_id)
        expected_version = current.version_number if current else 0
        
        # 2. 计算变更
        fingerprint = self.compute_fingerprint(new_doc)
        change_result = self.detect_change(doc_id, new_doc)
        
        if change_result.change_type == "unchanged":
            return {"message": "文档无变化", "changed_chunks": []}
        
        # 3. 开启事务
        tx_id = self.rollback_manager.begin_transaction(doc_id)
        
        try:
            # 4. 更新Qdrant（batch保证原子性）
            if change_result.diff:
                for chunk_id in change_result.diff.deleted:
                    self.qdrant_store.delete(chunk_id)
                    self.rollback_manager.log_operation(tx_id, {
                        "type": "delete",
                        "chunk_id": chunk_id
                    })
                
                chunks_to_upsert = [
                    *change_result.diff.added,
                    *change_result.diff.updated
                ]
                if chunks_to_upsert:
                    self.qdrant_store.batch_upsert(chunks_to_upsert)
                    for chunk in chunks_to_upsert:
                        self.rollback_manager.log_operation(tx_id, {
                            "type": "upsert",
                            "chunk_id": chunk.chunk_id,
                            "old_chunk": None
                        })
            
            # 5. 保存版本
            new_version = self.version_manager.add(
                doc_id=doc_id,
                fingerprint=fingerprint.fingerprint,
                chunks=new_doc.all_chunks,
                changed_chunks=change_result.diff.added + change_result.diff.updated if change_result.diff else []
            )
            
            # 6. 提交事务
            self.rollback_manager.commit(tx_id)
            
            return {
                "message": "增量更新完成",
                "version_number": new_version,
                "changed_chunks": [
                    c.chunk_id for c in (change_result.diff.added + change_result.diff.updated)
                ] if change_result.diff else []
            }
            
        except Exception as e:
            self.rollback_manager.rollback(tx_id)
            raise DocumentUpdateError(f"更新失败，已回滚：{str(e)}")
```

### 4.4 时间旅行查询

```python
# core/indexer/incremental.py

def query_as_of(
    query: str,
    timestamp: datetime,
    doc_ids: list[str]
) -> list[Chunk]:
    """时间旅行查询
    
    参数：
    - timestamp：查询时间点，ISO 8601格式，如"2024-01-01T00:00:00Z"
    - 时区：UTC
    
    算法：
    1. 获取timestamp时刻之前的最新版本
    2. 获取该版本的chunk列表
    3. 用Qdrant batch get获取chunks
    4. 执行检索
    """
    # 1. 获取timestamp前的版本
    versions = self.version_manager.get_versions_before(doc_ids, timestamp)
    if not versions:
        return []
    
    latest_version = versions[0]  # 已按时间倒序
    
    # 2. 获取该版本的chunks
    version_chunks = self.sqlite_store.get_chunks_at_version(
        latest_version.version_id
    )
    
    if not version_chunks:
        return []
    
    # 3. Qdrant检索
    return self.hybrid_retriever.search(
        query=query,
        doc_ids=doc_ids,
        chunk_ids=[c.chunk_id for c in version_chunks],
        top_k=10
    )
```

### 4.5 版本号生成策略

```python
# storage/sqlite_store.py

def get_next_version_number(doc_id: str) -> int:
    """获取下一个版本号（自增）
    
    SQL：
    SELECT MAX(version_number) FROM document_versions WHERE doc_id = ?
    """
    cursor.execute(
        "SELECT MAX(version_number) FROM document_versions WHERE doc_id = ?",
        (doc_id,)
    )
    result = cursor.fetchone()
    return (result[0] or 0) + 1

def create_version_record(doc_id: str, fingerprint: str, chunks: list[Chunk]) -> str:
    """创建版本记录
    
    版本ID格式：{doc_id}_v{version_number}
    """
    version_number = get_next_version_number(doc_id)
    version_id = f"{doc_id}_v{version_number}"
    
    cursor.execute("""
        INSERT INTO document_versions (version_id, doc_id, version_number, fingerprint, created_at, total_chunk_count)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        version_id,
        doc_id,
        version_number,
        fingerprint,
        datetime.now().isoformat(),
        len(chunks)
    ))
    
    return version_id
```

---

## 五、检索融合层详细设计

### 5.1 embedding模型配置

```python
# config.py

EMBEDDING_CONFIG = {
    "model": "text-embedding-3-small",  # OpenAI 1536维
    "batch_size": 100,  # 批量embedding大小
    "timeout": 60  # 超时秒数
}

QDRANT_CONFIG = {
    "collection": "docmind_chunks",
    "vector_size": 1536,  # 与embedding维度一致
    "distance": "Cosine",  # 余弦相似度
    "batch_size": 100
}
```

### 5.2 top_k和融合权重配置

```python
# core/retriever/fusion.py

RETRIEVAL_CONFIG = {
    "text": {"top_k": 20, "final_top_k": 10},
    "table": {"top_k": 10, "final_top_k": 5},
    "chart": {"top_k": 10, "final_top_k": 5}
}

FUSION_WEIGHTS = {
    "text": 0.5,
    "table": 0.3,
    "chart": 0.2
}

RRF_K = 60  # RRF公式参数

def reciprocal_rank_fusion(
    result_lists: dict[str, list[ScoredChunk]],
    weights: dict[str, float] = FUSION_WEIGHTS
) -> list[ScoredChunk]:
    """RRF融合打分
    
    公式：score = Σ weight[type] / (k + rank[type])
    
    说明：
    - 权重基于经验：文字内容最丰富所以权重最高
    - k=60是RRF的常用值
    - 可通过配置调整权重
    """
    fused_scores = {}
    
    for chunk_type, results in result_lists.items():
        weight = weights.get(chunk_type, 1.0)
        for rank, scored_chunk in enumerate(results, 1):
            score = weight / (RRF_K + rank)
            
            if scored_chunk.chunk_id in fused_scores:
                fused_scores[scored_chunk.chunk_id].score += score
            else:
                fused_scores[scored_chunk.chunk_id] = ScoredChunk(
                    chunk=scored_chunk.chunk,
                    score=score
                )
    
    return sorted(
        fused_scores.values(),
        key=lambda x: x.score,
        reverse=True
    )
```

---

## 六、图表解析层详细设计

### 6.1 Qwen-VL Prompt模板

```python
# core/parser/chart_parser.py

CHART_ANALYSIS_PROMPT = """你是一个专业的数据分析师。请仔细分析这张图表。

描述要求：
1. 图表类型（折线图/柱状图/饼图/散点图等）
2. 图表主题或标题
3. 主要数据趋势或结论
4. X轴和Y轴分别代表什么
5. 关键数据点或异常值（如有）
6. 任何值得注意的模式

请用简洁的语言描述，不超过300字。
"""

CHART_ANALYSIS_CONFIG = {
    "prompt": CHART_ANALYSIS_PROMPT,
    "temperature": 0.1,  # 低温度保证稳定性
    "max_tokens": 500,
    "timeout": 30,  # 秒
    "max_retries": 3,
    "retry_delay": 2  # 秒（指数退避）
}
```

### 6.2 chart_type识别

```python
# core/parser/chart_parser.py

def infer_chart_type(image_data: dict) -> str:
    """识别图表类型
    
    方法：
    1. 先用简单规则判断（图像宽高比、尺寸）
    2. 结合Qwen-VL的识别结果
    
    返回：line/bar/pie/scatter/other
    """
    width = image_data.get("width", 0)
    height = image_data.get("height", 0)
    ratio = width / height if height > 0 else 1
    
    if 0.8 <= ratio <= 1.2:
        return "pie"
    elif ratio > 1.5:
        return "bar"
    else:
        return "line"
```

---

## 七、存储层详细设计

### 7.1 SQLite表结构

```python
# storage/sqlite_store.py

SQLITE_SCHEMA = """
-- 文档主表
CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    current_version_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    is_deleted INTEGER DEFAULT 0,
    deleted_at TEXT
);

-- 文档版本表
CREATE TABLE IF NOT EXISTS document_versions (
    version_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    created_at TEXT NOT NULL,
    total_chunk_count INTEGER DEFAULT 0,
    changed_chunk_count INTEGER DEFAULT 0,
    FOREIGN KEY (doc_id) REFERENCES documents(doc_id)
);

-- Chunk版本表（每个chunk的版本历史）
CREATE TABLE IF NOT EXISTS chunk_versions (
    id TEXT PRIMARY KEY,
    chunk_id TEXT NOT NULL,
    version_id TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (version_id) REFERENCES document_versions(version_id)
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_versions_doc_id ON document_versions(doc_id);
CREATE INDEX IF NOT EXISTS idx_chunk_versions_version ON chunk_versions(version_id);
CREATE INDEX IF NOT EXISTS idx_chunk_versions_chunk_id ON chunk_versions(chunk_id);
CREATE INDEX IF NOT EXISTS idx_versions_created ON document_versions(created_at);
"""

def init_database():
    """初始化数据库"""
    cursor.executescript(SQLITE_SCHEMA)
```

### 7.2 Qdrant Collection配置

```python
# storage/qdrant_store.py

from qdrant_client.models import Distance, VectorParams, PayloadSchema

COLLECTION_SCHEMA = {
    "name": "docmind_chunks",
    "vectors": VectorParams(
        size=1536,  # embedding维度
        distance=Distance.COSINE  # 余弦相似度
    ),
    "payload_schema": {
        "chunk_id": PayloadSchema(keyword=True, integer=False),
        "doc_id": PayloadSchema(keyword=True, integer=False),
        "chunk_type": PayloadSchema(keyword=True, integer=False),
        "page_number": PayloadSchema(keyword=False, integer=True),
        "section_path": PayloadSchema(keyword=False, text=True),
        "token_count": PayloadSchema(keyword=False, integer=True)
    }
}
```

### 7.3 MinIO存储结构

```python
# storage/minio_store.py

from pathlib import Path
import shutil

CHART_STORAGE_TEMPLATE = "{data_dir}/charts/{doc_id}/{chunk_id}.{ext}"

class MinIOStore:
    """MinIO对象存储管理"""
    
    def __init__(
        self,
        endpoint: str = "minio:9000",
        access_key: str = "docmind",
        secret_key: str = "docmind123",
        bucket: str = "docmind",
        secure: bool = False
    ):
        self.client = Minio(
            endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure
        )
        self.bucket = bucket
        self._ensure_bucket()
    
    def _ensure_bucket(self):
        """确保bucket存在"""
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)
    
    def save_chart_image(
        self,
        doc_id: str,
        chunk_id: str,
        image_bytes: bytes,
        ext: str = "png"
    ) -> str:
        """保存图表图像
        
        存储路径：charts/{doc_id}/{chunk_id}.{ext}
        示例：charts/doc_001/doc_001_chart_0.png
        """
        object_name = f"charts/{doc_id}/{chunk_id}.{ext}"
        
        import io
        self.client.put_object(
            self.bucket,
            object_name,
            io.BytesIO(image_bytes),
            len(image_bytes),
            content_type=f"image/{ext}"
        )
        
        return object_name
    
    def get_chart_image(self, object_name: str) -> bytes:
        """读取图表图像"""
        response = self.client.get_object(self.bucket, object_name)
        return response.read()
    
    def delete_document_files(self, doc_id: str):
        """删除文档的所有文件"""
        prefix = f"charts/{doc_id}/"
        objects = self.client.list_objects(self.bucket, prefix=prefix, recursive=True)
        for obj in objects:
            self.client.remove_object(self.bucket, obj.object_name)
```

---

## 八、安全层详细设计

### 8.1 Rate Limit实现

```python
# utils/rate_limit.py

import time
from collections import defaultdict
from fastapi import HTTPException

RATE_LIMIT_CONFIG = {
    "upload": {"requests": 10, "period": 60},      # 10次/分钟
    "query": {"requests": 30, "period": 60},       # 30次/分钟
    "chart_analysis": {"requests": 5, "period": 60} # 5次/分钟（Qwen-VL成本高）
}

class RateLimiter:
    """基于内存的速率限制器"""
    
    def __init__(self):
        self.requests = defaultdict(list)
    
    def check(self, endpoint: str, identifier: str) -> bool:
        """检查是否超过限制"""
        config = RATE_LIMIT_CONFIG.get(endpoint, {"requests": 100, "period": 60})
        key = f"{endpoint}:{identifier}"
        now = time.time()
        period_start = now - config["period"]
        
        self.requests[key] = [
            t for t in self.requests[key] if t > period_start
        ]
        
        if len(self.requests[key]) >= config["requests"]:
            return False
        
        self.requests[key].append(now)
        return True
    
    def get_remaining(self, endpoint: str, identifier: str) -> int:
        """获取剩余请求数"""
        config = RATE_LIMIT_CONFIG.get(endpoint, {"requests": 100, "period": 60})
        key = f"{endpoint}:{identifier}"
        now = time.time()
        period_start = now - config["period"]
        
        recent = [t for t in self.requests[key] if t > period_start]
        return max(0, config["requests"] - len(recent))
```

### 8.2 SQL注入防护

```python
# storage/sqlite_store.py

def execute_query(sql: str, params: tuple):
    """安全的SQL执行（参数化查询）
    
    注意：所有SQL必须使用?占位符，禁止字符串拼接
    """
    cursor.execute(sql, params)

# 示例
cursor.execute(
    "SELECT * FROM documents WHERE doc_id = ? AND is_deleted = 0",
    (doc_id,)
)
```

### 8.3 文件上传安全校验

```python
# utils/security.py

ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.doc'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

def validate_file(file: UploadFile) -> UploadFile:
    """文件安全校验"""
    # 1. 文件扩展名校验
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise InvalidFileTypeError(f"Allowed: {ALLOWED_EXTENSIONS}")
    
    # 2. 文件大小校验
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)
    if size > MAX_FILE_SIZE:
        raise FileTooLargeError(f"Max size: {MAX_FILE_SIZE}")
    
    # 3. 文件名sanitization（防止路径穿越）
    safe_name = sanitize_filename(file.filename)
    file.filename = safe_name
    
    return file

def sanitize_filename(filename: str) -> str:
    """防止路径穿越攻击"""
    name = Path(filename).name
    name = re.sub(r'[^\w\s.-]', '_', name)
    return name
```

---

## 九、部署配置

### 9.1 依赖版本

```
# requirements.txt

# 核心框架
fastapi==0.110.0
uvicorn[standard]==0.27.1

# Web界面
react==18.2.0  # 前端

# 文档解析
pdfminer.six==20221105
pdfplumber==0.10.3
pymupdf==1.23.8
python-docx==1.1.0

# 向量数据库
qdrant-client==1.7.0

# LLM
openai==1.12.0
dashscope==1.14.0  # 阿里云百炼SDK

# 对象存储
minio==6.0.0

# 工具
python-multipart==0.0.9
aiofiles==23.2.1
pydantic==2.6.1
tiktoken==0.5.2
pytest==8.0.0
pytest-asyncio==0.23.4
```

### 9.2 Docker配置

```yaml
# docker-compose.yml

services:
  backend:
    build:
      context: .
      dockerfile: Dockerfile.backend
    ports:
      - "8000:8000"
    environment:
      - LLM_API_BASEURL=${LLM_API_BASEURL}
      - LLM_API_KEY=${LLM_API_KEY}
      - LLM_MODEL=${LLM_MODEL}
      - QWEN_API_KEY=${QWEN_API_KEY}
      - QWEN_API_BASEURL=${QWEN_API_BASEURL}
      - QDRANT_HOST=qdrant
      - QDRANT_PORT=6333
      - MINIO_ENDPOINT=minio:9000
      - MINIO_ACCESS_KEY=${MINIO_ACCESS_KEY}
      - MINIO_SECRET_KEY=${MINIO_SECRET_KEY}
      - MINIO_BUCKET=${MINIO_BUCKET}
    volumes:
      - ./data:/data
    depends_on:
      - qdrant
      - minio
    restart: unless-stopped

  frontend:
    build:
      context: ./react
      dockerfile: Dockerfile.frontend
    ports:
      - "3000:80"
    depends_on:
      - backend
    restart: unless-stopped

  qdrant:
    image: qdrant/qdrant:v1.7.0
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - qdrant_data:/qdrant/storage
    restart: unless-stopped

  minio:
    image: minio/minio:latest
    ports:
      - "9000:9000"
      - "9001:9001"
    environment:
      - MINIO_ROOT_USER=${MINIO_ACCESS_KEY:-docmind}
      - MINIO_ROOT_PASSWORD=${MINIO_SECRET_KEY:-docmind123}
    volumes:
      - minio_data:/data/minio
    command: server /data/minio --console-address ":9001"
    restart: unless-stopped

volumes:
  qdrant_data:
  minio_data:
```

### 9.3 日志配置

```python
# utils/logging.py

import logging
import sys

def setup_logging(level: str = "INFO"):
    """配置日志
    
    格式：%(asctime)s - %(name)s - %(levelname)s - %(message)s
    输出：stdout
    """
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)]
    )
    
    logging.getLogger("qdrant_client").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
```

---

## 十、性能基准

```python
# benchmarks/performance.py

PERFORMANCE_TARGETS = {
    "parse_100page_pdf": 30,      # 100页PDF解析<30秒
    "index_1000_chunks": 10,      # 1000个chunk索引<10秒
    "search_10_docs": 1,          # 10个文档检索<1秒
    "query_response": 5,           # 问答响应<5秒
}
```

---

## 十一、版本保留策略

```python
# config.py

VERSION_RETENTION = {
    "max_versions_per_chunk": 10,    # 每个chunk最多保留10个版本
    "keep_last_n_days": 30,         # 只保留最近30天的版本
    "snapshot_interval": 7,          # 每7天打一个快照
    "cleanup_batch_size": 100       # 每次清理批量大小
}
```

---

## 十二、API版本控制

```python
# main.py

from fastapi import APIRouter

api_v1 = APIRouter(prefix="/api/v1")

api_v1.include_router(document.router, prefix="/documents", tags=["documents"])
api_v1.include_router(query.router, prefix="/query", tags=["query"])
api_v1.include_router(admin.router, prefix="/admin", tags=["admin"])
api_v1.include_router(health.router, prefix="/health", tags=["health"])

app.include_router(api_v1)
```

### 12.1 分页响应格式

```python
# utils/pagination.py

from typing import Generic, TypeVar, Optional
from pydantic import BaseModel

T = TypeVar("T")

class PaginatedResponse(BaseModel, Generic[T]):
    """统一分页响应格式"""
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
    
    @classmethod
    def create(
        cls,
        items: list[T],
        total: int,
        page: int,
        page_size: int
    ) -> "PaginatedResponse[T]":
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
```

---

## 十三、关键配置汇总

```python
# 核心常量

# 多跳推理
MAX_HOPS = 2
MAX_HOPS_LIMIT = 3
CONFIDENCE_THRESHOLD = 0.8

# RRF融合
RRF_K = 60
FUSION_WEIGHTS = {
    "text": 0.5,
    "table": 0.3,
    "chart": 0.2
}

# 检索配置
RETRIEVAL_CONFIG = {
    "text": {"top_k": 20, "final_top_k": 10},
    "table": {"top_k": 10, "final_top_k": 5},
    "chart": {"top_k": 10, "final_top_k": 5}
}

# Chunk配置
CHUNK_STRATEGY = {
    "text": {"mode": "by_paragraph", "max_tokens": 512, "overlap_tokens": 50},
    "table": {"mode": "by_table", "preserve_header": True, "handle_spanning": "merge"},
    "chart": {"mode": "by_chart"}
}

# embedding
EMBEDDING_CONFIG = {
    "model": "text-embedding-3-small",
    "dimension": 1536,
    "batch_size": 100
}

# Qdrant
QDRANT_CONFIG = {
    "collection": "docmind_chunks",
    "vector_size": 1536,
    "distance": "Cosine"
}

# 版本保留
VERSION_RETENTION = {
    "max_versions_per_chunk": 10,
    "keep_last_n_days": 30,
    "snapshot_interval": 7
}

# 速率限制
RATE_LIMIT_CONFIG = {
    "upload": {"requests": 10, "period": 60},
    "query": {"requests": 30, "period": 60},
    "chart_analysis": {"requests": 5, "period": 60}
}

# 文件限制
ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.doc'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
```

---

## 十四、测试结构

```python
# tests/test_chunk.py

def test_chunk_id_generation():
    """测试chunk_id生成"""
    assert generate_chunk_id("doc_001", ChunkType.TEXT, 0) == "doc_001_text_0"
    assert generate_chunk_id("doc_001", ChunkType.TABLE, 0) == "doc_001_table_0"

def test_content_hash():
    """测试content_hash计算"""
    hash1 = Chunk.compute_content_hash("hello")
    hash2 = Chunk.compute_content_hash("hello")
    hash3 = Chunk.compute_content_hash("world")
    
    assert hash1 == hash2
    assert hash1 != hash3

# tests/test_fingerprint.py

def test_fingerprint():
    """测试指纹计算"""
    # ...
```

---

## 十五、各阶段详细任务

### Phase 1：多模态文档解析（Week 1-2）

| Day | 任务 | 交付物 |
|-----|------|--------|
| 1-2 | 项目初始化、config、数据模型 | 目录结构、config.py |
| 3-4 | 文字解析（section_path算法、token计算） | text_parser.py |
| 5-7 | 表格解析（table_id、跨页合并、Word支持） | table_parser.py |
| 8-10 | 图表解析（PyMuPDF提取、Qwen-VL Prompt、降级策略） | chart_parser.py |
| 11-12 | 图表chunk生成、MinIO存储 | minio_store.py |
| 13-14 | Phase 1集成测试、文档列表API（含分页） | 完整解析流程 |

### Phase 2：增量索引（Week 3-4）

| Day | 任务 | 交付物 |
|-----|------|--------|
| 15-17 | 指纹计算（完整算法）、SQLite表结构 | fingerprint.py、sqlite_store.py |
| 18-20 | 版本管理（版本号自增、版本清理策略） | version_mgr.py |
| 21-22 | Diff算法（完整算法） | diff.py |
| 23-24 | 增量索引核心（原子性、事务回滚） | incremental.py |
| 25-26 | 并发控制（乐观锁） | incremental.py |
| 27-28 | 时间旅行查询（时间格式） | query_as_of |
| 29-30 | Phase 2集成测试 | 完整增量流程 |

### Phase 3：多跳推理（Week 5-6）

| Day | 任务 | 交付物 |
|-----|------|--------|
| 31-33 | 推理类型（完整定义SubQuestion/ReasoningStep） | reasoner/types.py |
| 34-36 | 问题分解+LLM输出解析（重试+fallback） | decomposer.py、parser.py |
| 37-39 | 迭代执行（拓扑排序、并行执行、context传递） | executor.py |
| 40-42 | 置信度计算（完整公式） | confidence.py |
| 43-44 | 多跳+检索融合打通、embedding配置 | fusion.py |
| 45-47 | 端到端测试 | 完整Pipeline |
| 48-49 | 优化打磨 | 代码完善 |
| 50 | Phase 3交付 | 完整多跳流程 |

### Phase 4：前端React+后端部署（Week 7-8）

| Day | 任务 | 交付物 |
|-----|------|--------|
| 51-53 | React项目初始化、Vite配置、Ant Design集成 | react/ |
| 54-56 | 文档上传+列表页面 | 前端页面 |
| 57-59 | 问答界面+引用展示+多跳过程折叠 | 前端页面 |
| 60-62 | 图表查看+版本对比页面 | 前端页面 |
| 63-64 | 置信度展示+历史记录页面 | 前端页面 |
| 65-66 | 后端API对接+Docker配置+README | 部署配置 |
| 67-68 | 端到端测试+bug修复 | 最终验证 |
| 69-72 | Phase 4交付 | 完整系统 |

---

*文档版本：v2.0*
*创建时间：2026-04-20*
*上次更新：2026-04-21*
