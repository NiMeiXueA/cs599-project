"""论文搜索工具。"""

import asyncio
from datetime import datetime
from typing import Any, Literal

import arxiv
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

from models.schemas import Paper
from tools.base import BaseTool, BaseToolInput
from utils.config import config
from utils.deduplication import PaperDeduplicator
from utils.logger import get_logger

logger = get_logger(__name__)


class SearchPapersInput(BaseToolInput):
    """搜索论文工具输入。"""

    query: str = Field(description="搜索查询字符串")
    max_results: int = Field(default=10, description="最大返回结果数")
    source: Literal[
        "arxiv",
        "semantic_scholar",
        "both",
        "openalex",
        "pubmed",
        "crossref",
        "core",
        "datacite",
        "all_free",
        "all",
    ] = Field(default="arxiv", description="数据源")
    year_range: tuple[int, int] | None = Field(default=None, description="年份范围 (start, end)")
    field_of_query: str | None = Field(
        default=None, description="研究领域 (如 computer science, physics 等)"
    )


class ArxivSearchTool(BaseTool):
    """Arxiv 论文搜索工具。"""

    name = "arxiv_search"
    description = "从 Arxiv 搜索学术论文。适用于计算机科学、物理、数学等领域。"
    args_schema = SearchPapersInput

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """执行 Arxiv 搜索。

        Args:
            input: 搜索输入参数

        Returns:
            论文列表
        """
        logger.info(f"Searching Arxiv for: {input.query}")

        # 构建 Arxiv 查询
        query = input.query
        if input.field_of_query:
            query = f"cat:{input.field_of_query} AND all:{input.query}"
        if input.year_range:
            start_year, end_year = input.year_range
            query += f" AND submittedDate:[{start_year}0101 TO {end_year}1231]"

        # 执行搜索
        client = arxiv.Client(
            page_size=input.max_results,
            delay_seconds=config.api.rate_limit_delay,
            num_retries=3,
        )

        search = arxiv.Search(
            query=query,
            max_results=input.max_results,
            sort_by=arxiv.SortCriterion.Relevance,
        )

        papers = []
        for result in client.results(search):
            # 提取年份
            year = result.published.year if result.published else None

            paper = Paper(
                id=result.entry_id.split("/")[-1],
                title=result.title,
                authors=[author.name for author in result.authors],
                abstract=result.summary.replace("\n", " "),
                year=year,
                venue=result.primary_category or "arxiv",
                url=result.entry_id,
                source="arxiv",
                published_date=result.published,
            )
            papers.append(paper)

        logger.info(f"Found {len(papers)} papers from Arxiv")
        return papers


class SemanticScholarSearchTool(BaseTool):
    """Semantic Scholar 论文搜索工具。"""

    name = "semantic_scholar_search"
    description = "从 Semantic Scholar 搜索学术论文。涵盖计算机科学、医学等多领域。"
    args_schema = SearchPapersInput

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """执行 Semantic Scholar 搜索。

        Args:
            input: 搜索输入参数

        Returns:
            论文列表
        """
        logger.info(f"Searching Semantic Scholar for: {input.query}")

        import aiohttp

        # Semantic Scholar API 端点
        url = "https://api.semanticscholar.org/graph/v1/paper/search"

        params: dict[str, Any] = {
            "query": input.query,
            "limit": min(input.max_results, config.api.semantic_scholar_max_results),
            "fields": [
                "paperId",
                "title",
                "abstract",
                "authors",
                "year",
                "venue",
                "url",
                "citationCount",
                "publicationDate",
            ],
        }

        # 添加年份过滤
        if input.year_range:
            params["year"] = f"{input.year_range[0]}-{input.year_range[1]}"

        # 发送请求
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=config.api.request_timeout)) as session:
            async with session.get(url, params=params) as response:
                response.raise_for_status()
                data = await response.json()

        papers = []
        for item in data.get("data", []):
            authors = [author.get("name", "") for author in item.get("authors", [])]

            # 解析日期
            published_date = None
            if item.get("publicationDate"):
                try:
                    published_date = datetime.fromisoformat(item["publicationDate"].replace("Z", "+00:00"))
                except ValueError:
                    pass

            paper = Paper(
                id=item.get("paperId", f"s2-{item.get('corpusId', '')}"),
                title=item.get("title", ""),
                authors=authors,
                abstract=item.get("abstract", ""),
                year=item.get("year"),
                venue=item.get("venue"),
                url=item.get("url", ""),
                citation_count=item.get("citationCount"),
                source="semantic_scholar",
                published_date=published_date,
            )
            papers.append(paper)

        logger.info(f"Found {len(papers)} papers from Semantic Scholar")
        return papers


