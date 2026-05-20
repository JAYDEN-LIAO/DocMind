"""
DocMind Document数据模型
"""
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
    chunks: list = Field(default_factory=list, description="所有chunks")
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
    text_chunks: list = Field(default_factory=list)
    table_chunks: list = Field(default_factory=list)
    chart_chunks: list = Field(default_factory=list)
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)

    @property
    def all_chunks(self) -> list:
        """所有类型的chunks合并"""
        from .chunk import Chunk
        return [*self.text_chunks, *self.table_chunks, *self.chart_chunks]

    @property
    def chunk_count(self) -> int:
        return len(self.all_chunks)