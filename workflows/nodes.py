"""LangGraph 节点定义。"""

from typing import Any, Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from rich.console import Console

from models.schemas import Paper, PaperComparison, PaperSummary, ResearchPlan, ReflectionResult, ResearchReport
from utils.display import (
    display_paper_detail,
    display_paper_list,
    display_processing_progress,
    display_summary_stage,
    log_paper_details,
)
from prompts.planner import PLANNER_PROMPT
from prompts.query_expansion import QUERY_EXPANSION_PROMPT
from prompts.reflection import REFLECTION_PROMPT
from prompts.researcher import RESEARCHER_PROMPT
from state.models import ResearchState, ResearchTask
from tools.comparison import ComparePapersInput, ComparePapersTool
from tools.query_expansion import QueryExpansionInput, QueryExpansionTool
from tools.search import ArxivSearchTool, CombinedSearchTool, SearchPapersInput
from tools.summarization import SummarizePaperInput, SummarizePaperTool
from utils.config import config
from utils.deduplication import PaperDeduplicator
from utils.logger import get_logger
from utils.similarity import normalize_citation, rank_papers_by_relevance
from utils.thinking import log_decision, log_thinking

logger = get_logger(__name__)
console = Console()


def _get_llm():
    """获取 LLM 实例。"""
    if config.llm.provider == "anthropic":
        kwargs = {
            "model": config.llm.model,
            "temperature": config.llm.temperature,
            "max_tokens": config.llm.max_tokens,
            "api_key": config.llm.get_api_key(),
        }
        # 启用 extended thinking（需要 Claude 3.7+）
        if config.logging.show_thinking:
            kwargs["thinking"] = {"type": "enabled", "budget_tokens": 8000}
        return ChatAnthropic(**kwargs)
    else:
        return ChatOpenAI(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
            base_url=config.llm.base_url or "https://api.deepseek.com",
        )


def _log_thinking_if_present(response, stage: str) -> None:
    """解析并记录响应中的 thinking 内容。

    Args:
        response: LLM 响应对象
        stage: 思考阶段名称
    """
    if not config.logging.show_thinking:
        return

    content = response.content
    thinking_text = None

    # 处理 list 格式的内容（extended thinking 返回格式）
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "thinking":
                thinking_text = block.get("thinking", "")
                break

    # 处理带 <thinking> 标签的文本（system prompt 方案）
    if not thinking_text and isinstance(content, str):
        if "<thinking>" in content:
            start = content.find("<thinking>") + len("<thinking>")
            end = content.find("</thinking>")
            if end > start:
                thinking_text = content[start:end].strip()

    if thinking_text:
        # 简洁输出，每行最多 80 字符
        for line in thinking_text.split("\n"):
            line = line.strip()
            if line:
                log_thinking(stage, line[:80])


def _extract_thinking(response) -> str:
    """从 LLM 响应中提取思考内容。

    Args:
        response: LLM 响应对象

    Returns:
        思考内容文本，如果没有则返回空字符串
    """
    content = response.content
    thinking_text = ""

    # 处理 list 格式（extended thinking）
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "thinking":
                thinking_text = block.get("thinking", "")
                break

    # 处理 <thinking> 标签
    if not thinking_text and isinstance(content, str):
        if "<thinking>" in content:
            start = content.find("<thinking>") + len("<thinking>")
            end = content.find("</thinking>")
            if end > start:
                thinking_text = content[start:end].strip()

    return thinking_text


