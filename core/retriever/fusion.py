"""
DocMind 检索融合模块
"""
from typing import Dict, List

from models.chunk import Chunk, ScoredChunk, ChunkType
from core.retriever.vector_store import VectorStore
from core.retriever.table_retriever import TableRetriever
from core.retriever.chart_retriever import ChartRetriever
from config import RRF_K, FUSION_WEIGHTS, RETRIEVAL_CONFIG
from utils.logging import get_logger

logger = get_logger(__name__)


class FusionRetriever:
    """融合检索器

    整合文字、表格、图表三种检索器，使用RRF算法融合结果
    """

    def __init__(
        self,
        vector_store: VectorStore,
        table_retriever: TableRetriever,
        chart_retriever: ChartRetriever
    ):
        self.vector_store = vector_store
        self.table_retriever = table_retriever
        self.chart_retriever = chart_retriever

    def search(
        self,
        query: str,
        doc_ids: list[str] = None,
        top_k: int = 10
    ) -> list[ScoredChunk]:
        """混合检索+RRF融合

        Args:
            query: 查询文本
            doc_ids: 限定文档ID列表
            top_k: 返回数量

        Returns:
            融合后的ScoredChunk列表
        """
        # 并行执行三种检索
        text_results = self._search_text(query, doc_ids)
        table_results = self._search_table(query, doc_ids)
        chart_results = self._search_chart(query, doc_ids)

        # RRF融合
        fused = self._reciprocal_rank_fusion({
            "text": text_results,
            "table": table_results,
            "chart": chart_results
        })

        return fused[:top_k]

    def _search_text(self, query: str, doc_ids: list[str]) -> list[ScoredChunk]:
        """检索文字chunks"""
        config = RETRIEVAL_CONFIG.get("text", {"top_k": 20, "final_top_k": 10})
        try:
            return self.vector_store.search(
                query=query,
                doc_ids=doc_ids,
                chunk_types=["text"],
                top_k=config.get("final_top_k", 10)
            )
        except Exception as e:
            logger.error(f"Text search failed: {e}")
            return []

    def _search_table(self, query: str, doc_ids: list[str]) -> list[ScoredChunk]:
        """检索表格chunks"""
        config = RETRIEVAL_CONFIG.get("table", {"top_k": 10, "final_top_k": 5})
        try:
            return self.table_retriever.search(
                query=query,
                doc_ids=doc_ids,
                top_k=config.get("final_top_k", 5)
            )
        except Exception as e:
            logger.error(f"Table search failed: {e}")
            return []

    def _search_chart(self, query: str, doc_ids: list[str]) -> list[ScoredChunk]:
        """检索图表chunks"""
        config = RETRIEVAL_CONFIG.get("chart", {"top_k": 10, "final_top_k": 5})
        try:
            return self.chart_retriever.search(
                query=query,
                doc_ids=doc_ids,
                top_k=config.get("final_top_k", 5)
            )
        except Exception as e:
            logger.error(f"Chart search failed: {e}")
            return []

    def _reciprocal_rank_fusion(
        self,
        result_lists: Dict[str, list[ScoredChunk]],
        weights: Dict[str, float] = None
    ) -> list[ScoredChunk]:
        """RRF融合打分

        公式：score = Σ weight[type] / (k + rank[type])

        说明：
        - 权重基于经验：文字内容最丰富所以权重最高
        - k=60是RRF的常用值
        - 可通过配置调整权重

        Args:
            result_lists: 各类型检索结果字典
            weights: 各类型权重

        Returns:
            融合后的列表
        """
        weights = weights or FUSION_WEIGHTS
        fused_scores: Dict[str, ScoredChunk] = {}

        for chunk_type, results in result_lists.items():
            weight = weights.get(chunk_type, 1.0)

            for rank, scored_chunk in enumerate(results, 1):
                # RRF公式
                score = weight / (RRF_K + rank)

                if scored_chunk.chunk.chunk_id in fused_scores:
                    fused_scores[scored_chunk.chunk.chunk_id].score += score
                else:
                    fused_scores[scored_chunk.chunk.chunk_id] = ScoredChunk(
                        chunk=scored_chunk.chunk,
                        score=score,
                        rank=0
                    )

        # 按分数排序
        sorted_results = sorted(
            fused_scores.values(),
            key=lambda x: x.score,
            reverse=True
        )

        # 更新rank
        for i, result in enumerate(sorted_results):
            result.rank = i + 1

        return sorted_results

    def search_with_fallback(
        self,
        query: str,
        doc_ids: list[str] = None,
        primary_type: str = "text",
        top_k: int = 10
    ) -> list[ScoredChunk]:
        """带降级的检索

        如果主类型检索结果不足，使用其他类型补充
        """
        if primary_type == "text":
            results = self._search_text(query, doc_ids)
            if len(results) < top_k // 2:
                results.extend(self._search_table(query, doc_ids))
            if len(results) < top_k // 2:
                results.extend(self._search_chart(query, doc_ids))
        elif primary_type == "table":
            results = self._search_table(query, doc_ids)
            if len(results) < top_k // 2:
                results.extend(self._search_text(query, doc_ids))
        else:
            results = self._search_chart(query, doc_ids)
            if len(results) < top_k // 2:
                results.extend(self._search_text(query, doc_ids))

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]