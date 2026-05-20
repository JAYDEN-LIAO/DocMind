"""
DocMind SQLite存储
"""
import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional

from config import SQLITE_DB_PATH
from utils.logging import get_logger

logger = get_logger(__name__)

SQLITE_SCHEMA = """
-- 文档主表
CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    current_version_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    is_deleted INTEGER DEFAULT 0,
    deleted_at TEXT
);

-- 文档版本表
CREATE TABLE IF NOT EXISTS document_versions (
    version_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    created_at TEXT NOT NULL,
    total_chunk_count INTEGER DEFAULT 0,
    changed_chunk_count INTEGER DEFAULT 0,
    FOREIGN KEY (doc_id) REFERENCES documents(doc_id)
);

-- Chunk版本表（每个chunk的版本历史）
CREATE TABLE IF NOT EXISTS chunk_versions (
    id TEXT PRIMARY KEY,
    chunk_id TEXT NOT NULL,
    version_id TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (version_id) REFERENCES document_versions(version_id)
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_versions_doc_id ON document_versions(doc_id);
CREATE INDEX IF NOT EXISTS idx_chunk_versions_version ON chunk_versions(version_id);
CREATE INDEX IF NOT EXISTS idx_chunk_versions_chunk_id ON chunk_versions(chunk_id);
CREATE INDEX IF NOT EXISTS idx_versions_created ON document_versions(created_at);
"""