async def planner_node(state: ResearchState) -> dict[str, Any]:
    """规划器节点 - 分析任务并制定研究计划。"""
    logger.info(f"Planning research for: {state['task'].query}")
    log_decision("planner", "开始", f"query: {state['task'].query[:50]}...")

    llm = _get_llm()

    # 获取相关历史
    relevant_history = state.get("relevant_history", [])

    # 构建历史上下文
    history_context = ""
    if relevant_history.get("long_term"):
        history_context += f"## 相关长期记忆 ({len(relevant_history['long_term'])} 条)\n"
        for item in relevant_history["long_term"][:3]:
            history_context += f"- {item.get('content', '')[:100]}...\n"

    if relevant_history.get("episodic"):
        history_context += f"\n## 相关任务历史 ({len(relevant_history['episodic'])} 条)\n"
        for item in relevant_history["episodic"][:3]:
            history_context += f"- {item.get('task', '')[:100]}...\n"

    messages = [
        SystemMessage(content=RESEARCHER_PROMPT),
        SystemMessage(content=PLANNER_PROMPT),
        HumanMessage(
            content=f"""请为以下研究任务制定计划:

**研究查询**: {state['task'].query}
**研究领域**: {state['task'].domain or '未指定'}
**目标论文数**: {state['task'].max_papers or config.agent.target_papers}

{history_context}

请制定详细的研究计划。"""
        ),
    ]

    response = await llm.ainvoke(messages)

    # 解析 thinking 内容
    _log_thinking_if_present(response, "Planner")
    thinking_text = _extract_thinking(response)

    # 解析计划 (简化版，实际可以用更复杂的解析)
    plan_text = response.content if isinstance(response.content, str) else str(response.content)

    # 创建 Plan 对象
    plan = ResearchPlan(
        query=state["task"].query,
        subtopics=[],
        search_queries=[state["task"].query],  # 初始查询
        target_paper_count=state["task"].max_papers or config.agent.target_papers,
        aspects_to_cover=[],
    )

    logger.info(f"Created plan with {len(plan.search_queries)} search queries")
    log_decision("planner", "完成", f"plan created with {len(plan.search_queries)} queries")

    return {
        "plan": plan,
        "messages": [response],
        "next_action": "query_expansion",
        "current_thinking": f"[规划] {thinking_text[:300] if thinking_text else plan_text[:300]}",
    }


async def query_expansion_node(state: ResearchState) -> dict[str, Any]:
    """查询扩展节点 - 使用 LLM 生成多样化的搜索关键词。

    如果启用了查询扩展，此节点会：
    1. 使用 QueryExpansionTool 生成多种策略的搜索词
    2. 将扩展后的查询添加到 plan.search_queries 中
    3. 初始化会话内去重状态
    """
    logger.info("Expanding search queries")
    log_decision("query_expansion", "开始")

    plan = state.get("plan")
    if not plan:
        return {"next_action": "search"}

    # 如果未启用查询扩展，直接跳过
    if not config.agent.enable_query_expansion:
        logger.info("Query expansion disabled, skipping")
        return {"next_action": "search"}

    try:
        # 调用查询扩展工具
        expanded = await QueryExpansionTool.run(
            QueryExpansionInput(
                query=state["task"].query,
                domain=state["task"].domain,
                max_expansions=config.agent.max_expanded_queries,
            )
        )

        # 合并原始查询和扩展查询
        all_queries = [state["task"].query] + expanded.expanded_queries

        # 更新 plan
        updated_plan = plan.model_copy(update={"search_queries": all_queries})

        logger.info(
            f"Expanded {len(expanded.expanded_queries)} queries: {', '.join(expanded.expanded_queries)}"
        )
        log_decision("query_expansion", "完成", f"generated {len(all_queries)} total queries")

        return {
            "plan": updated_plan,
            "messages": [
                AIMessage(
                    content=f"已生成 {len(expanded.expanded_queries)} 个扩展搜索词，"
                    f"策略: {', '.join(expanded.categories.keys())}"
                )
            ],
            "next_action": "search",
        }

    except Exception as e:
        logger.error(f"Error expanding queries: {e}")
        # 扩展失败时继续使用原始查询
        return {"next_action": "search"}


