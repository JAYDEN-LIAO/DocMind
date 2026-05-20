"""
DocMind LLM输出解析器
"""
import json
import re
from typing import Optional, Any

from utils.logging import get_logger

logger = get_logger(__name__)


class OutputParser:
    """LLM输出解析器

    解析LLM返回的文本，提取结构化信息
    """

    def __init__(self):
        self.max_retries = 3

    def parse_sub_questions(self, llm_output: str) -> list[dict]:
        """解析子问题列表

        处理LLM可能返回的各种格式：
        1. 纯JSON
        2. Markdown代码块包裹的JSON
        3. 带解释文字的JSON

        Returns:
            子问题列表
        """
        # 尝试清理和提取JSON
        cleaned = self._clean_json_output(llm_output)

        if not cleaned:
            return []

        try:
            result = json.loads(cleaned)
            return result.get("sub_questions", [])
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse sub questions: {e}")
            return []

    def parse_partial_answer(self, llm_output: str) -> str:
        """解析部分答案

        从LLM输出中提取答案文本
        """
        # 简单实现：直接返回文本
        # 实际可能需要从特定格式中提取

        if not llm_output:
            return ""

        # 去掉可能的JSON包装
        cleaned = self._clean_json_output(llm_output)

        try:
            # 尝试解析为JSON
            result = json.loads(cleaned)
            if "answer" in result:
                return result["answer"]
            if "partial_answer" in result:
                return result["partial_answer"]
        except json.JSONDecodeError:
            pass

        # 直接返回文本
        return llm_output.strip()

    def parse_final_answer(self, llm_output: str) -> str:
        """解析最终答案

        从LLM输出中提取最终答案文本
        """
        if not llm_output:
            return ""

        # 尝试JSON解析
        cleaned = self._clean_json_output(llm_output)

        try:
            result = json.loads(cleaned)
            if "final_answer" in result:
                return result["final_answer"]
            if "answer" in result:
                return result["answer"]
        except json.JSONDecodeError:
            pass

        # 如果包含"答案是"这样的模式，提取后面的内容
        answer_match = re.search(r'答案是[：:]?\s*(.+)', llm_output)
        if answer_match:
            return answer_match.group(1).strip()

        return llm_output.strip()

    def _clean_json_output(self, text: str) -> str:
        """清理LLM输出，提取JSON部分"""
        if not text:
            return ""

        text = text.strip()

        # 移除markdown代码块
        if text.startswith("```"):
            # 找到第一个换行后的内容
            lines = text.split("\n", 1)
            if len(lines) > 1:
                text = lines[1]
            if text.endswith("```"):
                text = text[:-3]

        # 移除前后空白
        text = text.strip()

        # 尝试找到JSON开始和结束
        json_start = text.find("{")
        json_end = text.rfind("}")

        if json_start != -1 and json_end != -1 and json_end > json_start:
            return text[json_start:json_end + 1]

        # 如果没有找到JSON，返回原文（可能不是JSON）
        return text

    def extract_json_object(self, text: str, key: str) -> Optional[Any]:
        """从文本中提取特定key的value"""
        cleaned = self._clean_json_output(text)

        try:
            obj = json.loads(cleaned)
            return obj.get(key)
        except json.JSONDecodeError:
            return None

    def try_parse_with_fallback(self, text: str, key: str, default: Any = None) -> Any:
        """尝试解析，失败时返回默认值"""
        result = self.extract_json_object(text, key)
        return result if result is not None else default