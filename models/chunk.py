"""
DocMind Chunk数据模型
"""
from enum import Enum
from typing import Optional, Any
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
        sep = "\n"
        return f"{header}{sep}{sep.join(rows)}"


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


class ScoredChunk(BaseModel):
    """带分数的Chunk"""
    chunk: Chunk
    score: float = 0.0
    rank: int = 0