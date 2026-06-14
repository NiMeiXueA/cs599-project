"""研究代理模块。"""

import asyncio
import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from agents.base import BaseAgent
from agents.planner import PlannerAgent
from memory.retrieval import MemorySystem
from models.schemas import Paper
from prompts.researcher import RESEARCHER_PROMPT
from state.models import ResearchState, ResearchTask
from utils.config import config
from utils.logger import get_logger
from workflows.graph import create_research_graph

logger = get_logger(__name__)


class ResearchAgent(BaseAgent):
    """研究代理 - 主代理，协调整个研究流程。"""

    def __init__(
        self,
        memory_system: MemorySystem | None = None,
        enable_memory: bool = True,
    ):
        """初始化研究代理。

        Args:
            memory_system: 记忆系统实例
            enable_memory: 是否启用记忆功能
        """
        super().__init__()
        self.memory = memory_system or MemorySystem() if enable_memory else None
        self.planner = PlannerAgent(llm=self.llm)
        self.graph = create_research_graph()

    async def run(
        self,
        query: str,
        domain: str | None = None,
        max_papers: int = 20,
        date_range: tuple[str, str] | None = None,
    ) -> dict[str, Any]:
        """执行代理任务 - BaseAgent 抽象方法实现。

        Args:
            query: 研究查询
            domain: 研究领域
            max_papers: 最大论文数
            date_range: 日期范围

        Returns:
            研究结果字典
        """
        return await self.research(query, domain, max_papers, date_range)

    async def astream(
        self,
        query: str,
        domain: str | None = None,
        max_papers: int = 20,
    ):
        """流式执行代理任务 - 覆盖 BaseAgent 默认实现。

        Args:
            query: 研究查询
            domain: 研究领域
            max_papers: 最大论文数

        Yields:
            中间结果更新
        """
        async for update in self.astream_research(query, domain, max_papers):
            yield update

    async def research(
        self,
        query: str,
        domain: str | None = None,
        max_papers: int = 20,
        date_range: tuple[str, str] | None = None,
    ) -> dict[str, Any]:
        """执行研究任务。

        Args:
            query: 研究查询
            domain: 研究领域
            max_papers: 最大论文数
            date_range: 日期范围

        Returns:
            研究结果字典
        """
        start_time = time.time()
        self.logger.info(f"Starting research: {query}")

        # 创建任务
        task = ResearchTask(
            query=query,
            domain=domain,
            max_papers=max_papers,
            date_range=date_range,
        )

        # 获取相关历史
        relevant_history = {}
        if self.memory:
            relevant_history = await self.memory.retrieve_relevant(
                query=query,
                n_results=5,
            )

        # 初始化状态
        initial_state: ResearchState = {
            "task": task,
            "plan": None,
            "messages": [HumanMessage(content=query)],
            "found_papers": [],
            "selected_papers": [],
            "processed_papers": {},
            "relevant_history": relevant_history,
            "memory_system": self.memory,
            "config": config.agent,
            "current_summary": "",
            "comparison_results": [],
            "reflection_notes": [],
            "reflection_result": None,
            "sufficient": False,
            "next_action": "plan",
            "iterations": 0,
            "max_iterations": config.agent.max_iterations,
            "seen_paper_signatures": set(),
            "dedup_stats": {},
            "final_report": None,
            "is_last_step": False,
            "current_thinking": "",
            "empty_search_count": 0,
        }

        try:
            # 执行工作流
            result = await self.graph.ainvoke(initial_state)

            # 计算执行时长
            duration = time.time() - start_time

            # 存储情景记忆
            if self.memory:
                await self.memory.store_episode(
                    task=query,
                    actions=self._extract_actions(result),
                    results={
                        "papers_found": len(result.get("found_papers", [])),
                        "papers_processed": len(result.get("processed_papers", {})),
                        "iterations": result.get("iterations", 0),
                    },
                    papers_accessed=[p.id for p in result.get("selected_papers", [])],
                    duration_seconds=duration,
                )

                # 存储论文到长期记忆
                for paper in result.get("selected_papers", []):
                    summary = result.get("processed_papers", {}).get(paper.id)
                    if summary:
                        await self.memory.store_paper(
                            paper_id=paper.id,
                            content=summary.summary,
                            metadata={
                                "title": paper.title,
                                "authors": paper.authors,
                                "year": paper.year,
                            },
                        )

            self.logger.info(f"Research completed in {duration:.2f}s")

            return {
                "query": query,
                "report": result.get("final_report", ""),
                "papers": result.get("selected_papers", []),
                "papers_found": len(result.get("found_papers", [])),
                "papers_processed": len(result.get("processed_papers", {})),
                "iterations": result.get("iterations", 0),
                "duration": duration,
                "success": True,
            }

        except Exception as e:
            self.logger.error(f"Research failed: {str(e)}", exc_info=True)
            return {
                "query": query,
                "error": str(e),
                "success": False,
                "duration": time.time() - start_time,
            }

    async def astream_research(
        self,
        query: str,
        domain: str | None = None,
        max_papers: int = 20,
    ):
        """流式执行研究任务。

        Args:
            query: 研究查询
            domain: 研究领域
            max_papers: 最大论文数

        Yields:
            中间结果更新
        """
        task = ResearchTask(
            query=query,
            domain=domain,
            max_papers=max_papers,
        )

        relevant_history = {}
        if self.memory:
            relevant_history = await self.memory.retrieve_relevant(query)

        initial_state: ResearchState = {
            "task": task,
            "plan": None,
            "messages": [HumanMessage(content=query)],
            "found_papers": [],
            "selected_papers": [],
            "processed_papers": {},
            "relevant_history": relevant_history,
            "memory_system": self.memory,
            "config": config.agent,
            "current_summary": "",
            "comparison_results": [],
            "reflection_notes": [],
            "reflection_result": None,
            "sufficient": False,
            "next_action": "plan",
            "iterations": 0,
            "max_iterations": config.agent.max_iterations,
            "seen_paper_signatures": set(),
            "dedup_stats": {},
            "final_report": None,
            "is_last_step": False,
            "current_thinking": "",
            "empty_search_count": 0,
        }

        final_state = None

        # 使用 astream 获取流式更新
        async for event in self.graph.astream(initial_state):
            if isinstance(event, dict):
                for node_name, node_state in event.items():
                    if node_name == "__end__":
                        final_state = node_state
                        logger.info(f"Graph __end__ reached")
                        continue

                    # 实时推送思考过程
                    thinking = node_state.get("current_thinking", "") if isinstance(node_state, dict) else ""
                    if thinking:
                        yield {
                            "stage": "thinking",
                            "thinking": thinking,
                            "node": node_name,
                        }

                    if node_name in ("search", "filter", "read", "summarize", "compare", "reflect", "planner"):
                        yield {
                            "stage": node_name,
                            "state": node_state,
                        }

                        # 为 read 和 summarize 阶段添加额外的论文详情
                        if node_name in ("read", "summarize") and isinstance(node_state, dict):
                            selected_papers = node_state.get("selected_papers", [])
                            processed_ids = set(node_state.get("processed_papers", {}).keys())
                            processing = [p for p in selected_papers if p.id not in processed_ids][:5]
                            if processing:
                                yield {
                                    "stage": f"{node_name}_papers",
                                    "papers": [
                                        {
                                            "id": p.id,
                                            "title": p.title,
                                            "venue": p.venue,
                                            "year": p.year,
                                            "rating": p.metadata.get("journal_rating"),
                                            "url": p.url,
                                            "has_full_text": p.has_full_text,
                                        }
                                        for p in processing
                                    ],
                                }
            else:
                logger.info(f"Event type: {type(event)}, content: {event}")

        # 使用最终状态生成报告（不再重复 ainvoke）
        if final_state:
            report = final_state.get("final_report")
            papers = final_state.get("selected_papers", [])

            # 如果 final_state 没有 final_report，说明 report_node 的结果在流中
            if not report:
                # 从流中获取的最终状态可能不完整，尝试获取
                logger.warning("No final_report in end state, using ainvoke as fallback")
                fallback = await self.graph.ainvoke(initial_state)
                report = fallback.get("final_report", "")
                papers = fallback.get("selected_papers", [])

            yield {
                "stage": "complete",
                "report": report,
                "papers": papers,
            }
        else:
            # 兜底：如果流没有正确结束
            logger.warning("No final_state received, using ainvoke as fallback")
            fallback = await self.graph.ainvoke(initial_state)
            yield {
                "stage": "complete",
                "report": fallback.get("final_report", ""),
                "papers": fallback.get("selected_papers", []),
            }

    def _extract_actions(self, result: dict[str, Any]) -> list[dict[str, Any]]:
        """从结果中提取操作记录。

        Args:
            result: 工作流结果

        Returns:
            操作列表
        """
        actions = []

        messages = result.get("messages", [])
        for msg in messages:
            if isinstance(msg, AIMessage):
                actions.append({
                    "type": "message",
                    "content": msg.content[:200],
                })

        return actions

    async def get_statistics(self) -> dict[str, Any]:
        """获取代理统计信息。

        Returns:
            统计信息字典
        """
        stats = {
            "memory_enabled": self.memory is not None,
        }

        if self.memory:
            stats["memory"] = await self.memory.get_statistics()

        return stats
