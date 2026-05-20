"""
DocMind 答案综合器
"""
from typing import List

from core.reasoner.types import ReasoningStep, ReasoningChain
from utils.logging import get_logger

logger = get_logger(__name__)


class AnswerSynthesizer:
    """答案综合器

    将多个推理步骤的答案综合成最终答案
    """

    def __init__(self):
        self.max_final_answer_length = 2000

    def synthesize(
        self,
        steps: List[ReasoningStep],
        question: str,
        use_llm: bool = True
    ) -> str:
        """综合答案

        Args:
            steps: 推理步骤列表
            question: 原始问题
            use_llm: 是否使用LLM进行综合

        Returns:
            最终答案文本
        """
        executed_steps = [s for s in steps if s.executed and s.partial_answer]

        if not executed_steps:
            return "无法从文档中找到相关信息来回答该问题。"

        # 单跳：直接返回
        if len(executed_steps) == 1:
            return executed_steps[0].partial_answer

        # 多跳：综合多个答案
        if use_llm:
            return self._llm_synthesize(executed_steps, question)
        else:
            return self._simple_synthesize(executed_steps)

    def _simple_synthesize(self, steps: List[ReasoningStep]) -> str:
        """简单综合（不用LLM）"""
        answer_parts = []

        for i, step in enumerate(steps):
            step_text = f"第{i + 1}步回答：{step.partial_answer}"
            answer_parts.append(step_text)

        return "\n\n".join(answer_parts)

    def _llm_synthesize(self, steps: List[ReasoningStep], question: str) -> str:
        """使用LLM综合答案"""
        prompt = f"""原始问题：{question}

分步推理结果：
"""

        for i, step in enumerate(steps):
            prompt += f"\n步骤{i + 1}：{step.partial_answer}"

        prompt += """

请将上面的分步推理结果综合成一个完整、连贯的答案。
要求：
1. 整合所有有价值的信息
2. 去除冗余和重复
3. 保持逻辑连贯
4. 答案应该直接回答原始问题

请只输出综合后的答案，不要有其他解释。
"""

        try:
            import os
            from openai import OpenAI

            client = OpenAI(
                api_key=os.getenv("LLM_API_KEY"),
                base_url=os.getenv("LLM_API_BASEURL", "https://api.openai.com/v1")
            )

            response = client.chat.completions.create(
                model=os.getenv("LLM_MODEL", "gpt-4o"),
                messages=[
                    {"role": "system", "content": "你是一个专业的文档问答助手。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=self.max_final_answer_length
            )

            answer = response.choices[0].message.content

            # 截断超长答案
            if len(answer) > self.max_final_answer_length:
                answer = answer[:self.max_final_answer_length] + "..."

            return answer

        except Exception as e:
            logger.error(f"LLM synthesis failed: {e}")
            return self._simple_synthesize(steps)

    def format_citations(self, steps: List[ReasoningStep]) -> str:
        """格式化引用来源"""
        all_citations = []

        for step in steps:
            for citation in step.retrieved_chunks:
                all_citations.append(
                    f"- [{citation.chunk_id}] page {citation.page}: {citation.excerpt[:50]}..."
                )

        if not all_citations:
            return "（未找到具体引用）"

        return "\n".join(all_citations[:10])  # 最多10个引用