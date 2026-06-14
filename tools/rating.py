"""期刊评级查询工具。"""

import asyncio
import re
from typing import Optional

import aiohttp
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

from tools.base import BaseTool, BaseToolInput
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class JournalRatingInput(BaseToolInput):
    """期刊评级查询工具输入。"""

    journal_name: str = Field(description="期刊名称（英文或中文）")
    year: int = Field(default=2023, description="查询年份")


class JournalRatingResult(BaseModel):
    """期刊评级结果。"""

    journal_name: str = Field(description="期刊名称")
    rating: Optional[str] = Field(default=None, description="中科院分区 (Q1/Q2/Q3/Q4)")
    category: Optional[str] = Field(default=None, description="学科大类")
    subcategory: Optional[str] = Field(default=None, description="学科小类")
    year: int = Field(description="查询年份")
    source: str = Field(default="letpub", description="数据来源")


class JournalRatingTool(BaseTool):
    """查询期刊中科院分区评级工具。

    使用 LetPub (letpub.com.cn) 数据查询期刊分区。
    """

    name = "get_journal_rating"
    description = "查询期刊的中科院分区评级 (Q1/Q2/Q3/Q4)"
    args_schema = JournalRatingInput

    @classmethod
    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=5))
    async def run(cls, input: JournalRatingInput) -> JournalRatingResult:
        """查询期刊评级。

        Args:
            input: 输入参数

        Returns:
            期刊评级结果
        """
        logger.info(f"Querying rating for journal: {input.journal_name}")

        # 先尝试从缓存获取
        cached = cls._get_from_cache(input.journal_name)
        if cached:
            logger.info(f"Found cached rating: {cached.rating}")
            return cached

        # 查询 LetPub
        result = await cls._query_letpub(input.journal_name, input.year)

        # 缓存结果
        cls._save_to_cache(result)

        return result

    @classmethod
    async def _query_letpub(cls, journal_name: str, year: int) -> JournalRatingResult:
        """查询期刊评级（优先官方 API，降级到 LetPub 爬虫）。

        Args:
            journal_name: 期刊名称
            year: 查询年份

        Returns:
            期刊评级结果
        """
        # 1. 尝试官方 API（如果配置了密钥）
        if hasattr(config.api, "fenqubiao_api_key") and config.api.fenqubiao_api_key:
            official_result = await cls._query_official_api(journal_name, year)
            if official_result and official_result.rating:
                return official_result

        # 2. 降级到 LetPub 爬虫
        return await cls._query_letpub_crawler(journal_name, year)

    @classmethod
    async def _query_official_api(cls, journal_name: str, year: int) -> Optional[JournalRatingResult]:
        """调用中科院官方 API 查询期刊评级。

        API 文档: https://webapi.fenqubiao.com/
        需要申请 API key: fenqubiao@163.com

        Args:
            journal_name: 期刊名称
            year: 查询年份

        Returns:
            期刊评级结果，或None
        """
        try:
            import aiohttp

            url = "https://webapi.fenqubiao.com/api/journal/search"
            headers = {"Authorization": f"Bearer {config.api.fenqubiao_api_key}"}

            params = {
                "journalName": journal_name,
                "year": year,
            }

            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.get(url, headers=headers, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get("data"):
                            item = data["data"][0]
                            return JournalRatingResult(
                                journal_name=item.get("journalName", journal_name),
                                rating=item.get("rating"),
                                category=item.get("category"),
                                subcategory=item.get("subcategory"),
                                year=year,
                                source="fenqubiao_official",
                            )
                    else:
                        logger.warning(f"Fenqubiao API returned status {response.status}")
        except Exception as e:
            logger.warning(f"Official API query failed: {e}")

        return None

    @classmethod
    async def _query_letpub_crawler(cls, journal_name: str, year: int) -> JournalRatingResult:
        """从 LetPub 爬虫查询期刊评级。

        Args:
            journal_name: 期刊名称
            year: 查询年份

        Returns:
            期刊评级结果
        """
        # LetPub 搜索 URL
        search_url = "https://www.letpub.com.cn/index.php?page=journalapp"

        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={"User-Agent": "Mozilla/5.0"}
            ) as session:
                # POST 请求搜索
                data = {
                    "searchname": journal_name,
                    "searchtype": "journalname",
                }

                async with session.post(search_url, data=data) as response:
                    if response.status != 200:
                        logger.warning(f"LetPub query failed: HTTP {response.status}")
                        return cls._get_fallback_result(journal_name, year)

                    html = await response.text()

                    # 解析 HTML 提取分区信息
                    return cls._parse_letpub_html(html, journal_name, year)

        except Exception as e:
            logger.warning(f"LetPub query error: {e}")
            return cls._get_fallback_result(journal_name, year)

    @classmethod
    def _parse_letpub_html(cls, html: str, journal_name: str, year: int) -> JournalRatingResult:
        """解析 LetPub HTML 响应。

        Args:
            html: HTML 内容
            journal_name: 期刊名称
            year: 年份

        Returns:
            期刊评级结果
        """
        # 查找分区信息 (LetPub 的 HTML 格式)
        # 模式: 大类分区 (Q1/Q2/Q3/Q4) 或直接显示分区

        rating = None
        category = None
        subcategory = None

        # 尝试多种模式匹配
        patterns = [
            r'大类[：:]\s*([^\s<]+)[^\d]*分区[：:]\s*(Q[1-4])',
            r'分区[：:]\s*(Q[1-4])',
            r'(Q[1-4])\s*区',
            r'大类[：:]\s*([^\s<]+)',
            r'学科[：:]\s*([^\s<]+)',
        ]

        for pattern in patterns:
            matches = re.findall(pattern, html, re.IGNORECASE)
            if matches:
                if len(matches[0]) == 2:
                    category, rating = matches[0]
                elif "Q" in matches[0][0]:
                    rating = matches[0][0]
                else:
                    category = matches[0][0]
                break

        # 查找期刊名称确认匹配
        if journal_name.lower() not in html.lower():
            logger.warning(f"Journal '{journal_name}' not found in LetPub results")

        if rating:
            logger.info(f"Found rating: {rating} for {journal_name}")
        else:
            logger.info(f"Rating not found for {journal_name}")

        return JournalRatingResult(
            journal_name=journal_name,
            rating=rating,
            category=category,
            subcategory=subcategory,
            year=year,
            source="letpub",
        )

    @classmethod
    def _get_fallback_result(cls, journal_name: str, year: int) -> JournalRatingResult:
        """获取回退结果（查询失败时）。

        Args:
            journal_name: 期刊名称
            year: 年份

        Returns:
            默认评级结果
        """
        # 基于期刊名称启发式推断（常见顶级期刊）
        top_venues = {
            # Computer Science
            "Nature": "Q1", "Science": "Q1", "Cell": "Q1",
            # AI/ML
            "NeurIPS": "Q1", "ICML": "Q1", "ICLR": "Q1",
            "JMLR": "Q1", "Machine Learning": "Q1",
            "TPAMI": "Q1", "IJCV": "Q1",
            # CV
            "CVPR": "Q1", "ICCV": "Q1", "ECCV": "Q1",
            # NLP
            "ACL": "Q1", "EMNLP": "Q1", "NAACL": "Q1",
            "TACL": "Q1",
        }

        for key, value in top_venues.items():
            if key.lower() in journal_name.lower():
                logger.info(f"Matched top venue: {journal_name} -> {value}")
                return JournalRatingResult(
                    journal_name=journal_name,
                    rating=value,
                    category="Computer Science",
                    subcategory=None,
                    year=year,
                    source="heuristic",
                )

        return JournalRatingResult(
            journal_name=journal_name,
            rating=None,
            category=None,
            subcategory=None,
            year=year,
            source="unknown",
        )

    @classmethod
    def _get_from_cache(cls, journal_name: str) -> Optional[JournalRatingResult]:
        """从缓存获取评级结果。

        Args:
            journal_name: 期刊名称

        Returns:
            缓存的评级结果，如果不存在则返回 None
        """
        # 简单内存缓存（生产环境可使用 Redis 或数据库）
        if not hasattr(cls, "_cache"):
            cls._cache = {}

        return cls._cache.get(journal_name.lower())

    @classmethod
    def _save_to_cache(cls, result: JournalRatingResult) -> None:
        """保存评级结果到缓存。

        Args:
            result: 评级结果
        """
        if not hasattr(cls, "_cache"):
            cls._cache = {}

        cls._cache[result.journal_name.lower()] = result


