"""
DocMind 管理API
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from services.rag_service import RAGService
from storage.sqlite_store import SQLiteStore
from storage.qdrant_store import QdrantStore
from storage.minio_store import MinIOStore
from utils.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

_rag_service = None


def get_rag_service() -> RAGService:
    global _rag_service
    if _rag_service is None:
        sqlite_store = SQLiteStore()
        qdrant_store = QdrantStore()
        minio_store = MinIOStore()
        _rag_service = RAGService(sqlite_store, qdrant_store, minio_store)
    return _rag_service


class VersionResponse(BaseModel):
    version_id: str
    doc_id: str
    version_number: int
    fingerprint: str
    created_at: str
    total_chunk_count: int
    changed_chunk_count: int


class VersionListResponse(BaseModel):
    items: list[VersionResponse]
    total: int


class DiffResponse(BaseModel):
    added: list
    updated: list
    deleted: list[str]
    unchanged: list


@router.get("/admin/versions/{doc_id}", response_model=VersionListResponse)
def get_version_history(doc_id: str, limit: int = Query(default=10, le=100)):
    """获取文档版本历史

    Args:
        doc_id: 文档ID
        limit: 返回数量限制，默认10，最多100

    Returns:
        VersionListResponse: 版本列表
    """
    try:
        service = get_rag_service()
        versions = service.get_version_history(doc_id, limit)

        return VersionListResponse(
            items=[
                VersionResponse(
                    version_id=v["version_id"],
                    doc_id=v["doc_id"],
                    version_number=v["version_number"],
                    fingerprint=v["fingerprint"],
                    created_at=str(v["created_at"]) if isinstance(v["created_at"], datetime) else v["created_at"],
                    total_chunk_count=v["total_chunk_count"],
                    changed_chunk_count=v["changed_chunk_count"]
                )
                for v in versions
            ],
            total=len(versions)
        )

    except Exception as e:
        logger.error(f"Failed to get version history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/admin/versions/{doc_id}/compare", response_model=DiffResponse)
def compare_versions(
    doc_id: str,
    from_version: int = Query(..., description="起始版本号"),
    to_version: int = Query(..., description="结束版本号")
):
    """版本对比

    Args:
        doc_id: 文档ID
        from_version: 起始版本号
        to_version: 结束版本号

    Returns:
        DiffResponse: 版本差异
    """
    try:
        from core.indexer.version_mgr import VersionManager

        sqlite_store = SQLiteStore()
        version_mgr = VersionManager(sqlite_store)

        diff = version_mgr.get_version_diff(doc_id, from_version, to_version)

        return DiffResponse(
            added=diff.get("added", []),
            updated=diff.get("updated", []),
            deleted=diff.get("deleted", []),
            unchanged=diff.get("unchanged", [])
        )

    except Exception as e:
        logger.error(f"Failed to compare versions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/admin/versions/{doc_id}/rollback")
def rollback_version(doc_id: str, version: int):
    """回滚到指定版本

    Args:
        doc_id: 文档ID
        version: 要回滚到的版本号
    """
    # TODO: 实现版本回滚
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.get("/admin/stats")
def get_stats():
    """获取系统统计信息"""
    try:
        sqlite_store = SQLiteStore()
        conn = sqlite_store.get_connection()
        cursor = conn.cursor()

        # 统计文档数
        cursor.execute("SELECT COUNT(*) FROM documents WHERE is_deleted = 0")
        doc_count = cursor.fetchone()[0]

        # 统计版本数
        cursor.execute("SELECT COUNT(*) FROM document_versions")
        version_count = cursor.fetchone()[0]

        conn.close()

        return {
            "total_documents": doc_count,
            "total_versions": version_count,
            "qdrant_status": "connected"
        }

    except Exception as e:
        logger.error(f"Failed to get stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))