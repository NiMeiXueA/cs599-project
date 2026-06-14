"""LangGraph 条件路由定义。"""

from typing import Literal

from state.models import ResearchState
from utils.config import config
from utils.thinking import log_decision

# 硬性上限
MAX_SEARCH_ITERATIONS = 10
MAX_EMPTY_SEARCHES = 3


def should_search_more(state: ResearchState) -> Literal["continue", "proceed"]:
    """判断是否需要继续搜索。

    三层防护：
    1. LLM 反思决定 sufficient=True → 停止
    2. 连续空搜索 >= 3 次 → 强制停止
    3. 总迭代 >= 上限 → 强制停止

    Args:
        state: 当前状态

    Returns:
        路由决策
    """
    sufficient = state.get("sufficient", False)
    iterations = state.get("iterations", 0)
    found_count = len(state.get("found_papers", []))
    empty_count = state.get("empty_search_count", 0)

    # 防护1: LLM 认为信息充足
    if sufficient:
        log_decision("route", "should_search_more → proceed", f"sufficient=True, found={found_count}")
        return "proceed"

    # 防护2: 连续空搜索太多次
    if empty_count >= MAX_EMPTY_SEARCHES:
        log_decision("route", "should_search_more → proceed (force)",
                     f"empty_search_count={empty_count} >= {MAX_EMPTY_SEARCHES}, forcing stop")
        return "proceed"

    # 防护3: 总迭代次数超限
    if iterations >= MAX_SEARCH_ITERATIONS:
        log_decision("route", "should_search_more → proceed (force)",
                     f"iterations={iterations} >= {MAX_SEARCH_ITERATIONS}, forcing stop")
        return "proceed"

    log_decision("route", "should_search_more → continue",
                 f"sufficient={sufficient}, iterations={iterations}/{MAX_SEARCH_ITERATIONS}, "
                 f"empty={empty_count}/{MAX_EMPTY_SEARCHES}, found={found_count}")
    return "continue"


def should_compare(state: ResearchState) -> Literal["summarize", "compare"]:
    """判断是否需要进行总结或对比。

    Args:
        state: 当前状态

    Returns:
        路由决策
    """
    processed_papers = state.get("processed_papers", {})

    # 检查是否所有论文都已详细总结
    needs_summary = any(
        not s.methodology for s in processed_papers.values()
    )

    decision = "summarize" if needs_summary else "compare"
    reason = f"processed {len(processed_papers)} papers, needs_summary={needs_summary}"

    log_decision("route", f"should_compare → {decision}", reason)
    return decision


def should_reflect(state: ResearchState) -> Literal["reflect", "continue"]:
    """判断是否需要进行反思。

    每次搜索+过滤后都进行反思，让 LLM 决定下一步。

    Args:
        state: 当前状态

    Returns:
        路由决策
    """
    iterations = state.get("iterations", 0)
    decision = "reflect"
    reason = f"iterations={iterations}, always reflect for LLM decision"

    log_decision("route", f"should_reflect → {decision}", reason)
    return decision


def should_continue(state: ResearchState) -> Literal["search", "compare", "report"]:
    """根据反思结果决定下一步。

    由反思节点的 LLM 决策驱动，但有硬性上限兜底。

    Args:
        state: 当前状态

    Returns:
        路由决策
    """
    sufficient = state.get("sufficient", False)
    iterations = state.get("iterations", 0)
    empty_count = state.get("empty_search_count", 0)

    # LLM 认为充足 → 报告
    if sufficient:
        log_decision("route", "should_continue → report", f"sufficient=True, iterations={iterations}")
        return "report"

    # 硬性上限兜底 → 强制报告
    if empty_count >= MAX_EMPTY_SEARCHES:
        log_decision("route", "should_continue → report (force)",
                     f"empty_search_count={empty_count} >= {MAX_EMPTY_SEARCHES}")
        return "report"

    if iterations >= MAX_SEARCH_ITERATIONS:
        log_decision("route", "should_continue → report (force)",
                     f"iterations={iterations} >= {MAX_SEARCH_ITERATIONS}")
        return "report"

    # LLM 决定继续搜索
    found_count = len(state.get("found_papers", []))
    log_decision("route", "should_continue → search",
                 f"LLM decided to continue, found={found_count}, iterations={iterations}")
    return "search"
