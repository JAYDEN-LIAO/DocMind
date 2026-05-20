"""
DocMind 推理执行器
"""
import asyncio
from collections import deque, defaultdict
from typing import Optional

from core.reasoner.types import (
    SubQuestion, ReasoningStep, ReasoningChain, DecomposedQuestion
)
from core.reasoner.decomposer import QuestionDecomposer
from core.reasoner.parser import OutputParser
from core.retriever.fusion import FusionRetriever
from models.query import Citation
from utils.logging import get_logger

logger = get_logger(__name__)


class ReasoningExecutor:
    """推理执行器

    负责执行多跳推理的完整流程
    """

    def __init__(
        self,
        decomposer: QuestionDecomposer,
        fusion_retriever: FusionRetriever
    ):
        self.decomposer = decomposer
        self.fusion_retriever = fusion_retriever
        self.parser = OutputParser()

    async def execute(
        self,
        question: str,
        doc_ids: list[str],
        max_hops: int = 2
    ) -> ReasoningChain:
        """执行多跳推理

        流程：
        1. 问题分解
        2. 拓扑排序
        3. 按依赖顺序执行
        4. 置信度评估
        5. 答案综合

        Args:
            question: 问题
            doc_ids: 文档ID列表
            max_hops: 最大跳数

        Returns:
            ReasoningChain: 推理链
        """
        chain = ReasoningChain(question=question)

        # 1. 问题分解
        decomposed = self.decomposer.decompose(question)
        if not decomposed.sub_questions:
            logger.warning("No sub questions generated, using simple single-hop")
            decomposed.sub_questions = [
                SubQuestion(id=0, text=question, expected_chunk_type="any", depends_on=[])
            ]

        logger.info(f"Decomposed into {len(decomposed.sub_questions)} sub questions")

        # 2. 拓扑排序
        sorted_steps = self._topological_sort(decomposed.sub_questions)

        # 3. 执行推理步骤
        steps = [
            ReasoningStep(sub_question=sq, retrieved_chunks=[], partial_answer="", confidence=0.0, executed=False)
            for sq in decomposed.sub_questions
        ]

        # 按排序顺序执行
        for sorted_sq in sorted_steps:
            step_idx = next((i for i, s in enumerate(steps) if s.sub_question.id == sorted_sq.id), None)
            if step_idx is None:
                continue

            step = steps[step_idx]

            # 检查是否达到最大跳数
            if len([s for s in steps if s.executed]) >= max_hops:
                chain.terminated_reason = "max_hops"
                break

            # 执行步骤
            executed_step = await self._execute_step(step, steps, doc_ids)
            steps[step_idx] = executed_step

            # 检查终止条件
            if self._should_terminate(steps, max_hops):
                chain.terminated_reason = "confidence_threshold"
                break

        # 4. 综合最终答案
        chain.steps = steps
        chain.final_answer = self._synthesize_answer(steps, question)
        chain.total_hops = len([s for s in steps if s.executed])

        return chain

    def _topological_sort(self, sub_questions: list[SubQuestion]) -> list[SubQuestion]:
        """拓扑排序（Kahn算法）

        按依赖关系排序子问题，无依赖的可以并行

        Args:
            sub_questions: 子问题列表

        Returns:
            排好序的子问题列表
        """
        # 构建依赖图
        in_degree = {sq.id: 0 for sq in sub_questions}
        graph = defaultdict(list)

        for sq in sub_questions:
            for dep_id in sq.depends_on:
                if dep_id in in_degree:
                    graph[dep_id].append(sq.id)
                    in_degree[sq.id] += 1

        # 检测循环依赖
        for sq in sub_questions:
            if self._has_cycle(sq.id, graph, set()):
                # 打破循环：移除最后一个依赖
                if sq.depends_on:
                    sq.depends_on.pop()

        # Kahn算法
        queue = deque([id for id, deg in in_degree.items() if deg == 0])
        sorted_ids = []

        while queue:
            node = queue.popleft()
            sorted_ids.append(node)
            for neighbor in graph[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        # 构建返回结果
        id_to_sq = {sq.id: sq for sq in sub_questions}
        return [id_to_sq[id] for id in sorted_ids if id in id_to_sq]

    def _has_cycle(self, node: int, graph: dict, visited: set) -> bool:
        """检测从node开始的循环"""
        if node in visited:
            return True
        visited.add(node)
        for neighbor in graph.get(node, []):
            if self._has_cycle(neighbor, graph, visited):
                return True
        return False

    async def _execute_step(
        self,
        step: ReasoningStep,
        all_steps: list[ReasoningStep],
        doc_ids: list[str]
    ) -> ReasoningStep:
        """执行单个推理步骤

        1. 构建context（包含依赖步骤的答案）
        2. 检索相关chunks
        3. 调用LLM生成部分答案

        Args:
            step: 推理步骤
            all_steps: 所有步骤（用于获取依赖）
            doc_ids: 文档ID

        Returns:
            更新后的步骤
        """
        # 构建context
        context = self._build_context(step.sub_question, all_steps)

        # 检索chunks
        retrieved = self.fusion_retriever.search(
            query=step.sub_question.text,
            doc_ids=doc_ids,
            top_k=5
        )

        step.retrieved_chunks = [
            Citation(
                chunk_id=sc.chunk.chunk_id,
                page=sc.chunk.metadata.page_number if hasattr(sc.chunk.metadata, 'page_number') else 1,
                excerpt=sc.chunk.content[:100],
                score=sc.score
            )
            for sc in retrieved
        ]

        # 调用LLM生成部分答案
        if retrieved:
            partial_answer = await self._generate_partial_answer(
                step.sub_question.text,
                context,
                [c.excerpt for c in step.retrieved_chunks]
            )
            step.partial_answer = partial_answer
            step.confidence = sum(c.score for c in step.retrieved_chunks) / len(step.retrieved_chunks) if step.retrieved_chunks else 0.0
        else:
            step.partial_answer = "无法从文档中找到相关信息"
            step.confidence = 0.0

        step.executed = True
        return step

    def _build_context(self, current_sq: SubQuestion, all_steps: list[ReasoningStep]) -> str:
        """构建传递给当前步骤的context

        格式：
        【上下文】
        之前的子问题及答案：
        - 子问题1的答案：xxx
        - 子问题2的答案：xxx

        当前问题：{current_sq.text}
        """
        if not all_steps:
            return current_sq.text

        context_parts = ["【上下文】", "之前的子问题及答案："]

        for dep_id in current_sq.depends_on:
            dep_step = next((s for s in all_steps if s.sub_question.id == dep_id), None)
            if dep_step and dep_step.executed and dep_step.partial_answer:
                context_parts.append(
                    f"- {dep_step.sub_question.text}：{dep_step.partial_answer}"
                )

        context_parts.append(f"\n当前问题：{current_sq.text}")

        context = "\n".join(context_parts)

        # 截断避免过长（保留最近3个步骤，最多1000字）
        if len(context) > 1000:
            context = context[:1000] + "..."

        return context

    async def _generate_partial_answer(
        self,
        question: str,
        context: str,
        excerpts: list[str]
    ) -> str:
        """调用LLM生成部分答案"""
        prompt = f"""基于以下上下文和检索到的文档片段，回答问题。

上下文：
{context}

检索到的文档片段：
{chr(10).join(f"- {excerpt}" for excerpt in excerpts[:3])}

问题：{question}

请给出简洁、准确的答案。如果检索到的片段不足以回答问题，请说明。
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
                max_tokens=500
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"Failed to generate partial answer: {e}")
            return f"生成答案失败: {str(e)}"

    def _synthesize_answer(self, steps: list[ReasoningStep], original_question: str) -> str:
        """综合所有步骤生成最终答案"""
        if not steps:
            return "无法回答该问题"

        # 如果只有一步，直接返回
        executed_steps = [s for s in steps if s.executed]
        if len(executed_steps) == 1:
            return executed_steps[0].partial_answer

        # 多跳：综合所有答案
        answer_parts = []

        for i, step in enumerate(executed_steps):
            if i == 0:
                answer_parts.append(f"第一步：{step.partial_answer}")
            else:
                answer_parts.append(f"\n第{i+1}步：{step.partial_answer}")

        final_answer = "\n".join(answer_parts)

        # 调用LLM综合（简化版）
        return self._llm_synthesize(final_answer, original_question)

    def _llm_synthesize(self, combined_answer: str, question: str) -> str:
        """使用LLM综合最终答案"""
        prompt = f"""原始问题：{question}

分步回答：
{combined_answer}

请将上面的分步回答综合成一个完整、连贯的答案。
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
                max_tokens=1000
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"Failed to synthesize answer: {e}")
            return combined_answer

    def _should_terminate(self, steps: list[ReasoningStep], max_hops: int) -> bool:
        """判断是否应该终止推理

        终止条件：
        1. 达到最大跳数
        2. 所有已执行步骤的置信度都 > 阈值
        """
        from config import CONFIDENCE_THRESHOLD

        executed = [s for s in steps if s.executed]

        # 条件1：达到最大跳数
        if len(executed) >= max_hops:
            return True

        # 条件2：所有置信度高于阈值
        if executed:
            all_confident = all(s.confidence >= CONFIDENCE_THRESHOLD for s in executed)
            if all_confident and len(executed) >= 1:
                return True

        return False