async def search_node(state: ResearchState) -> dict[str, Any]:
    """搜索节点 - 执行论文搜索。

    使用 plan.search_queries 中的查询词，这些查询词由 planner_node 初始化，
    并由 query_expansion_node 扩展，reflection_node 动态添加新的搜索方向。

    去重策略：
    1. 使用 PaperDeduplicator 进行多层级去重
    2. 维护会话内 seen_paper_signatures 避免重复
    """
    logger.info(f"Searching papers (iteration {state['iterations']})")
    log_decision("search", "开始", f"iteration {state['iterations']}")

    plan = state.get("plan")
    if not plan:
        return {"next_action": "report"}

    # 获取当前搜索词（从 plan.search_queries 中按迭代次数选择）
    search_queries = plan.search_queries
    if not search_queries:
        return {"next_action": "report"}

    # 使用当前迭代次数对应的搜索词
    search_query = search_queries[min(state["iterations"], len(search_queries) - 1)]

    # 动态论文数量：从反思结果中获取建议值
    reflection_result = state.get("reflection_result")
    papers_per_search = config.agent.papers_per_search
    if reflection_result and hasattr(reflection_result, 'next_query'):
        # 从 reflection_notes 中解析 papers_per_search
        notes = state.get("reflection_notes", [])
        if notes:
            import re
            last_note = notes[-1]
            match = re.search(r'"papers_per_search"\s*:\s*(\d+)', last_note)
            if match:
                papers_per_search = min(int(match.group(1)), 20)

    # 执行搜索（使用所有免费数据源）
    papers = await CombinedSearchTool.run(
        SearchPapersInput(
            query=search_query,
            max_results=papers_per_search,
            source="all_free",
        )
    )

    logger.info(f"Found {len(papers)} papers for query: {search_query}")

    # 获取会话内已见论文签名
    seen_signatures = state.get("seen_paper_signatures", set())

    # 使用 PaperDeduplicator 过滤已见论文
    if config.agent.enable_cross_source_dedup and seen_signatures:
        papers = PaperDeduplicator.filter_by_signatures(papers, seen_signatures)

    # 对新论文进行去重
    unique_papers, dedup_stats = PaperDeduplicator.deduplicate_papers(
        papers,
        fuzzy_threshold=config.agent.fuzzy_dedup_threshold,
    )

    # 更新已见签名集合
    new_signatures = PaperDeduplicator.extract_signatures(unique_papers)
    updated_signatures = seen_signatures | new_signatures

    # 合并到已找到的论文列表
    existing_papers = state.get("found_papers", [])
    all_papers = existing_papers + unique_papers

    # 更新去重统计
    current_stats = state.get("dedup_stats", {})
    updated_stats = {
        "total_found": current_stats.get("total_found", 0) + len(papers),
        "unique_papers": current_stats.get("unique_papers", 0) + len(unique_papers),
        "duplicates_removed": current_stats.get("duplicates_removed", 0)
        + dedup_stats.get("duplicates", 0),
        "already_seen": current_stats.get("already_seen", 0) + (len(papers) - len(unique_papers)),
    }

    logger.info(
        f"Search complete: {len(unique_papers)} new unique papers, "
        f"{len(papers) - len(unique_papers)} filtered"
    )
    log_decision("search", "完成", f"found {len(unique_papers)} new unique papers")

    # 追踪空搜索次数
    empty_count = state.get("empty_search_count", 0)
    if len(unique_papers) == 0:
        empty_count += 1
        logger.warning(f"Empty search #{empty_count}: no new papers for query: {search_query}")
    else:
        empty_count = 0  # 找到论文则重置计数

    return {
        "found_papers": all_papers,
        "seen_paper_signatures": updated_signatures,
        "dedup_stats": updated_stats,
        "empty_search_count": empty_count,
        "messages": [AIMessage(content=f"搜索完成，找到 {len(unique_papers)} 篇新论文")],
        "next_action": "filter",
    }


async def filter_node(state: ResearchState) -> dict[str, Any]:
    """过滤节点 - 选择最相关的论文。

    采用语义相似度过滤 + 引用次数混合排序策略。
    """
    logger.info("Filtering papers")
    found_papers = state.get("found_papers", [])
    memory_system = state.get("memory_system")
    config_obj = state.get("config") or config.agent

    log_decision("filter", "开始", f"filtering {len(found_papers)} papers")

    # 获取语义过滤配置
    enable_semantic = getattr(config_obj, 'enable_semantic_filtering', True)
    sem_weight = getattr(config_obj, 'semantic_relevance_weight', 0.7)
    cit_weight = getattr(config_obj, 'citation_count_weight', 0.3)
    min_threshold = getattr(config_obj, 'min_relevance_threshold', 0.3)

    selected = found_papers

    # 如果启用语义过滤且有 memory_system，使用语义相似度排序
    if enable_semantic and memory_system and found_papers:
        query = state["task"].query
        ranked = rank_papers_by_relevance(query, found_papers, memory_system)

        # 过滤低相关性论文
        filtered = [(p, s) for p, s in ranked if s >= min_threshold]

        if filtered:
            # 混合排序：相似度 + 归一化引用数
            def combined_score(item):
                paper, similarity = item
                cit_norm = normalize_citation(paper.citation_count)
                return sem_weight * similarity + cit_weight * cit_norm

            filtered.sort(key=combined_score, reverse=True)
            selected = [p for p, _ in filtered]

            # 记录相似度统计
            avg_similarity = sum(s for _, s in filtered) / len(filtered)
            logger.info(f"Semantic filtering: avg similarity={avg_similarity:.3f}, threshold={min_threshold}")
        else:
            # 如果所有论文都被过滤掉，回退到原始列表
            logger.warning(f"All papers filtered below threshold {min_threshold}, using original list")
            selected = found_papers
    else:
        # 回退到仅按引用次数排序
        if found_papers:
            selected = sorted(
                found_papers,
                key=lambda p: p.citation_count or 0,
                reverse=True,
            )

    # 递增迭代计数（每次过滤后）
    iterations = state.get("iterations", 0) + 1

    logger.info(f"Selected {len(selected)} papers, iterations: {iterations}")
    log_decision("filter", "完成", f"selected {len(selected)} papers")

    return {
        "selected_papers": selected,
        "sufficient": False,  # 不再使用 sufficient 判断
        "iterations": iterations,
        "messages": [AIMessage(content=f"已选择 {len(selected)} 篇论文进行深入分析")],
    }


