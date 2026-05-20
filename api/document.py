"""
DocMind 文档管理API
"""
import uuid
from datetime import datetime
from fastapi import APIRouter, UploadFile, HTTPException, Query
from pydantic import BaseModel

from models.query import QueryRequest
from services.rag_service import RAGService
from storage.sqlite_store import SQLiteStore
from storage.qdrant_store import QdrantStore
from storage.minio_store import MinIOStore
from utils.security import validate_file, InvalidFileTypeError, FileTooLargeError
from utils.pagination import PaginatedResponse
from utils.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

# 初始化服务（懒加载）
_rag_service = None


def get_rag_service() -> RAGService:
    global _rag_service
    if _rag_service is None:
        sqlite_store = SQLiteStore()
        qdrant_store = QdrantStore()
        minio_store = MinIOStore()
        _rag_service = RAGService(sqlite_store, qdrant_store, minio_store)
    return _rag_service


class DocumentResponse(BaseModel):
    doc_id: str
    name: str
    created_at: str
    updated_at: str
    chunk_count: int = 0


class DocumentListResponse(BaseModel):
    items: list
    total: int


@router.post("/documents/upload")
async def upload_document(file: UploadFile):
    """上传文档

    流程：
    1. 验证文件类型和大小
    2. 生成doc_id
    3. 读取文件内容
    4. 调用RAG服务索引
    """
    try:
        # 验证文件
        file = validate_file(file)

        # 生成doc_id
        doc_id = f"doc_{uuid.uuid4().hex[:12]}"

        # 读取内容
        content = await file.read()

        # 索引
        service = get_rag_service()
        result = await service.index_document(
            doc_id=doc_id,
            filename=file.filename,
            raw_content=content
        )

        return {
            "doc_id": doc_id,
            "name": file.filename,
            "message": "Document uploaded and indexed successfully",
            "chunks": result.get("total_chunks", 0)
        }

    except InvalidFileTypeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileTooLargeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to upload document: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("/documents", response_model=PaginatedResponse)
def list_documents(page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100)):
    """文档列表API

    Args:
        page: 页码，从1开始
        page_size: 每页数量，默认20，最大100

    Returns:
        PaginatedResponse: 分页文档列表
    """
    try:
        service = get_rag_service()
        result = service.list_documents(page, page_size)

        return PaginatedResponse.create(
            items=result["items"],
            total=result["total"],
            page=result["page"],
            page_size=result["page_size"]
        )

    except Exception as e:
        logger.error(f"Failed to list documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents/{doc_id}")
def get_document(doc_id: str):
    """获取单个文档"""
    try:
        service = get_rag_service()
        doc = service.get_document(doc_id)

        if not doc:
            raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")

        return doc

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    """删除文档（软删除）"""
    try:
        service = get_rag_service()
        result = service.delete_document(doc_id)
        return result

    except Exception as e:
        logger.error(f"Failed to delete document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/documents/{doc_id}/update")
async def update_document(doc_id: str, file: UploadFile):
    """增量更新文档

    如果文档未变化（fingerprint相同），跳过更新
    """
    try:
        # 验证文件
        file = validate_file(file)

        # 读取内容
        content = await file.read()

        # 更新
        service = get_rag_service()

        # 创建MultiModalDocument进行增量检测
        from core.parser.document_parser import DocumentParser
        parser = DocumentParser()
        multi_doc = parser.parse(doc_id, file.filename, content)

        result = service.indexer.update_document(doc_id, multi_doc)

        return {
            "doc_id": doc_id,
            "message": result.get("message", "Document updated"),
            "changed_chunks": result.get("changed_chunks", [])
        }

    except InvalidFileTypeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileTooLargeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to update document: {e}")
        raise HTTPException(status_code=500, detail=str(e))