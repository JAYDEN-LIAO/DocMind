"""
DocMind Diff算法模块
"""
from typing import TypeVar, Generic

from models.version import DiffResult
from models.chunk import Chunk, ChunkType
from config import DIFF_SIMILARITY_THRESHOLD
from utils.logging import get_logger

logger = get_logger(__name__)

T = TypeVar('T', bound=Chunk)


class ChunkDiffCalculator:
    """Chunk级别Diff算法"""

    SIMILARITY_THRESHOLD = DIFF_SIMILARITY_THRESHOLD

    def compute_diff(
        self,
        old_chunks: list[Chunk],
        new_chunks: list[Chunk]
    ) -> DiffResult:
        """计算两个chunk列表的差异

        算法：
        1. 建立old_map和new_map（以chunk_id为key）
        2. 遍历new_map：
           - id不在old_map → added
           - content_hash不等 → updated
           - content_hash相等 → unchanged
        3. 遍历old_map：
           - id不在new_map → deleted

        Args:
            old_chunks: 旧版本chunks
            new_chunks: 新版本chunks

        Returns:
            DiffResult: 差异结果
        """
        old_map = {c.chunk_id: c for c in old_chunks}
        new_map = {c.chunk_id: c for c in new_chunks}

        added = []
        updated = []
        unchanged = []

        for chunk_id, new_chunk in new_map.items():
            if chunk_id not in old_map:
                added.append(new_chunk)
            elif old_map[chunk_id].content_hash != new_chunk.content_hash:
                updated.append(new_chunk)
            else:
                unchanged.append(new_chunk)

        deleted = [
            chunk_id for chunk_id in old_map
            if chunk_id not in new_map
        ]

        logger.info(f"Diff result: added={len(added)}, updated={len(updated)}, "
                   f"deleted={len(deleted)}, unchanged={len(unchanged)}")

        return DiffResult(
            added=added,
            updated=updated,
            deleted=deleted,
            unchanged=unchanged
        )

    def has_significant_changes(self, diff_result: DiffResult) -> bool:
        """判断是否有显著变化

        显著变化：added + updated + deleted 占比超过10%
        """
        total_old = len(diff_result.added) + len(diff_result.updated) + len(diff_result.unchanged)
        if total_old == 0:
            return len(diff_result.added) > 0

        changed_ratio = (len(diff_result.added) + len(diff_result.updated) + len(diff_result.deleted)) / total_old

        return changed_ratio > 0.1