async def read_node(state: ResearchState) -> dict[str, Any]:
    """读取节点 - 获取论文详情。"""
    logger.info("Reading paper details")

    selected_papers = state.get("selected_papers", [])
    processed_ids = set(state.get("processed_papers", {}).keys())

    # 找出未处理的论文
    unprocessed = [p for p in selected_papers if p.id not in processed_ids]

    if not unprocessed:
        return {
            "messages": [AIMessage(content="所有论文已处理")],
            "next_action": "compare",
        }

    # 限制每次处理的数量
    to_process = unprocessed[:5]

    # 显示论文列表表格
    console.print("\n[bold cyan]📚 准备读取论文详情[/bold cyan]")
    display_paper_list(to_process, title=f"待读取论文 ({len(to_process)} 篇)")

    processed_papers = state.get("processed_papers", {}).copy()

    for idx, paper in enumerate(to_process, 1):
        # 显示当前处理的论文详情
        display_processing_progress(idx, len(to_process), paper.title, "读取中")
        display_paper_detail(paper)
        log_paper_details(paper, "reading")

        # 创建基础总结
        summary = PaperSummary(
            paper_id=paper.id,
            summary=f"**标题**: {paper.title}\n\n**摘要**: {paper.abstract or '暂无摘要'}",
            key_contributions=[],
            methodology="",
            results="",
            limitations=[],
        )
        processed_papers[paper.id] = summary

    logger.info(f"Processed {len(to_process)} papers")
    console.print(f"[green]✓[/green] 已完成 {len(to_process)} 篇论文详情读取\n")

    return {
        "processed_papers": processed_papers,
        "messages": [AIMessage(content=f"已读取 {len(to_process)} 篇论文详情")],
        "next_action": "summarize",
    }


async def summarize_node(state: ResearchState) -> dict[str, Any]:
    """总结节点 - 使用 LLM 总结论文。"""
    logger.info("Summarizing papers")

    processed_papers = state.get("processed_papers", {})
    selected_papers = state.get("selected_papers", [])

    # 找出需要详细总结的论文 (总结为空的)
    needs_summarization = [
        (pid, next((p for p in selected_papers if p.id == pid), None))
        for pid, summary in processed_papers.items()
        if not summary.key_contributions  # 简单判断是否已总结
    ]

    if not needs_summarization:
        return {
            "messages": [AIMessage(content="所有论文已总结")],
            "next_action": "compare",
        }

    # 限制每次总结数量
    to_summarize = [(pid, paper) for pid, paper in needs_summarization[:3] if paper]

    # 显示总结阶段信息
    has_full_text = any(p.has_full_text for _, p in to_summarize if p)
    display_summary_stage(len(to_summarize), has_full_text)

    from tools.summarization import SummarizePaperTool

    new_processed = processed_papers.copy()

    for idx, (paper_id, paper) in enumerate(to_summarize, 1):
        try:
            display_processing_progress(idx, len(to_summarize), paper.title, "总结中")
            log_paper_details(paper, "summarizing")

            # 使用全文或摘要
            content = paper.full_text if paper.has_full_text else paper.abstract
            if not content:
                content = paper.abstract

            summary = await SummarizePaperTool.run(
                SummarizePaperInput(
                    paper_id=paper.id,
                    title=paper.title,
                    abstract=content[:10000],  # 限制长度避免超长
                    authors=paper.authors,
                )
            )
            new_processed[paper_id] = summary
            console.print(f"[green]✓[/green] 完成: {paper.title[:50]}...")
        except Exception as e:
            logger.error(f"Error summarizing {paper_id}: {e}")
            console.print(f"[red]✗[/red] 总结失败: {paper.title[:50]}... - {e}")

    logger.info(f"Summarized {len(to_summarize)} papers")
    console.print(f"[green]✓[/green] 已完成 {len(to_summarize)} 篇论文总结\n")

    return {
        "processed_papers": new_processed,
        "messages": [AIMessage(content=f"已总结 {len(to_summarize)} 篇论文")],
        "next_action": "compare",
    }


