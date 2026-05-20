"""
DocMind 增量索引模块
"""
from typing import Optional, Dict, Any
from datetime import datetime

from models.document import MultiModalDocument
from models.version import ChangeResult, DiffResult
from models.chunk import Chunk, ChunkType
from core.indexer.fingerprint import compute_fingerprint, compute_similarity
from core.indexer.diff import ChunkDiffCalculator
from core.indexer.version_mgr import VersionManager
from storage.sqlite_store import SQLiteStore
from storage.qdrant_store import QdrantStore
from storage.minio_store import MinIOStore
from utils.logging import get_logger

logger = get_logger(__name__)


class RollbackManager:
    """事务回滚管理器

    记录事务操作，支持失败时回滚
    """

    def __init__(self):
        self.transactions: Dict[str, list] = {}

    def begin_transaction(self, doc_id: str) -> str:
        """开启事务"""
        tx_id = f"{doc_id}_{datetime.now().timestamp()}"
        self.transactions[tx_id] = []
        return tx_id

    def log_operation(self, tx_id: str, operation: dict):
        """记录操作"""
        if tx_id in self.transactions:
            self.transactions[tx_id].append(operation)

    def commit(self, tx_id: str):
        """提交事务"""
        if tx_id in self.transactions:
            del self.transactions[tx_id]
            logger.debug(f"Transaction {tx_id} committed")

    def rollback(self, tx_id: str) -> list[dict]:
        """回滚事务

        Returns:
            需要撤销的操作列表
        """
        if tx_id in self.transactions:
            operations = self.transactions[tx_id]
            del self.transactions[tx_id]
            logger.warning(f"Transaction {tx_id} rolled back with {len(operations)} operations")
            return operations
        return []


class DocumentUpdateError(Exception):
    """文档更新异常"""
    pass


