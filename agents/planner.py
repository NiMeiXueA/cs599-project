"""规划代理模块。"""

from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from agents.base import BaseAgent
from models.schemas import ResearchPlan
from prompts.planner import PLANNER_PROMPT
from prompts.researcher import RESEARCHER_PROMPT
from state.models import ResearchTask
from utils.logger import get_logger

logger = get_logger(__name__)


class PlannerAgent(BaseAgent):
    """规划代理 - 负责制定研究计划。"""

    async def run(
        self,
        task: ResearchTask,
        relevant_history: dict[str, Any] | None = None,
    ) -> ResearchPlan:
        """制定研究计划。

        Args:
            task: 研究任务
            relevant_history: 相关历史记录

        Returns:
            研究计划
        """
        self.logger.info(f"Planning for task: {task.query}")

        # 构建历史上下文
        history_context = self._format_history(relevant_history or {})

        # 构建消息
        messages = [
            SystemMessage(content=RESEARCHER_PROMPT),
            SystemMessage(content=PLANNER_PROMPT),
            HumanMessage(
                content=f"""请为以下研究任务制定计划:

**研究查询**: {task.query}
**研究领域**: {task.domain or '未指定'}
**目标论文数**: {task.max_papers}
**年份范围**: {task.date_range or '不限'}

{history_context}

请制定详细的研究计划，包括:
1. 子主题分解
2. 搜索查询序列
3. 需要关注的方面
4. 预估步骤数"""
            ),
        ]

        # 调用 LLM
        response = await self.llm.ainvoke(messages)
        plan_text = response.content

        # 解析计划 (简化版)
        plan = self._parse_plan(task.query, task.max_papers, plan_text)

        self.logger.info(f"Created plan with {len(plan.search_queries)} queries")
        return plan

    def _format_history(self, history: dict[str, Any]) -> str:
        """格式化历史记录。

        Args:
            history: 历史记录

        Returns:
            格式化的历史文本
        """
        if not history:
            return ""

        parts = []

        if history.get("long_term"):
            parts.append(f"## 相关历史论文 ({len(history['long_term'])} 条)")
            for item in history["long_term"][:3]:
                content = item.get("content", "")[:100]
                parts.append(f"- {content}...")

        if history.get("episodic"):
            parts.append(f"\n## 相关任务历史 ({len(history['episodic'])} 条)")
            for item in history["episodic"][:3]:
                task = item.get("task", "")[:100]
                parts.append(f"- {task}...")

        return "\n".join(parts) if parts else ""

    def _parse_plan(self, query: str, max_papers: int, text: str) -> ResearchPlan:
        """解析 LLM 返回的计划文本。

        Args:
            query: 原始查询
            max_papers: 最大论文数
            text: 计划文本

        Returns:
            结构化计划对象
        """
        # 简化解析 - 实际可以用更复杂的 NLP
        subtopics = []
        search_queries = [query]  # 至少包含原始查询

        # 尝试提取搜索查询
        lines = text.split("\n")
        current_section = None

        for line in lines:
            line = line.strip()
            if "搜索" in line and "查询" in line:
                current_section = "queries"
            elif current_section == "queries" and line:
                if line.startswith(("-", "*", "•", "1.", "2.", "3.", "4.", "5.")):
                    query_candidate = line.lstrip("-*•0123456789.)").strip()
                    if query_candidate and query_candidate not in search_queries:
                        search_queries.append(query_candidate)
                elif not line.startswith("#"):
                    current_section = None

        # 限制查询数量
        search_queries = search_queries[:5]

        return ResearchPlan(
            query=query,
            subtopics=subtopics,
            search_queries=search_queries,
            target_paper_count=max_papers,
            aspects_to_cover=[],
            estimated_steps=len(search_queries) + 2,
        )
