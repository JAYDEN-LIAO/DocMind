"""
DocMind 速率限制工具
"""
import time
from collections import defaultdict
from config import RATE_LIMIT_CONFIG


class RateLimiter:
    """基于内存的速率限制器"""

    def __init__(self):
        self.requests = defaultdict(list)

    def check(self, endpoint: str, identifier: str) -> bool:
        """检查是否超过限制

        Args:
            endpoint: 端点名，如 "upload", "query"
            identifier: 标识符，如 user_id 或 ip

        Returns:
            True 表示允许，False 表示超过限制
        """
        config = RATE_LIMIT_CONFIG.get(endpoint, {"requests": 100, "period": 60})
        key = f"{endpoint}:{identifier}"
        now = time.time()
        period_start = now - config["period"]

        self.requests[key] = [
            t for t in self.requests[key] if t > period_start
        ]

        if len(self.requests[key]) >= config["requests"]:
            return False

        self.requests[key].append(now)
        return True

    def get_remaining(self, endpoint: str, identifier: str) -> int:
        """获取剩余请求数"""
        config = RATE_LIMIT_CONFIG.get(endpoint, {"requests": 100, "period": 60})
        key = f"{endpoint}:{identifier}"
        now = time.time()
        period_start = now - config["period"]

        recent = [t for t in self.requests[key] if t > period_start]
        return max(0, config["requests"] - len(recent))