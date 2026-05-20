"""
DocMind 推理类型定义
"""
from typing import Optional, Literal
from pydantic import BaseModel, Field


class SubQuestion(BaseModel):
    """子问题"""
    id: int = Field(..., description="子问题索引，从0开始")
    text: str = Field(..., description="子问题文本")
    expected_chunk_type: Literal["text", "table", "chart", "any"] = Field(default="any", description="预期检索的chunk类型")
    depends_on: list[int] = Field(default_factory=list, description="依赖的子问题索引列表，空列表表示无依赖")


class ReasoningStep(BaseModel):
    """推理步骤"""
    sub_question: SubQuestion
    retrieved_chunks: list = Field(default_factory=list, description="检索到的chunks（Citation格式）")
    partial_answer: str = Field(default="", description="部分答案")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="该步骤置信度")
    executed: bool = Field(default=False, description="是否已执行")


class ReasoningChain(BaseModel):
    """推理链"""
    question: str = Field(..., description="原始问题")
    steps: list[ReasoningStep] = Field(default_factory=list, description="推理步骤列表")
    final_answer: str = Field(default="", description="最终答案")
    terminated_reason: Optional[str] = Field(default=None, description="终止原因：max_hops/confidence_threshold/completed")
    total_hops: int = Field(default=0, description="总跳数")


class DecomposedQuestion(BaseModel):
    """问题分解结果"""
    sub_questions: list[SubQuestion] = Field(default_factory=list, description="子问题列表")
    original_question: str = Field(..., description="原始问题")
    reasoning_needed: bool = Field(default=True, description="是否需要多跳推理")