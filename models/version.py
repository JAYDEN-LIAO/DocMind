"""
DocMind Version数据模型
"""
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
    added: list = Field(default_factory=list, description="新增的chunks")
    updated: list = Field(default_factory=list, description="更新的chunks（含新content_hash）")
    deleted: list[str] = Field(default_factory=list, description="删除的chunk_id列表")
    unchanged: list = Field(default_factory=list, description="未变化的chunks")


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