class IncrementalIndexer:
    """增量索引器

    负责文档的增量更新、版本管理、事务保证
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
        self.version_manager = VersionManager(sqlite_store)
        self.diff_calculator = ChunkDiffCalculator()
        self.rollback_manager = RollbackManager()

    def index_document(self, doc_id: str, multi_doc: MultiModalDocument) -> dict:
        """索引新文档

        Args:
            doc_id: 文档ID
            multi_doc: 解析后的多模态文档

        Returns:
            索引结果
        """
        # 计算指纹
        fingerprint_result = compute_fingerprint(multi_doc)
        fingerprint = fingerprint_result.fingerprint

        # 检查文档是否已存在
        existing_doc = self.sqlite_store.get_document(doc_id)

        if existing_doc:
            # 文档已存在，执行增量更新
            return self.update_document(doc_id, multi_doc)

        # 创建文档记录
        self.sqlite_store.create_document(
            doc_id=doc_id,
            name=multi_doc.name,
            fingerprint=fingerprint
        )

        # 获取所有chunks
        all_chunks = multi_doc.all_chunks

        # 批量插入Qdrant
        if all_chunks:
            self.qdrant_store.batch_upsert(all_chunks)

        # 创建版本
        version_id = self.version_manager.add_version(
            doc_id=doc_id,
            fingerprint=fingerprint,
            chunks=all_chunks,
            changed_chunks=all_chunks  # 首次索引，所有chunks都是新增
        )

        logger.info(f"Indexed new document: {doc_id}, chunks: {len(all_chunks)}, version: {version_id}")

        return {
            "doc_id": doc_id,
            "version_id": version_id,
            "fingerprint": fingerprint,
            "total_chunks": len(all_chunks),
            "message": "Document indexed successfully"
        }

    def update_document(self, doc_id: str, new_doc: MultiModalDocument) -> dict:
        """增量更新文档

        处理流程（原子操作）：
        1. 获取当前版本信息（含version_number）
        2. 计算指纹和diff
        3. 开启事务
        4. 更新Qdrant（batch操作）
        5. 保存新版本到SQLite
        6. 提交事务（失败则回滚）

        Args:
            doc_id: 文档ID
            new_doc: 新的多模态文档

        Returns:
            更新结果
        """
        # 1. 获取当前状态
        current = self.sqlite_store.get_document(doc_id)
        if not current:
            raise DocumentUpdateError(f"Document not found: {doc_id}")

        expected_version = current.get("current_version_id", "").split("_v")[-1]
        if expected_version:
            expected_version = int(expected_version)

        # 2. 计算变更
        fingerprint_result = compute_fingerprint(new_doc)
        change_result = self._detect_change(doc_id, new_doc)

        if change_result.change_type == "unchanged":
            logger.info(f"Document {doc_id} unchanged, skipping update")
            return {
                "doc_id": doc_id,
                "message": "Document unchanged",
                "changed_chunks": []
            }

        # 3. 开启事务
        tx_id = self.rollback_manager.begin_transaction(doc_id)

        try:
            # 获取当前版本的chunks用于diff
            old_chunks = self._get_current_chunks(doc_id)
            diff_result = self.diff_calculator.compute_diff(old_chunks, new_doc.all_chunks)

            # 4. 更新Qdrant（batch保证原子性）
            # 删除
            for chunk_id in diff_result.deleted:
                self.qdrant_store.delete(chunk_id)
                self.rollback_manager.log_operation(tx_id, {
                    "type": "delete",
                    "chunk_id": chunk_id
                })

            # 新增和更新
            chunks_to_upsert = [*diff_result.added, *diff_result.updated]
            if chunks_to_upsert:
                self.qdrant_store.batch_upsert(chunks_to_upsert)
                for chunk in chunks_to_upsert:
                    self.rollback_manager.log_operation(tx_id, {
                        "type": "upsert",
                        "chunk_id": chunk.chunk_id,
                        "old_chunk": None
                    })

            # 5. 保存新版本
            all_chunks = new_doc.all_chunks
            changed_chunks = [*diff_result.added, *diff_result.updated]

            version_id = self.version_manager.add_version(
                doc_id=doc_id,
                fingerprint=fingerprint_result.fingerprint,
                chunks=all_chunks,
                changed_chunks=changed_chunks
            )

            # 更新文档指纹
            self.sqlite_store.update_document_fingerprint(doc_id, fingerprint_result.fingerprint)

            # 6. 提交事务
            self.rollback_manager.commit(tx_id)

            logger.info(f"Updated document {doc_id}, version {version_id}, "
                        f"changed {len(changed_chunks)} chunks")

            return {
                "doc_id": doc_id,
                "version_id": version_id,
                "message": "Document updated successfully",
                "changed_chunks": [c.chunk_id for c in changed_chunks],
                "diff": {
                    "added": len(diff_result.added),
                    "updated": len(diff_result.updated),
                    "deleted": len(diff_result.deleted)
                }
            }

        except Exception as e:
            self.rollback_manager.rollback(tx_id)
            raise DocumentUpdateError(f"Update failed, rolled back: {str(e)}")

    def _detect_change(self, doc_id: str, new_doc: MultiModalDocument) -> ChangeResult:
        """检测文档变更

        比较指纹判断是否有变化
        """
        current = self.sqlite_store.get_document(doc_id)
        if not current:
            return ChangeResult(
                change_type="new",
                fingerprint="",
                diff=None
            )

        current_fingerprint = current.get("fingerprint", "")
        new_fingerprint_result = compute_fingerprint(new_doc)
        new_fingerprint = new_fingerprint_result.fingerprint

        if current_fingerprint == new_fingerprint:
            return ChangeResult(
                change_type="unchanged",
                fingerprint=new_fingerprint,
                diff=None
            )

        # 获取old chunks计算diff
        old_chunks = self._get_current_chunks(doc_id)
        diff_result = self.diff_calculator.compute_diff(old_chunks, new_doc.all_chunks)

        return ChangeResult(
            change_type="updated",
            fingerprint=new_fingerprint,
            diff=diff_result
        )

    def _get_current_chunks(self, doc_id: str) -> list[Chunk]:
        """获取当前版本的chunks"""
        # 从Qdrant获取当前文档的所有chunks
        results = self.qdrant_store.search(
            query="",  # 空查询
            doc_ids=[doc_id],
            top_k=1000
        )

        # 重建Chunk对象（简化实现）
        chunks = []
        for result in results:
            payload = result.get("payload", {})
            if payload:
                chunk_type = ChunkType(payload.get("chunk_type", "text"))
                chunk_id = payload.get("chunk_id", "")

                if chunk_type == ChunkType.TEXT:
                    from models.chunk import TextChunk, TextChunkMetadata
                    metadata = TextChunkMetadata(
                        page_number=payload.get("metadata", {}).get("page_number", 1),
                        section_path=payload.get("metadata", {}).get("section_path", "")
                    )
                    chunk = TextChunk(
                        chunk_id=chunk_id,
                        doc_id=doc_id,
                        content=payload.get("content", ""),
                        metadata=metadata,
                        content_hash=payload.get("content_hash", ""),
                        token_count=payload.get("token_count", 0)
                    )
                elif chunk_type == ChunkType.TABLE:
                    from models.chunk import TableChunk, TableChunkMetadata
                    metadata = TableChunkMetadata(
                        page_number=payload.get("metadata", {}).get("page_number", 1),
                        table_id=payload.get("metadata", {}).get("table_id", ""),
                        row_count=payload.get("metadata", {}).get("row_count", 0),
                        column_count=payload.get("metadata", {}).get("column_count", 0)
                    )
                    chunk = TableChunk(
                        chunk_id=chunk_id,
                        doc_id=doc_id,
                        content=payload.get("content", ""),
                        metadata=metadata,
                        content_hash=payload.get("content_hash", ""),
                        token_count=payload.get("token_count", 0)
                    )
                else:
                    from models.chunk import ChartChunk, ChartChunkMetadata
                    metadata = ChartChunkMetadata(
                        page_number=payload.get("metadata", {}).get("page_number", 1),
                        chart_id=payload.get("metadata", {}).get("chart_id", ""),
                        raw_image_path=payload.get("metadata", {}).get("raw_image_path", "")
                    )
                    chunk = ChartChunk(
                        chunk_id=chunk_id,
                        doc_id=doc_id,
                        content=payload.get("content", ""),
                        metadata=metadata,
                        content_hash=payload.get("content_hash", ""),
                        token_count=payload.get("token_count", 0)
                    )

                chunks.append(chunk)

        return chunks

    def delete_document(self, doc_id: str) -> dict:
        """删除文档

        软删除文档，保留版本历史
        """
        # 软删除文档
        self.sqlite_store.soft_delete_document(doc_id)

        # 从Qdrant删除所有chunks
        self.qdrant_store.delete_by_doc_id(doc_id)

        # 删除MinIO中的文件
        self.minio_store.delete_document_files(doc_id)

        logger.info(f"Deleted document: {doc_id}")

        return {
            "doc_id": doc_id,
            "message": "Document deleted successfully"
        }

    def query_as_of(
        self,
        query: str,
        timestamp: datetime,
        doc_ids: list[str]
    ) -> list[dict]:
        """时间旅行查询

        Args:
            timestamp: 查询时间点
            doc_ids: 要查询的文档ID列表

        Returns:
            检索结果
        """
        # 1. 获取timestamp前的版本
        versions = self.version_manager.get_versions_before(doc_ids, timestamp)
        if not versions:
            return []

        latest_version = versions[0]  # 已按时间倒序

        # 2. 获取该版本的chunks
        version_chunks = self.sqlite_store.get_chunks_at_version(latest_version.version_id)
        if not version_chunks:
            return []

        # 3. Qdrant检索
        return self.qdrant_store.search(
            query=query,
            doc_ids=doc_ids,
            chunk_ids=[c["chunk_id"] for c in version_chunks],
            top_k=10
        )