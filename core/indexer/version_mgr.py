"""
DocMind 版本管理模块
"""
from datetime import datetime, timedelta
from typing import Optional

from models.version import VersionInfo, ChangeResult
from models.chunk import Chunk
from storage.sqlite_store import SQLiteStore
from config import VERSION_RETENTION
from utils.logging import get_logger

logger = get_logger(__name__)


class VersionManager:
    """版本管理器

    负责版本的创建、查询、清理。
    """

    def __init__(self, sqlite_store: SQLiteStore):
        self.sqlite_store = sqlite_store
        self.max_versions = VERSION_RETENTION["max_versions_per_chunk"]
        self.keep_days = VERSION_RETENTION["keep_last_n_days"]

    def add_version(
        self,
        doc_id: str,
        fingerprint: str,
        chunks: list[Chunk],
        changed_chunks: list[Chunk] = None
    ) -> str:
        """添加新版本

        Args:
            doc_id: 文档ID
            fingerprint: 文档指纹
            chunks: 所有chunks
            changed_chunks: 变更的chunks

        Returns:
            version_id
        """
        changed_chunks = changed_chunks or []

        # 计算chunk数量
        total_count = len(chunks)
        changed_count = len(changed_chunks)

        # 创建版本记录
        version_id = self.sqlite_store.create_version(
            doc_id=doc_id,
            fingerprint=fingerprint,
            total_chunk_count=total_count,
            changed_chunk_count=changed_count
        )

        # 保存chunk版本
        for chunk in (changed_chunks or chunks):
            self.sqlite_store.create_chunk_version(
                chunk_id=chunk.chunk_id,
                version_id=version_id,
                content=chunk.content,
                content_hash=chunk.content_hash
            )

        logger.info(f"Created version {version_id} for doc {doc_id}")

        # 清理旧版本
        self._cleanup_old_versions(doc_id)

        return version_id

    def get_versions(self, doc_id: str, limit: int = 10) -> list[VersionInfo]:
        """获取版本历史"""
        rows = self.sqlite_store.get_versions(doc_id, limit)

        return [
            VersionInfo(
                version_id=row["version_id"],
                doc_id=row["doc_id"],
                version_number=row["version_number"],
                fingerprint=row["fingerprint"],
                created_at=datetime.fromisoformat(row["created_at"]) if isinstance(row["created_at"], str) else row["created_at"],
                total_chunk_count=row["total_chunk_count"],
                changed_chunk_count=row["changed_chunk_count"]
            )
            for row in rows
        ]

    def get_version(self, version_id: str) -> Optional[VersionInfo]:
        """获取指定版本"""
        row = self.sqlite_store.get_version(version_id)

        if row:
            return VersionInfo(
                version_id=row["version_id"],
                doc_id=row["doc_id"],
                version_number=row["version_number"],
                fingerprint=row["fingerprint"],
                created_at=datetime.fromisoformat(row["created_at"]) if isinstance(row["created_at"], str) else row["created_at"],
                total_chunk_count=row["total_chunk_count"],
                changed_chunk_count=row["changed_chunk_count"]
            )
        return None

    def get_versions_before(self, doc_ids: list[str], timestamp: datetime) -> list[VersionInfo]:
        """获取时间点之前的最新版本（用于时间旅行查询）"""
        rows = self.sqlite_store.get_versions_before(doc_ids, timestamp)

        return [
            VersionInfo(
                version_id=row["version_id"],
                doc_id=row["doc_id"],
                version_number=row["version_number"],
                fingerprint=row["fingerprint"],
                created_at=datetime.fromisoformat(row["created_at"]) if isinstance(row["created_at"], str) else row["created_at"],
                total_chunk_count=row["total_chunk_count"],
                changed_chunk_count=row["changed_chunk_count"]
            )
            for row in rows
        ]

    def _cleanup_old_versions(self, doc_id: str):
        """清理旧版本

        清理策略：
        1. 保留最近N个版本
        2. 保留最近N天的版本
        3. 每7天打一个快照（保留更长时间）
        """
        # 清理超期版本
        cutoff_date = datetime.now() - timedelta(days=self.keep_days)

        versions = self.sqlite_store.get_versions(doc_id, limit=1000)

        for version in versions:
            try:
                created_at = version.get("created_at")
                if isinstance(created_at, str):
                    created_at = datetime.fromisoformat(created_at)

                if created_at < cutoff_date:
                    # 检查是否应该保留快照
                    version_number = version.get("version_number", 0)
                    days_since_creation = (datetime.now() - created_at).days

                    # 每7天打一个快照，或者版本号能被10整除
                    if days_since_creation % 7 == 0 or version_number % 10 == 0:
                        continue  # 保留快照

                    # 删除版本（这里需要实现实际删除逻辑）
                    logger.info(f"Cleaning up old version: {version['version_id']}")

            except Exception as e:
                logger.error(f"Failed to cleanup version: {e}")

    def get_version_diff(self, doc_id: str, from_version: int, to_version: int) -> dict:
        """获取两个版本之间的差异

        用于版本对比功能
        """
        from core.indexer.diff import ChunkDiffCalculator

        # 获取两个版本的chunks
        # 简化实现，实际应该从SQLite获取历史版本数据
        calculator = ChunkDiffCalculator()

        # 这里需要实现从版本历史中恢复chunk数据
        # 暂时返回空结果
        return {
            "added": [],
            "updated": [],
            "deleted": [],
            "unchanged": []
        }