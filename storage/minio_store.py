"""
DocMind MinIO对象存储
"""
import os
from pathlib import Path
from typing import Optional

from config import MINIO_CONFIG, CHART_STORAGE_TEMPLATE
from utils.logging import get_logger

logger = get_logger(__name__)


class MinIOStore:
    """MinIO对象存储管理"""

    def __init__(
        self,
        endpoint: str = None,
        access_key: str = None,
        secret_key: str = None,
        bucket: str = None,
        secure: bool = None
    ):
        self.endpoint = endpoint or MINIO_CONFIG["endpoint"]
        self.access_key = access_key or MINIO_CONFIG["access_key"]
        self.secret_key = secret_key or MINIO_CONFIG["secret_key"]
        self.bucket = bucket or MINIO_CONFIG["bucket"]
        self.secure = secure if secure is not None else MINIO_CONFIG["secure"]

        self.client = None
        self._ensure_bucket()

    def _ensure_bucket(self):
        """确保bucket存在"""
        try:
            from minio import Minio

            self.client = Minio(
                self.endpoint,
                access_key=self.access_key,
                secret_key=self.secret_key,
                secure=self.secure
            )

            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
                logger.info(f"Created bucket: {self.bucket}")

        except ImportError:
            logger.warning("MinIO client not installed, using local file storage")
            self.client = None

    def save_chart_image(
        self,
        doc_id: str,
        chunk_id: str,
        image_bytes: bytes,
        ext: str = "png"
    ) -> str:
        """保存图表图像

        存储路径：charts/{doc_id}/{chunk_id}.{ext}
        示例：charts/doc_001/doc_001_chart_0.png

        如果MinIO不可用，则保存到本地文件系统
        """
        if self.client:
            return self._save_to_minio(doc_id, chunk_id, image_bytes, ext)
        else:
            return self._save_to_local(doc_id, chunk_id, image_bytes, ext)

    def _save_to_minio(self, doc_id: str, chunk_id: str, image_bytes: bytes, ext: str) -> str:
        """保存到MinIO"""
        import io

        object_name = f"charts/{doc_id}/{chunk_id}.{ext}"

        try:
            self.client.put_object(
                self.bucket,
                object_name,
                io.BytesIO(image_bytes),
                len(image_bytes),
                content_type=f"image/{ext}"
            )
            return object_name
        except Exception as e:
            logger.error(f"Failed to save to MinIO: {e}")
            return self._save_to_local(doc_id, chunk_id, image_bytes, ext)

    def _save_to_local(self, doc_id: str, chunk_id: str, image_bytes: bytes, ext: str) -> str:
        """保存到本地文件系统"""
        path = CHART_STORAGE_TEMPLATE.format(doc_id=doc_id, chunk_id=chunk_id, ext=ext)

        # 确保目录存在
        Path(path).parent.mkdir(parents=True, exist_ok=True)

        with open(path, 'wb') as f:
            f.write(image_bytes)

        logger.info(f"Saved chart to local: {path}")
        return path

    def get_chart_image(self, object_name: str) -> Optional[bytes]:
        """读取图表图像"""
        if self.client:
            return self._get_from_minio(object_name)
        else:
            return self._get_from_local(object_name)

    def _get_from_minio(self, object_name: str) -> Optional[bytes]:
        """从MinIO读取"""
        try:
            response = self.client.get_object(self.bucket, object_name)
            return response.read()
        except Exception as e:
            logger.error(f"Failed to get from MinIO: {e}")
            return None

    def _get_from_local(self, object_name: str) -> Optional[bytes]:
        """从本地读取"""
        try:
            with open(object_name, 'rb') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to get from local: {e}")
            return None

    def delete_document_files(self, doc_id: str):
        """删除文档的所有文件"""
        if self.client:
            return self._delete_from_minio(doc_id)
        else:
            return self._delete_from_local(doc_id)

    def _delete_from_minio(self, doc_id: str):
        """从MinIO删除"""
        prefix = f"charts/{doc_id}/"
        try:
            objects = self.client.list_objects(self.bucket, prefix=prefix, recursive=True)
            for obj in objects:
                self.client.remove_object(self.bucket, obj.object_name)
            logger.info(f"Deleted all files for doc_id: {doc_id}")
        except Exception as e:
            logger.error(f"Failed to delete from MinIO: {e}")

    def _delete_from_local(self, doc_id: str):
        """从本地删除"""
        import shutil

        # 遍历charts/{doc_id}/目录
        base_path = Path(f"data/charts/{doc_id}")
        if base_path.exists():
            shutil.rmtree(base_path)
            logger.info(f"Deleted local files for doc_id: {doc_id}")