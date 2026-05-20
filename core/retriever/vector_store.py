"""
DocMind 向量检索器
"""
from typing import Optional

from models.chunk import Chunk, ChunkType, ScoredChunk
from storage.qdrant_store import QdrantStore
from config import RETRIEVAL_CONFIG, EMBEDDING_CONFIG
from utils.logging import get_logger

logger = get_logger(__name__)


class VectorStore:
    """向量存储检索器

    负责基础的向量相似度检索
    """

    def __init__(self, qdrant_store: QdrantStore):
        self.qdrant_store = qdrant_store

    def search(
        self,
        query: str,
        doc_ids: list[str] = None,
        chunk_types: list[str] = None,
        top_k: int = 10
    ) -> list[ScoredChunk]:
        """向量检索

        Args:
            query: 查询文本
            doc_ids: 限定文档ID列表
            chunk_types: 限定chunk类型（text/table/chart）
            top_k: 返回数量

        Returns:
            ScoredChunk列表
        """
        if not chunk_types:
            chunk_types = ["text", "table", "chart"]

        results = []
        config = RETRIEVAL_CONFIG.get("text", {"top_k": 20, "final_top_k": 10})

        for chunk_type in chunk_types:
            # 获取每种类型的配置
            type_config = RETRIEVAL_CONFIG.get(chunk_type, {"top_k": 10, "final_top_k": 5})
            type_top_k = type_config.get("top_k", 10)

            # 执行检索
            search_results = self.qdrant_store.search(
                query=query,
                doc_ids=doc_ids,
                chunk_type=chunk_type,
                top_k=type_top_k
            )

            # 转换为ScoredChunk
            for i, result in enumerate(search_results):
                payload = result.get("payload", {})
                chunk = self._reconstruct_chunk(payload, result.get("chunk_id", ""))

                scored_chunk = ScoredChunk(
                    chunk=chunk,
                    score=result.get("score", 0.0),
                    rank=i + 1
                )
                results.append(scored_chunk)

        # 按分数排序
        results.sort(key=lambda x: x.score, reverse=True)

        return results[:top_k]

    def _reconstruct_chunk(self, payload: dict, chunk_id: str) -> Chunk:
        """从payload重建Chunk对象"""
        chunk_type_str = payload.get("chunk_type", "text")
        chunk_type = ChunkType(chunk_type_str)
        doc_id = payload.get("doc_id", "")

        if chunk_type == ChunkType.TEXT:
            from models.chunk import TextChunk, TextChunkMetadata
            metadata_dict = payload.get("metadata", {})
            metadata = TextChunkMetadata(
                page_number=metadata_dict.get("page_number", 1),
                section_path=metadata_dict.get("section_path", ""),
                font_size=metadata_dict.get("font_size"),
                is_heading=metadata_dict.get("is_heading", False),
                heading_level=metadata_dict.get("heading_level")
            )
            return TextChunk(
                chunk_id=chunk_id,
                doc_id=doc_id,
                content=payload.get("content", ""),
                metadata=metadata,
                content_hash=payload.get("content_hash", ""),
                token_count=payload.get("token_count", 0)
            )

        elif chunk_type == ChunkType.TABLE:
            from models.chunk import TableChunk, TableChunkMetadata
            metadata_dict = payload.get("metadata", {})
            metadata = TableChunkMetadata(
                page_number=metadata_dict.get("page_number", 1),
                table_id=metadata_dict.get("table_id", ""),
                row_count=metadata_dict.get("row_count", 0),
                column_count=metadata_dict.get("column_count", 0),
                has_merged_cells=metadata_dict.get("has_merged_cells", False)
            )
            return TableChunk(
                chunk_id=chunk_id,
                doc_id=doc_id,
                content=payload.get("content", ""),
                metadata=metadata,
                content_hash=payload.get("content_hash", ""),
                token_count=payload.get("token_count", 0)
            )

        else:  # CHART
            from models.chunk import ChartChunk, ChartChunkMetadata
            metadata_dict = payload.get("metadata", {})
            metadata = ChartChunkMetadata(
                page_number=metadata_dict.get("page_number", 1),
                chart_id=metadata_dict.get("chart_id", ""),
                raw_image_path=metadata_dict.get("raw_image_path", ""),
                chart_type=metadata_dict.get("chart_type"),
                llm_description=metadata_dict.get("llm_description", "")
            )
            return ChartChunk(
                chunk_id=chunk_id,
                doc_id=doc_id,
                content=payload.get("content", ""),
                metadata=metadata,
                content_hash=payload.get("content_hash", ""),
                token_count=payload.get("token_count", 0)
            )