"""
DocMind 日志工具
"""
import logging
import sys
from config import LOG_CONFIG


def setup_logging(level: str = None):
    """配置日志

    格式：%(asctime)s - %(name)s - %(levelname)s - %(message)s
    输出：stdout
    """
    level = level or LOG_CONFIG["level"]
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format=LOG_CONFIG["format"],
        handlers=[logging.StreamHandler(sys.stdout)]
    )

    # 抑制第三方库日志
    logging.getLogger("qdrant_client").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """获取命名的logger"""
    return logging.getLogger(name)