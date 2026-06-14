"""论文读取工具。"""

import asyncio
from typing import Any

import aiohttp
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

from models.schemas import Paper
from tools.base import BaseTool, BaseToolInput
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class GetPaperDetailsInput(BaseToolInput):
    """获取论文详情工具输入。"""

    paper_id: str = Field(description="论文 ID")
    source: str = Field(default="arxiv", description="数据源")


class GetPaperDetailsTool(BaseTool):
    """获取论文完整详情工具。"""

    name = "get_paper_details"
    description = "获取论文的完整详细信息，包括摘要、作者、引用等。"
    args_schema = GetPaperDetailsInput

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: GetPaperDetailsInput) -> Paper:
        """获取论文详情。

        Args:
            input: 输入参数

        Returns:
            论文详情
        """
        logger.info(f"Getting paper details for: {input.paper_id}")

        if input.source == "arxiv":
            return await cls._get_arxiv_details(input.paper_id)
        elif input.source == "semantic_scholar":
            return await cls._get_s2_details(input.paper_id)
        else:
            raise ValueError(f"Unknown source: {input.source}")

    @classmethod
    async def _get_arxiv_details(cls, paper_id: str) -> Paper:
        """从 Arxiv 获取论文详情。"""
        import arxiv

        client = arxiv.Client()
        search = arxiv.Search(id_list=[paper_id])

        try:
            result = next(client.results(search))
        except StopIteration:
            raise ValueError(f"Paper not found: {paper_id}")

        return Paper(
            id=paper_id,
            title=result.title,
            authors=[author.name for author in result.authors],
            abstract=result.summary.replace("\n", " "),
            year=result.published.year if result.published else None,
            venue=result.primary_category or "arxiv",
            url=result.entry_id,
            source="arxiv",
            published_date=result.published,
            metadata={
                "categories": result.categories,
                "doi": result.doi,
                "journal_ref": result.journal_ref,
            },
        )

    @classmethod
    async def _get_s2_details(cls, paper_id: str) -> Paper:
        """从 Semantic Scholar 获取论文详情。"""
        url = f"https://api.semanticscholar.org/graph/v1/paper/{paper_id}"

        params = {
            "fields": [
                "paperId",
                "title",
                "abstract",
                "authors",
                "year",
                "venue",
                "url",
                "citationCount",
                "referenceCount",
                "influentialCitationCount",
                "publicationDate",
                "fieldsOfStudy",
            ],
        }

        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=config.api.request_timeout)) as session:
            async with session.get(url, params=params) as response:
                if response.status == 404:
                    raise ValueError(f"Paper not found: {paper_id}")
                response.raise_for_status()
                data = await response.json()

        authors = [author.get("name", "") for author in data.get("authors", [])]

        return Paper(
            id=data.get("paperId", paper_id),
            title=data.get("title", ""),
            authors=authors,
            abstract=data.get("abstract", ""),
            year=data.get("year"),
            venue=data.get("venue"),
            url=data.get("url", ""),
            citation_count=data.get("citationCount"),
            source="semantic_scholar",
            metadata={
                "reference_count": data.get("referenceCount"),
                "influential_citation_count": data.get("influentialCitationCount"),
                "fields_of_study": data.get("fieldsOfStudy", []),
            },
        )


class BatchGetPaperDetailsInput(BaseToolInput):
    """批量获取论文详情工具输入。"""

    paper_ids: list[str] = Field(description="论文 ID 列表")
    source: str = Field(default="arxiv", description="数据源")


class BatchGetPaperDetailsTool(BaseTool):
    """批量获取论文详情工具。"""

    name = "batch_get_paper_details"
    description = "批量获取多篇论文的详细信息。"
    args_schema = BatchGetPaperDetailsInput

    @classmethod
    async def run(cls, input: BatchGetPaperDetailsInput) -> list[Paper]:
        """批量获取论文详情。

        Args:
            input: 输入参数

        Returns:
            论文详情列表
        """
        logger.info(f"Batch getting details for {len(input.paper_ids)} papers")

        tasks = [
            GetPaperDetailsTool.run(
                GetPaperDetailsInput(paper_id=paper_id, source=input.source)
            )
            for paper_id in input.paper_ids
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        papers = []
        for result in results:
            if isinstance(result, Paper):
                papers.append(result)
            elif isinstance(result, Exception):
                logger.warning(f"Error getting paper details: {result}")

        return papers


def get_reading_tools() -> list[type[BaseTool]]:
    """获取所有读取工具。

    Returns:
        读取工具类列表
    """
    return [
        GetPaperDetailsTool,
        BatchGetPaperDetailsTool,
    ]
