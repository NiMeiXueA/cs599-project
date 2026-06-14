"""LangGraph 主工作流图。"""

from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from state.models import ResearchState
from workflows.edges import should_compare, should_continue, should_reflect, should_search_more
from workflows.nodes import (
    compare_node,
    filter_node,
    planner_node,
    query_expansion_node,
    read_node,
    reflection_node,
    report_node,
    search_node,
    summarize_node,
)

# 工具节点
tools_node = ToolNode([])


def create_research_graph() -> StateGraph:
    """构建研究代理工作流图。

    Returns:
        编译后的状态图
    """
    graph = StateGraph(ResearchState)

    # 添加节点
    graph.add_node("planner", planner_node)
    graph.add_node("query_expansion", query_expansion_node)
    graph.add_node("search", search_node)
    graph.add_node("filter", filter_node)
    graph.add_node("read", read_node)
    graph.add_node("summarize", summarize_node)
    graph.add_node("compare", compare_node)
    graph.add_node("reflect", reflection_node)
    graph.add_node("report", report_node)

    # 设置入口
    graph.set_entry_point("planner")
    graph.add_edge("planner", "query_expansion")
    graph.add_edge("query_expansion", "search")
    graph.add_edge("search", "filter")

    # filter -> 根据反思结果决定继续搜索或进入阅读
    graph.add_conditional_edges(
        "filter",
        should_search_more,
        {
            "continue": "search",
            "proceed": "read",
        },
    )

    # read -> 总结或对比
    graph.add_conditional_edges(
        "read",
        should_compare,
        {
            "summarize": "summarize",
            "compare": "compare",
        },
    )

    # summarize -> 反思（每次都反思，让 LLM 决策）
    graph.add_conditional_edges(
        "summarize",
        should_reflect,
        {
            "reflect": "reflect",
            "continue": "compare",
        },
    )

    graph.add_edge("compare", "reflect")

    # reflect -> 根据 LLM 决策搜索/报告
    graph.add_conditional_edges(
        "reflect",
        should_continue,
        {
            "search": "search",
            "compare": "compare",
            "report": "report",
        },
    )

    graph.add_edge("report", END)

    return graph.compile()


def get_graph_description() -> str:
    """获取工作流图描述。

    Returns:
        图描述文本
    """
    return """
研究代理工作流图 (LLM 动态决策):

┌─────────┐
│ Planner │ ──> 制定研究计划 (LLM)
└────┬────┘
     │
     ▼
┌─────────┐
│ Search  │ ──> 搜索论文 (动态数量)
└────┬────┘
     │
     ▼
┌─────────┐
│ Filter  │ ──> 过滤选择论文
└────┬────┘
     │
     ├─────────────┐
     │             │
     ▼             │
┌─────────┐        │
│   Read  │ ──> 获取论文详情
└────┬────┘
     │
     ├─────────────┐
     │             │
     ▼             │
┌───────────┐      │
│ Summarize │      │
└─────┬─────┘      │
      │            │
      ├─────┬──────┘
      │     │
      ▼     ▼
┌─────────┐
│ Compare │ ──> 对比论文
└────┬────┘
     │
     ▼
┌───────────┐
│ Reflect   │ ──> LLM 自主决策 (继续/停止)
└─────┬─────┘
      │
      ├─────────┐
      │         │
      ▼         ▼
    Search    Report
      │         │
      └─────────┘
            │
            ▼
          ┌───────┐
          │  END  │
          └───────┘
"""
