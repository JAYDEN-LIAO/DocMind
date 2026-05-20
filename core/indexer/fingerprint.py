"""
DocMind 指纹计算模块
"""
import hashlib
from dataclasses import dataclass

from models.document import MultiModalDocument
from utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class FingerprintResult:
    """指纹计算结果"""
    content_hash: str  # MD5(文档全文)
    length: int        # 文档长度
    key_hash: str      # MD5(前5个chunk内容拼接)
    fingerprint: str   # 最终指纹


def compute_fingerprint(doc: MultiModalDocument) -> FingerprintResult:
    """计算文档指纹

    算法：
    1. content_hash = MD5(doc.raw_content)
    2. length = len(doc.raw_content)
    3. key_hash = MD5(拼接前5个chunk的内容，用|分隔）
    4. fingerprint = MD5(f"{content_hash}|{length}|{key_hash}")

    说明：
    - 使用MD5而非SimHash，因为增量场景下需要精确检测变化
    - SimHash用于文档相似度（判断是否需要做增量更新）
    - key_hash取前5个chunk是为了快速检测内容结构性变化
    """
    try:
        raw_content = doc.raw_content.decode('utf-8', errors='ignore')
    except Exception:
        raw_content = str(doc.raw_content)

    # 1. 内容hash
    content_hash = hashlib.md5(raw_content.encode('utf-8')).hexdigest()

    # 2. 长度
    length = len(raw_content)

    # 3. 关键段落hash（前5个chunk）
    key_chunks = doc.all_chunks[:5] if doc.all_chunks else []
    key_content = "|".join(chunk.content[:200] for chunk in key_chunks)
    key_hash = hashlib.md5(key_content.encode('utf-8')).hexdigest() if key_content else content_hash

    # 4. 最终指纹
    fingerprint_input = f"{content_hash}|{length}|{key_hash}"
    fingerprint = hashlib.md5(fingerprint_input.encode('utf-8')).hexdigest()

    logger.debug(f"Fingerprint computed: {fingerprint[:16]}...")

    return FingerprintResult(
        content_hash=content_hash,
        length=length,
        key_hash=key_hash,
        fingerprint=fingerprint
    )


def compute_similarity(fp1: str, fp2: str) -> float:
    """计算两个指纹的相似度（SimHash距离）

    用于判断文档是否需要做增量更新
    返回：相似度 0-1，1表示完全相同
    """
    if fp1 == fp2:
        return 1.0

    # 简化：比较前16位（hex）
    fp1_short = fp1[:16]
    fp2_short = fp2[:16]

    # 统计不同位数
    diff_count = sum(c1 != c2 for c1, c2 in zip(fp1_short, fp2_short))
    similarity = 1.0 - (diff_count / 16)

    return similarity