class BatchJournalRatingInput(BaseToolInput):
    """批量查询期刊评级工具输入。"""

    journal_names: list[str] = Field(description="期刊名称列表")
    year: int = Field(default=2023, description="查询年份")


class BatchJournalRatingTool(BaseTool):
    """批量查询期刊评级工具。"""

    name = "batch_get_journal_rating"
    description = "批量查询多个期刊的中科院分区评级"
    args_schema = BatchJournalRatingInput

    @classmethod
    async def run(cls, input: BatchJournalRatingInput) -> list[JournalRatingResult]:
        """批量查询期刊评级。

        Args:
            input: 输入参数

        Returns:
            期刊评级结果列表
        """
        logger.info(f"Batch querying ratings for {len(input.journal_names)} journals")

        tasks = [
            JournalRatingTool.run(
                JournalRatingInput(journal_name=name, year=input.year)
            )
            for name in input.journal_names
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        return [
            r if isinstance(r, JournalRatingResult)
            else JournalRatingResult(
                journal_name=str(input.journal_names[results.index(r)]),
                rating=None,
                year=input.year,
                source="error",
            )
            for r in results
        ]


def get_rating_tools() -> list[type[BaseTool]]:
    """获取所有期刊评级工具。

    Returns:
        评级工具类列表
    """
    return [
        JournalRatingTool,
        BatchJournalRatingTool,
    ]
