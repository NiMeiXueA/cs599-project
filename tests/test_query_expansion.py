# -*- coding: utf-8 -*-
"""查询扩展工具测试。"""

import pytest

from tools.query_expansion import QueryExpansionInput, QueryExpansionTool


@pytest.mark.asyncio
async def test_query_expansion_generates_queries():
    """测试查询扩展生成多样化查询。"""
    result = await QueryExpansionTool.run(
        QueryExpansionInput(
            query="Federated Learning",
            max_expansions=6,
        )
    )

    assert result.original_query == "Federated Learning"
    assert len(result.expanded_queries) > 0
    assert len(result.expanded_queries) <= 6
    assert len(result.categories) > 0


@pytest.mark.asyncio
async def test_query_expansion_with_domain():
    """测试带领域的查询扩展。"""
    result = await QueryExpansionTool.run(
        QueryExpansionInput(
            query="Federated Learning",
            domain="Machine Learning",
            max_expansions=4,
        )
    )

    assert len(result.expanded_queries) > 0


@pytest.mark.asyncio
async def test_query_expansion_fallback():
    """测试回退策略（当 LLM 不可用时）。"""
    # 注意：此测试需要有有效的 API key
    # 在 CI/CD 环境中可能需要 mock
    pass


def test_query_expansion_input_validation():
    """测试查询扩展输入验证。"""
    input_obj = QueryExpansionInput(
        query="Test Query",
        max_expansions=5,
    )

    assert input_obj.query == "Test Query"
    assert input_obj.max_expansions == 5
    assert input_obj.domain is None
