"""
DocMind Query数据模型
"""
from typing import Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime


class ConfidenceScore(BaseModel):
    """置信度评分"""
    score: float = Field(..., ge=0.0, le=1.0, description="综合置信度，0-1")
    retrieval_score: float = Field(default=0.0, ge=0.0, le=1.0, description="检索相关性得分")
    self_consistency_score: float = Field(default=0.0, ge=0.0, le=1.0, description="答案自洽性得分")
    reasons: list[str] = Field(default_factory=list, description="置信度说明")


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