async def compare_node(state: ResearchState) -> dict[str, Any]:
    """对比节点 - 对比多篇论文。"""
    logger.info("Comparing papers")

    processed_papers = state.get("processed_papers", {})
    selected_papers = state.get("selected_papers", [])

    if len(processed_papers) < 2:
        return {
            "messages": [AIMessage(content="论文数量不足，无法对比")],
            "next_action": "reflect",
        }

    # 选择需要对比的论文
    paper_ids = list(processed_papers.keys())[:5]  # 最多对比5篇

    papers_data = [
        (pid, paper.title, paper.abstract, paper.authors)
        for pid in paper_ids
        for paper in [next((p for p in selected_papers if p.id == pid), None)]
        if paper
    ]

    summaries = {pid: summary.summary for pid, summary in processed_papers.items()}

    from tools.comparison import ComparePapersTool

    try:
        comparison = await ComparePapersTool.run(
            ComparePapersInput(
                paper_ids=paper_ids,
                papers=papers_data,
                summaries=summaries,
            )
        )

        comparison_results = state.get("comparison_results", []) + [
            comparison.model_dump()
        ]

        return {
            "comparison_results": comparison_results,
            "messages": [AIMessage(content=f"已完成 {len(paper_ids)} 篇论文的对比分析")],
            "next_action": "reflect",
        }

    except Exception as e:
        logger.error(f"Error comparing papers: {e}")
        return {
            "messages": [AIMessage(content=f"对比分析时出错: {e}")],
            "next_action": "reflect",
        }


