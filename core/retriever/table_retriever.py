"""
DocMind 表格检索器
"""
from typing import Optional

from models.chunk import Chunk, ChunkType, ScoredChunk
from storage.qdrant_store import QdrantStore
from utils.logging import get_logger

logger = get_logger(__name__)


class TableRetriever:
    """表格检索器

    专门负责表格类型chunk的检索
    """

    def __init__(self, qdrant_store: QdrantStore):
        self.qdrant_store = qdrant_store

    def search(
        self,
        query: str,
        doc_ids: list[str] = None,
        top_k: int = 10
    ) -> list[ScoredChunk]:
        """表格检索

        表格检索的特点：
        1. 表格内容有结构化的header-data形式
        2. 检索时可能匹配表头或具体数据
        3. 需要保持表格结构信息用于展示

        Args:
            query: 查询文本
            doc_ids: 限定文档ID列表
            top_k: 返回数量

        Returns:
            ScoredChunk列表（TableChunk）
        """
        # 使用chunk_type过滤
        results = self.qdrant_store.search(
            query=query,
            doc_ids=doc_ids,
            chunk_type="table",
            top_k=top_k
        )

        scored_chunks = []
        for i, result in enumerate(results):
            payload = result.get("payload", {})
            chunk_id = result.get("chunk_id", "")

            from models.chunk import TableChunk, TableChunkMetadata

            metadata_dict = payload.get("metadata", {})
            metadata = TableChunkMetadata(
                page_number=metadata_dict.get("page_number", 1),
                section_path=metadata_dict.get("section_path", ""),
                table_id=metadata_dict.get("table_id", ""),
                row_count=metadata_dict.get("row_count", 0),
                column_count=metadata_dict.get("column_count", 0),
                has_merged_cells=metadata_dict.get("has_merged_cells", False)
            )

            chunk = TableChunk(
                chunk_id=chunk_id,
                doc_id=payload.get("doc_id", ""),
                content=payload.get("content", ""),
                metadata=metadata,
                content_hash=payload.get("content_hash", ""),
                token_count=payload.get("token_count", 0)
            )

            scored_chunks.append(ScoredChunk(
                chunk=chunk,
                score=result.get("score", 0.0),
                rank=i + 1
            ))

        return scored_chunks

    def search_by_header(
        self,
        header: str,
        doc_ids: list[str] = None,
        top_k: int = 5
    ) -> list[ScoredChunk]:
        """按表头检索

        专门检索匹配特定表头的表格
        """
        return self.search(header, doc_ids, top_k)