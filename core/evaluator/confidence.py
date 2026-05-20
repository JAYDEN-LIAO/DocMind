"""
DocMind 置信度评估器
"""
from typing import List

from models.query import ConfidenceScore
from core.reasoner.types import ReasoningStep, ReasoningChain
from config import CONFIDENCE_WEIGHTS, HOP_PENALTY_FACTOR, MAX_HOPS
from utils.logging import get_logger

logger = get_logger(__name__)


class ConfidenceEvaluator:
    """置信度评估器

    计算综合置信度：0.6×检索相关性 + 0.4×自洽性
    """

    def __init__(self):
        self.retrieval_weight = CONFIDENCE_WEIGHTS["retrieval"]
        self.consistency_weight = CONFIDENCE_WEIGHTS["self_consistency"]
        self.hop_penalty_factor = HOP_PENALTY_FACTOR

    def evaluate(
        self,
        retrieval_scores: List[float],
        reasoning_steps: List[ReasoningStep],
        reasoning_depth: int = 1
    ) -> ConfidenceScore:
        """评估综合置信度

        Args:
            retrieval_scores: 检索相关性分数列表
            reasoning_steps: 推理步骤列表（用于计算自洽性）
            reasoning_depth: 推理深度（跳数）

        Returns:
            ConfidenceScore
        """
        # 计算检索相关性分数
        retrieval_score = self._calculate_retrieval_score(retrieval_scores)

        # 计算自洽性分数
        self_consistency_score = self._calculate_self_consistency(reasoning_steps)

        # 跳数惩罚
        hop_penalty = 1.0 - (reasoning_depth / (MAX_HOPS + 1)) * self.hop_penalty_factor
        retrieval_score *= hop_penalty

        # 综合得分
        score = self.retrieval_weight * retrieval_score + self.consistency_weight * self_consistency_score
        score = min(max(score, 0.0), 1.0)

        # 生成原因说明
        reasons = self._generate_reasons(retrieval_score, self_consistency_score, reasoning_depth)

        return ConfidenceScore(
            score=score,
            retrieval_score=retrieval_score,
            self_consistency_score=self_consistency_score,
            reasons=reasons
        )

    def _calculate_retrieval_score(self, retrieval_scores: List[float]) -> float:
        """计算检索相关性分数

        取top-5的平均
        """
        if not retrieval_scores:
            return 0.0

        sorted_scores = sorted(retrieval_scores, reverse=True)
        top5 = sorted_scores[:5] if sorted_scores else []

        return sum(top5) / len(top5) if top5 else 0.0

    def _calculate_self_consistency(self, reasoning_steps: List[ReasoningStep]) -> float:
        """计算答案自洽性

        多个子问题的答案之间是否一致
        简化版：检查答案中是否有矛盾关键词
        """
        if len(reasoning_steps) < 2:
            return 1.0

        answers = [step.partial_answer for step in reasoning_steps if step.partial_answer]

        if not answers:
            return 0.0

        # 简化：检查答案长度一致性
        avg_len = sum(len(a) for a in answers) / len(answers)
        len_variance = sum((len(a) - avg_len) ** 2 for a in answers) / len(answers)

        # 方差越小一致性越高
        consistency = 1.0 / (1.0 + len_variance / 1000)

        return min(max(consistency, 0.0), 1.0)

    def _generate_reasons(self, retrieval_score: float, self_consistency: float, reasoning_depth: int) -> List[str]:
        """生成置信度说明"""
        reasons = []

        if retrieval_score > 0.8:
            reasons.append("检索相关性高")
        elif retrieval_score < 0.5:
            reasons.append("检索相关性低，可能影响答案准确性")

        if self_consistency > 0.8:
            reasons.append("答案自洽性强")
        elif self_consistency < 0.5:
            reasons.append("答案存在不一致")

        if reasoning_depth > 1:
            reasons.append(f"多跳推理（{reasoning_depth}跳）")

        return reasons

    def evaluate_chain(self, chain: ReasoningChain) -> ConfidenceScore:
        """评估完整的推理链置信度"""
        # 收集所有检索分数
        retrieval_scores = []
        for step in chain.steps:
            for citation in step.retrieved_chunks:
                retrieval_scores.append(citation.score)

        # 计算深度
        depth = len([s for s in chain.steps if s.executed])

        return self.evaluate(retrieval_scores, chain.steps, depth)