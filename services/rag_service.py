"""
DocMind RAG服务
"""
from typing import Optional, List
from datetime import datetime

from models.document import MultiModalDocument
from models.query import QueryRequest, QueryResponse, Answer, ConfidenceScore, Citation
from core.parser.document_parser import DocumentParser
from core.indexer.incremental import IncrementalIndexer
from core.reasoner.executor import ReasoningExecutor
from core.reasoner.decomposer import QuestionDecomposer
from core.retriever.fusion import FusionRetriever
from core.retriever.vector_store import VectorStore
from core.retriever.table_retriever import TableRetriever
from core.retriever.chart_retriever import ChartRetriever
from core.evaluator.confidence import ConfidenceEvaluator
from storage.sqlite_store import SQLiteStore
from storage.qdrant_store import QdrantStore
from storage.minio_store import MinIOStore
from utils.logging import get_logger

logger = get_logger(__name__)


class RAGService:
    """RAG服务

    整合文档解析、索引、检索、推理的完整Pipeline
    """

    def __init__(
        self,
        sqlite_store: SQLiteStore,
        qdrant_store: QdrantStore,
        minio_store: MinIOStore
    ):
        self.sqlite_store = sqlite_store
        self.qdrant_store = qdrant_store
        self.minio_store = minio_store

        # 初始化各组件
        self.parser = DocumentParser()
        self.indexer = IncrementalIndexer(sqlite_store, qdrant_store, minio_store)

        # 检索组件
        vector_store = VectorStore(qdrant_store)
        table_retriever = TableRetriever(qdrant_store)
        chart_retriever = ChartRetriever(qdrant_store)
        self.fusion_retriever = FusionRetriever(vector_store, table_retriever, chart_retriever)

        # 推理组件
        decomposer = QuestionDecomposer()
        self.executor = ReasoningExecutor(decomposer, self.fusion_retriever)

        # 置信度评估
        self.confidence_evaluator = ConfidenceEvaluator()

    async def index_document(
        self,
        doc_id: str,
        filename: str,
        raw_content: bytes
    ) -> dict:
        """索引文档

        Args:
            doc_id: 文档ID
            filename: 文件名
            raw_content: 原始文件内容

        Returns:
            索引结果
        """
        # 解析文档
        multi_doc = self.parser.parse(doc_id, filename, raw_content)

        # 索引
        result = self.indexer.index_document(doc_id, multi_doc)

        return result

    async def query(self, request: QueryRequest) -> QueryResponse:
        """问答查询

        Args:
            request: 查询请求

        Returns:
            QueryResponse
        """
        # 检查时间旅行
        if request.as_of:
            results = self.indexer.query_as_of(
                query=request.question,
                timestamp=request.as_of,
                doc_ids=request.doc_ids
            )
            # 处理时间旅行结果
            citations = [
                Citation(
                    chunk_id=r.get("chunk_id", ""),
                    page=1,
                    excerpt=r.get("payload", {}).get("content", "")[:100],
                    score=r.get("score", 0.0)
                )
                for r in results
            ]

            return QueryResponse(
                answer="[时间旅行模式] 基于查询时间点的文档状态进行检索",
                confidence=ConfidenceScore(score=0.5, reasons=["时间旅行查询"]),
                citations=citations,
                reasoning_chain=None
            )

        # 执行多跳推理
        chain = await self.executor.execute(
            question=request.question,
            doc_ids=request.doc_ids,
            max_hops=request.max_hops
        )

        # 评估置信度
        confidence = self.confidence_evaluator.evaluate_chain(chain)

        # 收集所有citations
        all_citations = []
        for step in chain.steps:
            all_citations.extend(step.retrieved_chunks)

        return QueryResponse(
            answer=chain.final_answer,
            confidence=confidence,
            citations=all_citations[:10],  # 最多10个引用
            reasoning_chain=chain
        )

    async def simple_query(self, question: str, doc_ids: List[str]) -> dict:
        """简单问答（单跳）

        用于不需要多跳推理的简单查询
        """
        results = self.fusion_retriever.search(
            query=question,
            doc_ids=doc_ids,
            top_k=5
        )

        citations = [
            Citation(
                chunk_id=sc.chunk.chunk_id,
                page=sc.chunk.metadata.page_number if hasattr(sc.chunk.metadata, 'page_number') else 1,
                excerpt=sc.chunk.content[:100],
                score=sc.score
            )
            for sc in results
        ]

        # 简单拼接检索结果作为答案
        answer = "\n".join([f"根据文档 {c.chunk_id}：{c.excerpt}" for c in citations[:3]])

        return {
            "answer": answer,
            "citations": citations
        }

    def delete_document(self, doc_id: str) -> dict:
        """删除文档"""
        return self.indexer.delete_document(doc_id)

    def get_document(self, doc_id: str) -> Optional[dict]:
        """获取文档信息"""
        return self.sqlite_store.get_document(doc_id)

    def list_documents(self, page: int = 1, page_size: int = 20) -> dict:
        """列出文档"""
        conn = self.sqlite_store.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM documents WHERE is_deleted = 0")
        total = cursor.fetchone()[0]

        offset = (page - 1) * page_size
        cursor.execute("""
            SELECT doc_id, name, fingerprint, current_version_id, created_at, updated_at
            FROM documents
            WHERE is_deleted = 0
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
        """, (page_size, offset))

        rows = cursor.fetchall()
        conn.close()

        items = [
            {
                "doc_id": row[0],
                "name": row[1],
                "fingerprint": row[2],
                "current_version_id": row[3],
                "created_at": row[4],
                "updated_at": row[5]
            }
            for row in rows
        ]

        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size
        }

    def get_version_history(self, doc_id: str, limit: int = 10) -> list:
        """获取版本历史"""
        from core.indexer.version_mgr import VersionManager

        version_mgr = VersionManager(self.sqlite_store)
        versions = version_mgr.get_versions(doc_id, limit)

        return [
            {
                "version_id": v.version_id,
                "doc_id": v.doc_id,
                "version_number": v.version_number,
                "fingerprint": v.fingerprint,
                "created_at": v.created_at,
                "total_chunk_count": v.total_chunk_count,
                "changed_chunk_count": v.changed_chunk_count
            }
            for v in versions
        ]