async def reflection_node(state: ResearchState) -> dict[str, Any]:
    """反思节点 - 评估当前进度，自主决定是否继续搜索及搜索策略。"""
    logger.info("Reflecting on progress")
    log_decision("reflect", "开始")

    iterations = state.get("iterations", 0)
    found_count = len(state.get("found_papers", []))
    processed_count = len(state.get("processed_papers", {}))
    empty_count = state.get("empty_search_count", 0)

    llm = _get_llm()

    # 获取已使用的搜索词
    plan = state.get("plan")
    used_queries = plan.search_queries if plan else [state["task"].query]

    # 列出已找到的论文标题
    paper_titles = [p.title for p in state.get("found_papers", [])[:10]]

    progress_summary = f"""
当前进度:
- 已搜索次数: {iterations}
- 已找到论文: {found_count} 篇
- 已处理论文: {processed_count} 篇
- 连续空搜索次数: {empty_count} (连续3次无结果将强制停止)

原始查询: {state['task'].query}
已使用的搜索词: {', '.join(used_queries)}

已找到的论文标题:
{chr(10).join(f'- {title}' for title in paper_titles)}

请评估当前进度，决定是否继续搜索。如果继续，请生成新的搜索词和建议的搜索数量。
"""

    messages = [
        SystemMessage(content=REFLECTION_PROMPT),
        HumanMessage(content=progress_summary),
    ]

    thinking_text = ""

    try:
        response = await llm.ainvoke(messages)

        # 解析 thinking 内容
        thinking_text = _extract_thinking(response)
        if thinking_text:
            log_thinking("Reflection", thinking_text[:200])

        response_text = response.content if isinstance(response.content, str) else str(response.content)

        # 解析 JSON 决策
        import json
        import re

        should_continue = True
        next_query = None
        papers_per_search = 10

        try:
            json_data = None
            if "```json" in response_text:
                json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
                if json_match:
                    json_data = json.loads(json_match.group(1))
            else:
                json_match = re.search(r'\{[^{}]*"should_continue"[^{}]*\}', response_text, re.DOTALL)
                if json_match:
                    json_data = json.loads(json_match.group(1))

            if json_data:
                should_continue = json_data.get("should_continue", True)
                next_query = json_data.get("next_query")
                papers_per_search = json_data.get("papers_per_search", 10)
        except (json.JSONDecodeError, AttributeError):
            pass

        # 如果 JSON 解析失败，尝试提取 next_query
        if not next_query:
            quote_match = re.search(r'"next_query"\s*:\s*"([^"]+)"', response_text)
            if quote_match:
                next_query = quote_match.group(1)

        # 如果仍然无法提取，使用默认策略
        if should_continue and not next_query:
            base_query = state["task"].query
            variants = [
                f"{base_query} survey",
                f"{base_query} review",
                f"{base_query} tutorial",
                f"recent {base_query}",
            ]
            for variant in variants:
                if variant not in used_queries:
                    next_query = variant
                    break

        # 更新 plan.search_queries 添加新搜索词
        updated_plan = plan
        if next_query and next_query not in used_queries:
            updated_search_queries = list(plan.search_queries) + [next_query]
            updated_plan = plan.model_copy(update={"search_queries": updated_search_queries})
            logger.info(f"Added new search query: {next_query}")

        reflection_result = ReflectionResult(
            sufficient=not should_continue,
            reasoning=response_text[:500],
            missing_aspects=[],
            suggested_actions=[],
            next_query=next_query,
            confidence=0.8 if not should_continue else 0.5,
        )

        logger.info(f"Reflection: should_continue={should_continue}, iterations={iterations}, next_query={next_query}")
        log_decision("reflect", "完成", f"continue={should_continue}, next={next_query}")

        next_action = "report" if not should_continue else "search"
        iterations = iterations + 1

        return {
            "reflection_result": reflection_result,
            "reflection_notes": state.get("reflection_notes", []) + [response_text],
            "sufficient": not should_continue,
            "next_action": next_action,
            "iterations": iterations,
            "plan": updated_plan,
            "current_thinking": f"[反思] {response_text[:300]}",
            "messages": [AIMessage(content=f"反思完成: {'继续搜索' if should_continue else '信息充足，生成报告'}")],
        }

    except Exception as e:
        logger.error(f"Error in reflection: {e}")
        return {
            "sufficient": True,
            "next_action": "report",
            "iterations": iterations + 1,
            "current_thinking": f"[反思] 出错: {e}",
        }


async def report_node(state: ResearchState) -> dict[str, Any]:
    """报告节点 - 生成最终研究报告。"""
    logger.info("Generating final report")
    log_decision("report", "开始", "generating final report")

    selected_papers = state.get("selected_papers", [])
    processed_papers = state.get("processed_papers", {})
    comparison_results = state.get("comparison_results", [])

    llm = _get_llm()

    # 构建报告内容
    summaries_list = list(processed_papers.values())

    report = ResearchReport(
        query=state["task"].query,
        introduction=f"本研究报告针对「{state['task'].query}」进行分析，共收集了 {len(selected_papers)} 篇相关论文。",
        methodology_summary=f"通过 Arxiv 和 Semantic Scholar 进行文献检索，使用 LLM 对论文进行总结和对比分析。",
        key_findings=[
            f"共找到 {len(state.get('found_papers', []))} 篇相关论文",
            f"深入分析了 {len(processed_papers)} 篇论文",
            f"进行了 {len(comparison_results)} 次对比分析",
        ],
        paper_summaries=summaries_list,
        comparisons=[PaperComparison(**c) for c in comparison_results],
        conclusions="研究已完成，主要发现已总结。",
        references=selected_papers,
        future_work=["建议进一步扩大检索范围", "可以关注特定子方向的深入研究"],
    )

    final_report = report.to_markdown()

    logger.info("Final report generated")
    log_decision("report", "完成", "report generated successfully")

    return {
        "final_report": final_report,
        "messages": [AIMessage(content="研究报告生成完成！")],
        "next_action": "end",
    }