class SQLiteStore:
    """SQLite存储管理"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or SQLITE_DB_PATH
        self._ensure_dir()
        self._init_db()

    def _ensure_dir(self):
        """确保目录存在"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    def _init_db(self):
        """初始化数据库"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.executescript(SQLITE_SCHEMA)
        conn.commit()
        conn.close()

    def get_connection(self) -> sqlite3.Connection:
        """获取数据库连接"""
        return sqlite3.connect(self.db_path)

    # ==================== 文档操作 ====================

    def create_document(self, doc_id: str, name: str, fingerprint: str) -> dict:
        """创建文档记录

        Args:
            doc_id: 文档ID
            name: 文件名
            fingerprint: 文档指纹

        Returns:
            文档信息
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO documents (doc_id, name, fingerprint, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
        """, (doc_id, name, fingerprint, now, now))

        conn.commit()
        conn.close()

        return {
            "doc_id": doc_id,
            "name": name,
            "fingerprint": fingerprint,
            "created_at": now,
            "updated_at": now
        }

    def get_document(self, doc_id: str) -> Optional[dict]:
        """获取文档信息"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT doc_id, name, fingerprint, current_version_id, created_at, updated_at, is_deleted
            FROM documents WHERE doc_id = ? AND is_deleted = 0
        """, (doc_id,))

        row = cursor.fetchone()
        conn.close()

        if row:
            return {
                "doc_id": row[0],
                "name": row[1],
                "fingerprint": row[2],
                "current_version_id": row[3],
                "created_at": row[4],
                "updated_at": row[5],
                "is_deleted": row[6]
            }
        return None

    def update_document_fingerprint(self, doc_id: str, fingerprint: str):
        """更新文档指纹"""
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.now().isoformat()

        cursor.execute("""
            UPDATE documents SET fingerprint = ?, updated_at = ?
            WHERE doc_id = ?
        """, (fingerprint, now, doc_id))

        conn.commit()
        conn.close()

    def soft_delete_document(self, doc_id: str):
        """软删除文档"""
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.now().isoformat()

        cursor.execute("""
            UPDATE documents SET is_deleted = 1, deleted_at = ?, updated_at = ?
            WHERE doc_id = ?
        """, (now, now, doc_id))

        conn.commit()
        conn.close()

    # ==================== 版本操作 ====================

    def get_next_version_number(self, doc_id: str) -> int:
        """获取下一个版本号（自增）"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT MAX(version_number) FROM document_versions WHERE doc_id = ?",
            (doc_id,)
        )
        result = cursor.fetchone()
        conn.close()

        return (result[0] or 0) + 1

    def create_version(
        self,
        doc_id: str,
        fingerprint: str,
        total_chunk_count: int,
        changed_chunk_count: int
    ) -> str:
        """创建版本记录

        版本ID格式：{doc_id}_v{version_number}
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.now().isoformat()

        version_number = self.get_next_version_number(doc_id)
        version_id = f"{doc_id}_v{version_number}"

        cursor.execute("""
            INSERT INTO document_versions
            (version_id, doc_id, version_number, fingerprint, created_at, total_chunk_count, changed_chunk_count)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (version_id, doc_id, version_number, fingerprint, now, total_chunk_count, changed_chunk_count))

        # 更新文档的current_version_id
        cursor.execute("""
            UPDATE documents SET current_version_id = ?, updated_at = ?
            WHERE doc_id = ?
        """, (version_id, now, doc_id))

        conn.commit()
        conn.close()

        return version_id

    def get_versions(self, doc_id: str, limit: int = 10) -> list[dict]:
        """获取版本历史"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT version_id, doc_id, version_number, fingerprint, created_at,
                   total_chunk_count, changed_chunk_count
            FROM document_versions
            WHERE doc_id = ?
            ORDER BY version_number DESC
            LIMIT ?
        """, (doc_id, limit))

        rows = cursor.fetchall()
        conn.close()

        return [
            {
                "version_id": row[0],
                "doc_id": row[1],
                "version_number": row[2],
                "fingerprint": row[3],
                "created_at": row[4],
                "total_chunk_count": row[5],
                "changed_chunk_count": row[6]
            }
            for row in rows
        ]

    def get_version(self, version_id: str) -> Optional[dict]:
        """获取指定版本"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT version_id, doc_id, version_number, fingerprint, created_at,
                   total_chunk_count, changed_chunk_count
            FROM document_versions
            WHERE version_id = ?
        """, (version_id,))

        row = cursor.fetchone()
        conn.close()

        if row:
            return {
                "version_id": row[0],
                "doc_id": row[1],
                "version_number": row[2],
                "fingerprint": row[3],
                "created_at": row[4],
                "total_chunk_count": row[5],
                "changed_chunk_count": row[6]
            }
        return None

    def get_versions_before(self, doc_ids: list[str], timestamp: datetime) -> list[dict]:
        """获取时间点之前的最新版本"""
        conn = self.get_connection()
        cursor = conn.cursor()

        timestamp_str = timestamp.isoformat()
        doc_ids_str = ",".join("?" * len(doc_ids))

        cursor.execute(f"""
            SELECT v.version_id, v.doc_id, v.version_number, v.fingerprint, v.created_at,
                   v.total_chunk_count, v.changed_chunk_count
            FROM document_versions v
            INNER JOIN (
                SELECT doc_id, MAX(version_number) as max_version
                FROM document_versions
                WHERE doc_id IN ({doc_ids_str}) AND created_at <= ?
                GROUP BY doc_id
            ) latest ON v.doc_id = latest.doc_id AND v.version_number = latest.max_version
            ORDER BY v.created_at DESC
        """, [*doc_ids, timestamp_str])

        rows = cursor.fetchall()
        conn.close()

        return [
            {
                "version_id": row[0],
                "doc_id": row[1],
                "version_number": row[2],
                "fingerprint": row[3],
                "created_at": row[4],
                "total_chunk_count": row[5],
                "changed_chunk_count": row[6]
            }
            for row in rows
        ]

    # ==================== Chunk版本操作 ====================

    def create_chunk_version(
        self,
        chunk_id: str,
        version_id: str,
        content: str,
        content_hash: str
    ) -> str:
        """创建chunk版本记录"""
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.now().isoformat()

        version_number = self.get_next_version_number(version_id.split("_v")[0] if "_v" in version_id else "")
        chunk_version_id = f"{chunk_id}_v{version_number}"

        cursor.execute("""
            INSERT INTO chunk_versions (id, chunk_id, version_id, content, content_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (chunk_version_id, chunk_id, version_id, content, content_hash, now))

        conn.commit()
        conn.close()

        return chunk_version_id

    def get_chunk_versions(self, chunk_id: str, limit: int = 10) -> list[dict]:
        """获取chunk的版本历史"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, chunk_id, version_id, content, content_hash, created_at
            FROM chunk_versions
            WHERE chunk_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        """, (chunk_id, limit))

        rows = cursor.fetchall()
        conn.close()

        return [
            {
                "id": row[0],
                "chunk_id": row[1],
                "version_id": row[2],
                "content": row[3],
                "content_hash": row[4],
                "created_at": row[5]
            }
            for row in rows
        ]

    def get_chunks_at_version(self, version_id: str) -> list[dict]:
        """获取指定版本的chunks"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT cv.chunk_id, cv.content, cv.content_hash
            FROM chunk_versions cv
            WHERE cv.version_id = ?
            GROUP BY cv.chunk_id
            HAVING cv.created_at = (
                SELECT MAX(cv2.created_at)
                FROM chunk_versions cv2
                WHERE cv2.chunk_id = cv.chunk_id AND cv2.version_id = ?
            )
        """, (version_id, version_id))

        rows = cursor.fetchall()
        conn.close()

        return [
            {
                "chunk_id": row[0],
                "content": row[1],
                "content_hash": row[2]
            }
            for row in rows
        ]