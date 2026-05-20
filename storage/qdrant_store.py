"""
DocMind Qdrant向量存储
"""
from typing import Optional
import os

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from qdrant_client.http.exceptions import ResponseHandlingException

from config import QDRANT_CONFIG, EMBEDDING_CONFIG
from utils.logging import get_logger

logger = get_logger(__name__)


class QdrantStore:
    """Qdrant向量存储管理"""

    def __init__(
        self,
        host: str = None,
        port: int = None,
        collection: str = None
    ):
        self.host = host or QDRANT_CONFIG["host"]
        self.port = port or QDRANT_CONFIG["port"]
        self.collection_name = collection or QDRANT_CONFIG["collection"]
        self.vector_size = QDRANT_CONFIG["vector_size"]
        self.distance = QDRANT_CONFIG["distance"]

        # 初始化客户端
        self.client = QdrantClient(
            host=self.host,
            port=self.port
        )

        # 确保collection存在
        self._ensure_collection()

    def _ensure_collection(self):
        """确保collection存在"""
        try:
            collections = self.client.get_collections().collections
            collection_names = [c.name for c in collections]

            if self.collection_name not in collection_names:
                self._create_collection()
        except Exception as e:
            logger.error(f"Failed to check/create collection: {e}")

    def _create_collection(self):
        """创建collection"""
        distance_map = {
            "Cosine": Distance.COSINE,
            "Euclidean": Distance.EUCLID,
            "Dot": Distance.DOT
        }

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(
                size=self.vector_size,
                distance=distance_map.get(self.distance, Distance.COSINE)
            )
        )
        logger.info(f"Created collection: {self.collection_name}")

    def _get_embedding(self, text: str) -> list[float]:
        """获取文本embedding

        使用OpenAI的embedding API
        """
        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=os.getenv("LLM_API_KEY"),
                base_url=os.getenv("LLM_API_BASEURL", "https://api.openai.com/v1")
            )

            response = client.embeddings.create(
                model=EMBEDDING_CONFIG["model"],
                input=text
            )

            return response.data[0].embedding

        except Exception as e:
            logger.error(f"Failed to get embedding: {e}")
            # 返回零向量作为fallback
            return [0.0] * self.vector_size

    def upsert_chunk(self, chunk) -> bool:
        """插入或更新单个chunk"""
        try:
            vector = self._get_embedding(chunk.content)

            point = PointStruct(
                id=chunk.chunk_id,
                vector=vector,
                payload={
                    "chunk_id": chunk.chunk_id,
                    "doc_id": chunk.doc_id,
                    "chunk_type": chunk.chunk_type.value,
                    "content": chunk.content,
                    "content_hash": chunk.content_hash,
                    "token_count": chunk.token_count,
                    "metadata": chunk.metadata.model_dump() if hasattr(chunk.metadata, 'model_dump') else {}
                }
            )

            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )

            return True

        except Exception as e:
            logger.error(f"Failed to upsert chunk {chunk.chunk_id}: {e}")
            return False

    def batch_upsert(self, chunks: list) -> int:
        """批量插入chunks

        Returns:
            成功插入的数量
        """
        if not chunks:
            return 0

        try:
            points = []
            batch_size = EMBEDDING_CONFIG.get("batch_size", 100)

            for i in range(0, len(chunks), batch_size):
                batch = chunks[i:i + batch_size]

                for chunk in batch:
                    try:
                        vector = self._get_embedding(chunk.content)

                        point = PointStruct(
                            id=chunk.chunk_id,
                            vector=vector,
                            payload={
                                "chunk_id": chunk.chunk_id,
                                "doc_id": chunk.doc_id,
                                "chunk_type": chunk.chunk_type.value,
                                "content": chunk.content,
                                "content_hash": chunk.content_hash,
                                "token_count": chunk.token_count,
                                "metadata": chunk.metadata.model_dump() if hasattr(chunk.metadata, 'model_dump') else {}
                            }
                        )
                        points.append(point)

                    except Exception as e:
                        logger.error(f"Failed to process chunk {chunk.chunk_id}: {e}")
                        continue

                # 批量插入
                if points:
                    self.client.upsert(
                        collection_name=self.collection_name,
                        points=points
                    )
                    points = []

            return len(chunks) - len(points)

        except Exception as e:
            logger.error(f"Batch upsert failed: {e}")
            return 0

    def delete(self, chunk_id: str) -> bool:
        """删除chunk"""
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=[chunk_id]
            )
            return True
        except Exception as e:
            logger.error(f"Failed to delete chunk {chunk_id}: {e}")
            return False

    def search(
        self,
        query: str,
        doc_ids: list[str] = None,
        chunk_type: str = None,
        top_k: int = 10
    ) -> list[dict]:
        """向量检索

        Args:
            query: 查询文本
            doc_ids: 限定文档ID列表
            chunk_type: 限定chunk类型
            top_k: 返回数量

        Returns:
            检索结果列表
        """
        try:
            vector = self._get_embedding(query)

            # 构建filter
            filter_conditions = []
            if doc_ids:
                filter_conditions.append({
                    "key": "doc_id",
                    "match": {"any": doc_ids}
                })
            if chunk_type:
                filter_conditions.append({
                    "key": "chunk_type",
                    "match": {"value": chunk_type}
                })

            from qdrant_client.models import Filter, FieldCondition, MatchAny

            search_filter = None
            if filter_conditions:
                search_filter = Filter(
                    must=[
                        FieldCondition(
                            key=k,
                            match=MatchAny(any=v["match"]["any"]) if "any" in v["match"] else None
                        )
                        for k, v in zip(["doc_id", "chunk_type"], filter_conditions)
                        if v
                    ]
                ) if filter_conditions else None

            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=vector,
                limit=top_k,
                query_filter=search_filter
            )

            return [
                {
                    "chunk_id": hit.id,
                    "score": hit.score,
                    "payload": hit.payload
                }
                for hit in results
            ]

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

    def batch_get(self, chunk_ids: list[str]) -> list[dict]:
        """批量获取chunks"""
        try:
            results = self.client.retrieve(
                collection_name=self.collection_name,
                ids=chunk_ids
            )

            return [
                {
                    "chunk_id": r.id,
                    "payload": r.payload
                }
                for r in results
            ]

        except Exception as e:
            logger.error(f"Batch get failed: {e}")
            return []

    def delete_by_doc_id(self, doc_id: str) -> int:
        """删除文档的所有chunks"""
        try:
            from qdrant_client.models import Filter, FieldCondition

            self.client.delete(
                collection_name=self.collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match={"value": doc_id}
                        )
                    ]
                )
            )
            return 1

        except Exception as e:
            logger.error(f"Delete by doc_id failed: {e}")
            return 0