"""
DocMind 配置文件
"""
import os
from pathlib import Path

# 基础路径
BASE_DIR = Path(__file__).parent
DATA_DIR = os.getenv("DATA_DIR", str(BASE_DIR / "data"))

# ==================== 多跳推理配置 ====================
MAX_HOPS = 2
MAX_HOPS_LIMIT = 3
CONFIDENCE_THRESHOLD = 0.8

# ==================== RRF融合配置 ====================
RRF_K = 60
FUSION_WEIGHTS = {
    "text": 0.5,
    "table": 0.3,
    "chart": 0.2
}

# ==================== 检索配置 ====================
RETRIEVAL_CONFIG = {
    "text": {"top_k": 20, "final_top_k": 10},
    "table": {"top_k": 10, "final_top_k": 5},
    "chart": {"top_k": 10, "final_top_k": 5}
}

# ==================== Chunk配置 ====================
CHUNK_STRATEGY = {
    "text": {
        "mode": "by_paragraph",
        "max_tokens": 512,
        "overlap_tokens": 50,
        "min_tokens": 50
    },
    "table": {
        "mode": "by_table",
        "preserve_header": True,
        "handle_spanning": "merge"
    },
    "chart": {
        "mode": "by_chart"
    }
}

# 表格跨页检测
TABLE_SPANNING_CONFIG = {
    "page_gap_threshold": 0.15,
    "merge_strategy": "same_table_id"
}

# Token计算
TOKEN_CONFIG = {
    "model": "cl100k_base",
    "max_chunk_tokens": 512
}

# ==================== Embedding配置 ====================
EMBEDDING_CONFIG = {
    "model": "text-embedding-3-small",
    "dimension": 1536,
    "batch_size": 100,
    "timeout": 60
}

# ==================== Qdrant配置 ====================
QDRANT_CONFIG = {
    "host": os.getenv("QDRANT_HOST", "localhost"),
    "port": int(os.getenv("QDRANT_PORT", "6333")),
    "collection": "docmind_chunks",
    "vector_size": 1536,
    "distance": "Cosine"
}

# ==================== MinIO配置 ====================
MINIO_CONFIG = {
    "endpoint": os.getenv("MINIO_ENDPOINT", "localhost:9000"),
    "access_key": os.getenv("MINIO_ACCESS_KEY", "docmind"),
    "secret_key": os.getenv("MINIO_SECRET_KEY", "docmind123"),
    "bucket": os.getenv("MINIO_BUCKET", "docmind"),
    "secure": False
}

# 图表存储路径模板
CHART_STORAGE_TEMPLATE = f"{DATA_DIR}/charts/{{doc_id}}/{{chunk_id}}.{{ext}}"

# ==================== 版本保留策略 ====================
VERSION_RETENTION = {
    "max_versions_per_chunk": 10,
    "keep_last_n_days": 30,
    "snapshot_interval": 7,
    "cleanup_batch_size": 100
}

# ==================== 速率限制 ====================
RATE_LIMIT_CONFIG = {
    "upload": {"requests": 10, "period": 60},
    "query": {"requests": 30, "period": 60},
    "chart_analysis": {"requests": 5, "period": 60}
}

# ==================== 文件限制 ====================
ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.doc'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# ==================== LLM配置 ====================
LLM_CONFIG = {
    "api_base_url": os.getenv("LLM_API_BASEURL", "https://api.openai.com/v1"),
    "api_key": os.getenv("LLM_API_KEY", ""),
    "model": os.getenv("LLM_MODEL", "gpt-4o"),
    "timeout": 120
}

QWEN_VL_CONFIG = {
    "api_base_url": os.getenv("QWEN_API_BASEURL", "https://dashscope.aliyuncs.com/api/v1"),
    "api_key": os.getenv("QWEN_API_KEY", ""),
    "model": "qwen-vl-max",
    "timeout": 30,
    "max_retries": 3,
    "retry_delay": 2
}

# ==================== 图表分析Prompt ====================
CHART_ANALYSIS_PROMPT = """你是一个专业的数据分析师。请仔细分析这张图表。

描述要求：
1. 图表类型（折线图/柱状图/饼图/散点图等）
2. 图表主题或标题
3. 主要数据趋势或结论
4. X轴和Y轴分别代表什么
5. 关键数据点或异常值（如有）
6. 任何值得注意的模式

请用简洁的语言描述，不超过300字。
"""

CHART_ANALYSIS_CONFIG = {
    "prompt": CHART_ANALYSIS_PROMPT,
    "temperature": 0.1,
    "max_tokens": 500
}

# ==================== 日志配置 ====================
LOG_CONFIG = {
    "level": os.getenv("LOG_LEVEL", "INFO"),
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
}

# ==================== SQLite配置 ====================
SQLITE_DB_PATH = f"{DATA_DIR}/docmind.db"

# ==================== Diff配置 ====================
DIFF_SIMILARITY_THRESHOLD = 0.9

# ==================== 置信度计算权重 ====================
CONFIDENCE_WEIGHTS = {
    "retrieval": 0.6,
    "self_consistency": 0.4
}

# Hop penalty因子
HOP_PENALTY_FACTOR = 0.1