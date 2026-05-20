"""
DocMind 回滚模块
"""
from typing import Dict, List, Any

from storage.qdrant_store import QdrantStore
from utils.logging import get_logger

logger = get_logger(__name__)


class RollbackManager:
    """回滚管理器

    负责记录操作历史，支持回滚到之前的状态
    """

    def __init__(self, qdrant_store: QdrantStore):
        self.qdrant_store = qdrant_store
        self.operations: Dict[str, List[Dict]] = {}

    def begin_transaction(self, doc_id: str) -> str:
        """开启新事务

        Returns:
            transaction_id
        """
        import time
        tx_id = f"{doc_id}_{time.time()}"
        self.operations[tx_id] = []
        logger.info(f"Started transaction: {tx_id}")
        return tx_id

    def log_operation(self, tx_id: str, operation: Dict[str, Any]):
        """记录操作"""
        if tx_id in self.operations:
            self.operations[tx_id].append(operation)
            logger.debug(f"Logged operation in {tx_id}: {operation['type']}")

    def commit(self, tx_id: str):
        """提交事务"""
        if tx_id in self.operations:
            count = len(self.operations[tx_id])
            del self.operations[tx_id]
            logger.info(f"Committed transaction {tx_id} with {count} operations")

    def rollback(self, tx_id: str) -> List[Dict]:
        """回滚事务

        执行所有已记录操作的逆向操作

        Returns:
            回滚的操作列表
        """
        if tx_id not in self.operations:
            logger.warning(f"Transaction {tx_id} not found")
            return []

        operations = self.operations[tx_id]
        rolled_back = []

        # 逆序执行
        for op in reversed(operations):
            try:
                if op["type"] == "upsert":
                    # 回滚upsert：删除该chunk
                    self.qdrant_store.delete(op["chunk_id"])
                    logger.info(f"Rolled back upsert: deleted {op['chunk_id']}")

                elif op["type"] == "delete":
                    # 回滚delete：重新插入（需要保存旧数据）
                    if op.get("old_chunk"):
                        self.qdrant_store.upsert_chunk(op["old_chunk"])
                        logger.info(f"Rolled back delete: restored {op['chunk_id']}")

                rolled_back.append(op)

            except Exception as e:
                logger.error(f"Failed to rollback operation {op}: {e}")

        del self.operations[tx_id]
        logger.info(f"Rolled back {len(rolled_back)} operations for {tx_id}")

        return rolled_back

    def get_transaction_operations(self, tx_id: str) -> List[Dict]:
        """获取事务的所有操作"""
        return self.operations.get(tx_id, [])

    def clear_transactions(self):
        """清空所有事务记录"""
        self.operations.clear()
        logger.info("Cleared all transactions")