class CombinedSearchTool(BaseTool):
    """组合搜索工具 - 同时搜索多个数据源。"""

    name = "combined_search"
    description = "从多个数据源同时搜索论文并合并结果。支持 arxiv、semantic_scholar、openalex、pubmed、crossref、core、datacite。"
    args_schema = SearchPapersInput

    @classmethod
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """执行组合搜索。

        Args:
            input: 搜索输入参数

        Returns:
            去重后的论文列表
        """
        logger.info(f"Running combined search for: {input.query} (source: {input.source})")

        # 根据数据源选择搜索工具
        search_tasks = []

        if input.source in ("both", "all"):
            search_tasks.extend([
                ArxivSearchTool().run(input),
                SemanticScholarSearchTool().run(input),
            ])

        if input.source in ("arxiv", "both"):
            if input.source != "both":
                search_tasks.append(ArxivSearchTool().run(input))

        if input.source in ("semantic_scholar", "both"):
            if input.source != "both":
                search_tasks.append(SemanticScholarSearchTool().run(input))

        # 新增免费数据源
        if input.source in ("all_free", "all"):
            from tools.free_sources import (
                OpenAlexSearchTool,
                PubmedSearchTool,
                CrossrefSearchTool,
                CoreSearchTool,
                DataCiteSearchTool,
            )
            search_tasks.extend([
                OpenAlexSearchTool().run(input),
                PubmedSearchTool().run(input),
                CrossrefSearchTool().run(input),
                CoreSearchTool().run(input),
                DataCiteSearchTool().run(input),
            ])

        if input.source == "openalex":
            from tools.free_sources import OpenAlexSearchTool
            search_tasks.append(OpenAlexSearchTool().run(input))

        if input.source == "pubmed":
            from tools.free_sources import PubmedSearchTool
            search_tasks.append(PubmedSearchTool().run(input))

        if input.source == "crossref":
            from tools.free_sources import CrossrefSearchTool
            search_tasks.append(CrossrefSearchTool().run(input))

        if input.source == "core":
            from tools.free_sources import CoreSearchTool
            search_tasks.append(CoreSearchTool().run(input))

        if input.source == "datacite":
            from tools.free_sources import DataCiteSearchTool
            search_tasks.append(DataCiteSearchTool().run(input))

        if not search_tasks:
            # 默认使用 Arxiv
            search_tasks.append(ArxivSearchTool().run(input))

        # 并行搜索
        results = await asyncio.gather(*search_tasks, return_exceptions=True)

        all_papers = []
        for result in results:
            if isinstance(result, list):
                all_papers.extend(result)
            elif isinstance(result, Exception):
                logger.warning(f"Search error: {result}")

        # 去重 (基于标题相似度)
        unique_papers = cls._deduplicate_papers(all_papers)

        # 按引用次数排序
        unique_papers.sort(
            key=lambda p: p.citation_count or 0,
            reverse=True,
        )

        logger.info(f"Combined search found {len(unique_papers)} unique papers")
        return unique_papers[: input.max_results]

    @classmethod
    def _deduplicate_papers(cls, papers: list[Paper]) -> list[Paper]:
        """基于多层级策略去重论文。

        使用 PaperDeduplicator 进行增强去重：
        1. 精确 ID 去重
        2. 签名去重（标题 + 作者 + 年份）
        3. 模糊标题去重

        Args:
            papers: 论文列表

        Returns:
            去重后的论文列表
        """
        unique_papers, _ = PaperDeduplicator.deduplicate_papers(
            papers,
            fuzzy_threshold=config.agent.fuzzy_dedup_threshold,
        )
        return unique_papers


def get_search_tools() -> list[type[BaseTool]]:
    """获取所有搜索工具。

    Returns:
        搜索工具类列表
    """
    return [
        ArxivSearchTool,
        SemanticScholarSearchTool,
        CombinedSearchTool,
    ]
