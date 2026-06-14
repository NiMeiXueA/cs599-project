"""论文引用次数查询工具。整合 OpenAlex 和 Semantic Scholar API。"""

from typing import Any, Optional

from cachetools import TTLCache
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

from tools.base import BaseTool, BaseToolInput
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class CitationInput(BaseToolInput):
    """引用查询输入。"""

    paper_id: str = Field(description="论文ID（DOI/S2ID/ArXiv ID）")
    paper_title: Optional[str] = Field(default=None, description="论文标题（备用匹配）")


class CitationResult(BaseModel):
    """引用查询结果。"""

    paper_id: str = Field(description="论文ID")
    citation_count: int = Field(default=0, description="总引用次数")
    influential_citation_count: Optional[int] = Field(default=None, description="重要引用次数")
    recent_citations: dict[str, int] = Field(
        default_factory=dict, description="近年引用趋势 {年份: 次数}"
    )
    sources: dict[str, Any] = Field(default_factory=dict, description="各数据源引用数据")


class CitationQueryTool(BaseTool):
    """论文引用次数查询工具。

    整合多个数据源：
    1. OpenAlex - 免费开放，数据全面，支持引用趋势
    2. Semantic Scholar - AI 增强的引用分析，提供重要引用指标
    """

    name = "query_citation_count"
    description = "查询论文的总引用次数和近年引用趋势"
    args_schema = CitationInput

    # 类级别缓存（TTL 24小时）
    _cache: TTLCache = TTLCache(maxsize=1000, ttl=86400)

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: CitationInput) -> CitationResult:
        """执行引用查询。

        Args:
            input: 输入参数

        Returns:
            引用查询结果
        """
        logger.info(f"Querying citations for paper: {input.paper_id}")

        # 检查缓存
        cache_key = f"citation:{input.paper_id}"
        if cached := cls._cache.get(cache_key):
            logger.info(f"Found cached citation data: {cached.citation_count}")
            return cached

        # 优先 OpenAlex，补充 Semantic Scholar
        result = await cls._query_with_fallback(input)

        # 缓存结果
        cls._cache[cache_key] = result

        return result

    @classmethod
    async def _query_with_fallback(cls, input: CitationInput) -> CitationResult:
        """查询所有数据源并聚合结果。

        策略：
        1. 优先使用 OpenAlex（免费、稳定、支持引用趋势）
        2. Semantic Scholar 提供重要引用分析
        """
        sources: dict[str, Any] = {}
        citation_count = 0
        influential = None
        trend: dict[str, int] = {}

        # 1. OpenAlex 查询
        openalex_data = await cls._query_openalex(input.paper_id)
        if openalex_data:
            sources["openalex"] = openalex_data
            citation_count = openalex_data.get("cited_by_count", 0)
            trend = openalex_data.get("citations_by_year", {})

        # 2. Semantic Scholar 查询（获取 influential citation）
        s2_data = await cls._query_semantic_scholar(input.paper_id)
        if s2_data:
            sources["semantic_scholar"] = s2_data
            if not citation_count:
                citation_count = s2_data.get("citationCount", 0)
            influential = s2_data.get("influentialCitationCount")

        return CitationResult(
            paper_id=input.paper_id,
            citation_count=citation_count,
            influential_citation_count=influential,
            recent_citations=trend,
            sources=sources,
        )

    @classmethod
    async def _query_openalex(cls, paper_id: str) -> Optional[dict]:
        """查询 OpenAlex API。

        OpenAlex 是开放的学术图谱，提供免费的引用数据。
        文档: https://developers.openalex.org/

        Args:
            paper_id: 论文ID（支持DOI、OpenAlex ID等）

        Returns:
            包含引用数据的字典，或None
        """
        try:
            import pyalex

            # 配置礼貌标识（OpenAlex 推荐）
            pyalex.config.email = "find-agent@example.com"

            # 配置 API key（可选，提高限流）
            if hasattr(config.api, "openalex_api_key") and config.api.openalex_api_key:
                pyalex.config.api_key = config.api.openalex_api_key

            # 支持多种 ID 格式
            if paper_id.startswith("10."):  # DOI
                work = pyalex.Works().filter(doi=paper_id)
            elif paper_id.startswith("W"):  # OpenAlex ID
                work = pyalex.Works()[paper_id]
            else:
                # 尝试作为 ArXiv ID 查询
                work = pyalex.Works().filter(ids=f"arXiv:{paper_id}")

            data = work()

            return {
                "cited_by_count": data.get("cited_by_count", 0),
                "citations_by_year": {
                    str(item["year"]): item["citations"]
                    for item in data.get("counts_by_year", [])
                },
                "publication_year": data.get("publication_year"),
                "title": data.get("title"),
            }
        except Exception as e:
            logger.warning(f"OpenAlex query failed for {paper_id}: {e}")
            return None

    @classmethod
    async def _query_semantic_scholar(cls, paper_id: str) -> Optional[dict]:
        """查询 Semantic Scholar API。

        Semantic Scholar 提供 AI 增强的引用分析，包括重要引用计数。

        Args:
            paper_id: 论文ID（支持DOI、S2ID、ArXiv ID等）

        Returns:
            包含引用数据的字典，或None
        """
        try:
            import aiohttp

            url = f"https://api.semanticscholar.org/graph/v1/paper/{paper_id}"
            params = {
                "fields": "citationCount,influentialCitationCount,title,year"
            }

            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=30)) as response:
                    if response.status == 200:
                        data = await response.json()
                        return {
                            "citationCount": data.get("citationCount", 0),
                            "influentialCitationCount": data.get("influentialCitationCount"),
                            "title": data.get("title"),
                            "year": data.get("year"),
                        }
                    else:
                        logger.warning(f"Semantic Scholar returned status {response.status}")
        except Exception as e:
            logger.warning(f"Semantic Scholar query failed for {paper_id}: {e}")

        return None


class BatchCitationInput(BaseToolInput):
    """批量引用查询输入。"""

    paper_ids: list[str] = Field(description="论文ID列表")


class BatchCitationTool(BaseTool):
    """批量引用查询工具。"""

    name = "batch_query_citation_count"
    description = "批量查询多篇论文的引用次数"
    args_schema = BatchCitationInput

    @classmethod
    async def run(cls, input: BatchCitationInput) -> list[CitationResult]:
        """批量执行引用查询。

        Args:
            input: 输入参数

        Returns:
            引用查询结果列表
        """
        import asyncio

        logger.info(f"Batch querying citations for {len(input.paper_ids)} papers")

        tasks = [
            CitationQueryTool.run(CitationInput(paper_id=pid)) for pid in input.paper_ids
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        return [
            r
            if isinstance(r, CitationResult)
            else CitationResult(paper_id=input.paper_ids[i], citation_count=0)
            for i, r in enumerate(results)
        ]


def get_citation_tools() -> list[type[BaseTool]]:
    """获取所有引用查询工具。

    Returns:
        引用查询工具类列表
    """
    return [
        CitationQueryTool,
        BatchCitationTool,
    ]
