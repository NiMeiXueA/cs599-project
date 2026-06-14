"""测试模块导入。"""


def test_imports():
    """测试所有模块可以正确导入。"""
    # 数据模型
    from models import Paper, PaperSummary, PaperComparison, ResearchPlan, ResearchReport

    # 状态
    from state import ResearchState, ResearchTask, InputState, OutputState

    # 工具
    from tools import (
        ArxivSearchTool,
        SemanticScholarSearchTool,
        CombinedSearchTool,
        SummarizePaperTool,
        ComparePapersTool,
        ALL_TOOLS,
    )

    # 记忆
    from memory import LongTermMemory, ShortTermMemory, EpisodicMemory, MemorySystem

    # 工作流
    from workflows import create_research_graph, get_graph_description

    # 代理
    from agents import BaseAgent, PlannerAgent, ResearchAgent

    # 提示词
    from prompts import PLANNER_PROMPT, QUERY_EXPANSION_PROMPT, RESEARCHER_PROMPT, REFLECTION_PROMPT

    print("[PASS] All imports successful")


if __name__ == "__main__":
    test_imports()
