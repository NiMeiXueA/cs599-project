# -*- coding: utf-8 -*-
"""查询扩展工具。"""

import json
import re
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

from tools.base import BaseTool, BaseToolInput
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class QueryExpansionInput(BaseToolInput):
    """查询扩展工具输入。"""

    query: str = Field(description="原始搜索查询")
    domain: str | None = Field(default=None, description="研究领域")
    max_expansions: int = Field(default=6, description="最大扩展查询数")


class ExpandedQuery(BaseModel):
    """扩展查询。"""

    category: str = Field(description="查询类别")
    query: str = Field(description="扩展后的查询字符串")


class ExpandedQueries(BaseModel):
    """查询扩展结果。"""

    original_query: str = Field(description="原始查询")
    expanded_queries: list[str] = Field(description="扩展后的查询列表")
    categories: dict[str, list[str]] = Field(default_factory=dict, description="按类别分组的查询")
    reasoning: str = Field(default="", description="扩展策略说明")


def _get_llm():
    """获取 LLM 实例。"""
    from langchain_anthropic import ChatAnthropic
    from langchain_openai import ChatOpenAI

    if config.llm.provider == "anthropic":
        kwargs = {
            "model": config.llm.model,
            "temperature": config.llm.temperature,
            "max_tokens": config.llm.max_tokens,
            "api_key": config.llm.get_api_key(),
        }
        if config.logging.show_thinking:
            kwargs["thinking"] = {"type": "enabled", "budget_tokens": 8000}
        return ChatAnthropic(**kwargs)
    else:
        return ChatOpenAI(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
            base_url=config.llm.base_url,
        )


class QueryExpansionTool(BaseTool):
    """查询扩展工具 - 使用 LLM 生成多样化的搜索关键词。"""

    name = "query_expansion"
    description = "使用 AI 生成多样化的学术搜索查询，涵盖同义词、子方向、综述等多种策略。"
    args_schema = QueryExpansionInput

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: QueryExpansionInput) -> ExpandedQueries:
        """执行查询扩展。

        Args:
            input: 查询扩展输入参数

        Returns:
            扩展后的查询结果
        """
        from prompts.query_expansion import QUERY_EXPANSION_PROMPT

        logger.info(f"Expanding query: {input.query}")

        llm = _get_llm()

        domain_context = f"\n**研究领域**: {input.domain}" if input.domain else ""
        user_message = f"""请为以下研究查询生成多样化的搜索词:

**原始查询**: {input.query}{domain_context}

请生成 5-8 个不同策略的搜索词。"""

        messages = [
            SystemMessage(content=QUERY_EXPANSION_PROMPT),
            HumanMessage(content=user_message),
        ]

        try:
            response = await llm.ainvoke(messages)
            response_text = response.content

            # 解析 JSON 响应
            queries_data = cls._parse_json_response(response_text)

            if queries_data and "queries" in queries_data:
                expanded_list = []
                categories = {}

                for item in queries_data["queries"]:
                    category = item.get("category", "other")
                    query = item.get("query", "")

                    if query:
                        expanded_list.append(query)
                        if category not in categories:
                            categories[category] = []
                        categories[category].append(query)

                # 限制扩展数量
                expanded_queries = expanded_list[: input.max_expansions]

                result = ExpandedQueries(
                    original_query=input.query,
                    expanded_queries=expanded_queries,
                    categories=categories,
                    reasoning=queries_data.get("reasoning", ""),
                )

                logger.info(f"Generated {len(expanded_queries)} expanded queries")
                for q in expanded_queries:
                    logger.debug(f"  - {q}")

                return result
            else:
                logger.warning("Failed to parse queries, using fallback strategy")
                return cls._fallback_expansion(input)

        except Exception as e:
            logger.error(f"Error expanding query: {e}")
            return cls._fallback_expansion(input)

    @classmethod
    def _parse_json_response(cls, response_text: str) -> dict | None:
        """解析 LLM 响应中的 JSON。

        Args:
            response_text: LLM 响应文本

        Returns:
            解析后的 JSON 数据
        """
        try:
            # 尝试提取 ```json``` 代码块
            json_match = re.search(r'```json\s*(.*?)\s*```', response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))

            # 尝试提取普通 JSON 对象
            if '{' in response_text and '}' in response_text:
                # 查找最外层的 JSON 对象
                start = response_text.find('{')
                end = response_text.rfind('}') + 1
                return json.loads(response_text[start:end])

        except (json.JSONDecodeError, AttributeError) as e:
            logger.debug(f"JSON parse error: {e}")

        return None

    @classmethod
    def _fallback_expansion(cls, input: QueryExpansionInput) -> ExpandedQueries:
        """回退扩展策略 - 基于规则的简单扩展。

        Args:
            input: 查询扩展输入

        Returns:
            扩展查询结果
        """
        base_query = input.query
        categories = {
            "survey": [f"{base_query} survey", f"{base_query} review"],
            "method": [f"recent {base_query}", f"{base_query} tutorial"],
        }

        expanded_queries = []
        for queries in categories.values():
            expanded_queries.extend(queries)

        result = ExpandedQueries(
            original_query=input.query,
            expanded_queries=expanded_queries[: input.max_expansions],
            categories=categories,
            reasoning="Fallback strategy: added survey/review/recent prefixes",
        )

        logger.info(f"Used fallback expansion, generated {len(result.expanded_queries)} queries")
        return result


def get_query_expansion_tools() -> list[type[BaseTool]]:
    """获取查询扩展工具。

    Returns:
        查询扩展工具类列表
    """
    return [QueryExpansionTool]
