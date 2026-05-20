"""
DocMind 图表检索器
"""
from typing import Optional

from models.chunk import Chunk, ChunkType, ScoredChunk
from storage.qdrant_store import QdrantStore
from utils.logging import get_logger

logger = get_logger(__name__)


class ChartRetriever:
    """图表检索器

    专门负责图表类型chunk的检索
    """

    def __init__(self, qdrant_store: QdrantStore):
        self.qdrant_store = qdrant_store

    def search(
        self,
        query: str,
        doc_ids: list[str] = None,
        chart_type: str = None,
        top_k: int = 10
    ) -> list[ScoredChunk]:
        """图表检索

        图表检索的特点：
        1. 图表内容是图像+LLM描述
        2. 检索时匹配LLM生成的描述文本
        3. 需要返回图像路径用于展示

        Args:
            query: 查询文本
            doc_ids: 限定文档ID列表
            chart_type: 限定图表类型（line/bar/pie/scatter）
            top_k: 返回数量

        Returns:
            ScoredChunk列表（ChartChunk）
        """
        results = self.qdrant_store.search(
            query=query,
            doc_ids=doc_ids,
            chunk_type="chart",
            top_k=top_k
        )

        scored_chunks = []
        for i, result in enumerate(results):
            payload = result.get("payload", {})
            chunk_id = result.get("chunk_id", "")

            from models.chunk import ChartChunk, ChartChunkMetadata

            metadata_dict = payload.get("metadata", {})
            metadata = ChartChunkMetadata(
                page_number=metadata_dict.get("page_number", 1),
                section_path=metadata_dict.get("section_path", ""),
                chart_id=metadata_dict.get("chart_id", ""),
                raw_image_path=metadata_dict.get("raw_image_path", ""),
                chart_type=metadata_dict.get("chart_type"),
                llm_description=metadata_dict.get("llm_description", "")
            )

            chunk = ChartChunk(
                chunk_id=chunk_id,
                doc_id=payload.get("doc_id", ""),
                content=payload.get("content", ""),
                metadata=metadata,
                content_hash=payload.get("content_hash", ""),
                token_count=payload.get("token_count", 0)
            )

            # 可选：按图表类型过滤
            if chart_type and metadata.chart_type != chart_type:
                continue

            scored_chunks.append(ScoredChunk(
                chunk=chunk,
                score=result.get("score", 0.0),
                rank=i + 1
            ))

        return scored_chunks

    def search_by_type(
        self,
        chart_type: str,
        doc_ids: list[str] = None,
        top_k: int = 5
    ) -> list[ScoredChunk]:
        """按图表类型检索

        检索特定类型的图表（如所有饼图）
        """
        return self.search("", doc_ids, chart_type, top_k)