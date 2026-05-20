"""
DocMind 问答API
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List

from models.query import QueryRequest, QueryResponse, ConfidenceScore, ReasoningChain
from services.rag_service import RAGService
from storage.sqlite_store import SQLiteStore
from storage.qdrant_store import QdrantStore
from storage.minio_store import MinIOStore
from utils.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

# 懒加载服务
_rag_service = None


def get_rag_service() -> RAGService:
    global _rag_service
    if _rag_service is None:
        sqlite_store = SQLiteStore()
        qdrant_store = QdrantStore()
        minio_store = MinIOStore()
        _rag_service = RAGService(sqlite_store, qdrant_store, minio_store)
    return _rag_service


class QueryRequestModel(BaseModel):
    question: str
    doc_ids: List[str]
    max_hops: int = 2
    as_of: Optional[datetime] = None


@router.post("/query", response_model=QueryResponse)
async def query(request: QueryRequestModel):
    """问答API

    Args:
        question: 问题文本
        doc_ids: 要查询的文档ID列表
        max_hops: 最大跳数，默认2跳，最大3跳
        as_of: 时间旅行查询时间点（可选）

    Returns:
        QueryResponse: 包含答案、置信度、引用、推理链
    """
    try:
        service = get_rag_service()

        query_request = QueryRequest(
            question=request.question,
            doc_ids=request.doc_ids,
            max_hops=request.max_hops,
            as_of=request.as_of
        )

        result = await service.query(query_request)

        return result

    except Exception as e:
        logger.error(f"Query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/query/simple")
async def simple_query(question: str, doc_ids: List[str]):
    """简单问答（单跳）

    不使用多跳推理，直接检索并返回结果
    """
    try:
        service = get_rag_service()
        result = await service.simple_query(question, doc_ids)
        return result

    except Exception as e:
        logger.error(f"Simple query failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))