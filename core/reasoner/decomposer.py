"""
DocMind 问题分解器
"""
import os
from typing import Optional

from core.reasoner.types import DecomposedQuestion, SubQuestion
from utils.logging import get_logger

logger = get_logger(__name__)


class QuestionDecomposer:
    """问题分解器

    将复杂问题分解为多个子问题，分析依赖关系
    """

    def __init__(self):
        self.max_sub_questions = 5

    def decompose(self, question: str) -> DecomposedQuestion:
        """分解问题

        使用LLM分析问题结构，识别：
        1. 需要多少个子问题
        2. 每个子问题的预期检索类型
        3. 子问题之间的依赖关系

        Args:
            question: 原始问题

        Returns:
            DecomposedQuestion: 分解结果
        """
        try:
            # 调用LLM进行分解
            sub_questions = self._llm_decompose(question)

            return DecomposedQuestion(
                sub_questions=sub_questions,
                original_question=question,
                reasoning_needed=len(sub_questions) > 1
            )

        except Exception as e:
            logger.error(f"Failed to decompose question: {e}")
            # 降级：返回简单单跳
            return DecomposedQuestion(
                sub_questions=[
                    SubQuestion(
                        id=0,
                        text=question,
                        expected_chunk_type="any",
                        depends_on=[]
                    )
                ],
                original_question=question,
                reasoning_needed=False
            )

    def _llm_decompose(self, question: str) -> list[SubQuestion]:
        """使用LLM分解问题

        提示词工程引导LLM输出结构化的子问题列表
        """
        prompt = f"""请分析以下问题，判断是否需要多跳推理，并分解为子问题。

问题：{question}

请以JSON格式输出分析结果：
{{
  "needs_reasoning": true/false,
  "sub_questions": [
    {{
      "id": 0,
      "text": "子问题1文本",
      "expected_chunk_type": "text/table/chart/any",
      "depends_on": []
    }},
    {{
      "id": 1,
      "text": "子问题2文本（依赖子问题0）",
      "expected_chunk_type": "text/table/chart/any",
      "depends_on": [0]
    }}
  ]
}}

规则：
1. 如果问题可以直接从单个文档片段回答，不需要多跳
2. 多跳场景：需要先回答子问题，再用子问题的答案来回答主问题
3. depends_on数组为空表示无依赖，可以并行执行
4. expected_chunk_type指示该子问题期望检索的chunk类型
5. 最多生成{self.max_sub_questions}个子问题

请只输出JSON，不要有其他内容。
"""

        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=os.getenv("LLM_API_KEY"),
                base_url=os.getenv("LLM_API_BASEURL", "https://api.openai.com/v1")
            )

            response = client.chat.completions.create(
                model=os.getenv("LLM_MODEL", "gpt-4o"),
                messages=[
                    {"role": "system", "content": "你是一个专业的问题分解助手。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=1000
            )

            result_text = response.choices[0].message.content

            # 解析JSON
            import json
            result = json.loads(result_text)

            sub_questions = [
                SubQuestion(
                    id=sq["id"],
                    text=sq["text"],
                    expected_chunk_type=sq.get("expected_chunk_type", "any"),
                    depends_on=sq.get("depends_on", [])
                )
                for sq in result.get("sub_questions", [])
            ]

            return sub_questions

        except Exception as e:
            logger.error(f"LLM decomposition failed: {e}")
            # 降级：返回简单单跳
            return [
                SubQuestion(
                    id=0,
                    text=question,
                    expected_chunk_type="any",
                    depends_on=[]
                )
            ]

    def should_use_multihop(self, question: str) -> bool:
        """判断是否需要多跳推理

        启发式规则快速判断：
        - 问题包含"先...再..."、"首先...然后..."
        - 问题询问关系、对比、因果
        - 问题需要综合多个信息
        """
        multi_hop_keywords = [
            "先", "再", "然后", "首先", "其次", "最后",
            "原因", "结果", "所以", "因此",
            "对比", "比较", "区别",
            "关系", "关联",
            "基于", "根据",
            "如果", "那么"
        ]

        for keyword in multi_hop_keywords:
            if keyword in question:
                return True

        return False