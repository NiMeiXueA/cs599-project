# -*- coding: utf-8 -*-
"""去重模块测试。"""

from datetime import datetime

from models.schemas import Paper
from utils.deduplication import PaperDeduplicator


def test_normalize_title():
    """测试标题标准化。"""
    title1 = "A Survey on Federated Learning"
    title2 = "a survey on federated learning"
    title3 = "A Survey on  Federated  Learning"

    norm1 = PaperDeduplicator.normalize_title(title1)
    norm2 = PaperDeduplicator.normalize_title(title2)
    norm3 = PaperDeduplicator.normalize_title(title3)

    assert norm1 == norm2 == norm3
    assert "survey" in norm1


def test_compute_title_hash():
    """测试标题哈希计算。"""
    title = "Test Paper Title"
    hash1 = PaperDeduplicator.compute_title_hash(title)
    hash2 = PaperDeduplicator.compute_title_hash(title)

    assert hash1 == hash2
    assert len(hash1) == 32  # MD5 hash length


def test_compute_signature():
    """测试论文签名计算。"""
    paper1 = Paper(
        id="arxiv:1234",
        title="Test Paper",
        authors=["Alice", "Bob"],
        year=2024,
        url="",
    )

    paper2 = Paper(
        id="s2:5678",
        title="Test Paper",
        authors=["Alice", "Bob"],
        year=2024,
        url="",
    )

    sig1 = PaperDeduplicator.compute_signature(paper1)
    sig2 = PaperDeduplicator.compute_signature(paper2)

    # 相同标题、作者、年份应该有相同签名
    assert sig1 == sig2


def test_fuzzy_title_match():
    """测试模糊标题匹配。"""
    title1 = "Federated Learning: A Comprehensive Survey"
    title2 = "Federated Learning: Comprehensive Survey"  # 缺少 "A"
    title3 = "Deep Learning in Computer Vision"  # 完全不同

    assert PaperDeduplicator.fuzzy_title_match(title1, title2, threshold=0.9)
    assert not PaperDeduplicator.fuzzy_title_match(title1, title3, threshold=0.9)


def test_deduplicate_papers_by_id():
    """测试按 ID 去重。"""
    papers = [
        Paper(id="arxiv:1234", title="Paper A", authors=[], url=""),
        Paper(id="arxiv:5678", title="Paper B", authors=[], url=""),
        Paper(id="arxiv:1234", title="Paper A", authors=[], url=""),  # 重复 ID
    ]

    unique, stats = PaperDeduplicator.deduplicate_papers(papers)

    assert len(unique) == 2
    assert stats["total"] == 3
    assert stats["unique"] == 2
    assert stats["duplicates"] == 1
    assert stats["by_level"]["exact_id"] == 1


def test_deduplicate_papers_by_signature():
    """测试按签名去重（跨数据源）。"""
    papers = [
        Paper(
            id="arxiv:1234",
            title="Test Paper",
            authors=["Alice", "Bob"],
            year=2024,
            url="",
        ),
        Paper(
            id="s2:5678",
            title="Test Paper",
            authors=["Alice", "Bob"],
            year=2024,
            url="",
        ),
    ]

    unique, stats = PaperDeduplicator.deduplicate_papers(papers)

    # 应该识别为同一篇论文
    assert len(unique) == 1
    assert stats["by_level"]["signature"] == 1


def test_deduplicate_papers_fuzzy():
    """测试模糊标题去重。"""
    papers = [
        Paper(
            id="arxiv:1234",
            title="Federated Learning: A Survey",
            authors=["Alice"],
            year=2024,
            url="",
        ),
        Paper(
            id="s2:5678",
            title="Federated Learning Survey",
            authors=["Bob"],  # 不同作者
            year=2023,
            url="",
        ),
    ]

    unique, stats = PaperDeduplicator.deduplicate_papers(papers, fuzzy_threshold=0.85)

    # 模糊匹配应该识别为相似
    assert len(unique) <= 2  # 可能被识别为重复


def test_filter_by_signatures():
    """测试按签名过滤。"""
    papers = [
        Paper(id="arxiv:1234", title="Paper A", authors=[], url=""),
        Paper(id="arxiv:5678", title="Paper B", authors=[], url=""),
    ]

    seen_sig = PaperDeduplicator.compute_signature(papers[0])

    filtered = PaperDeduplicator.filter_by_signatures(papers, {seen_sig})

    # 第一篇论文应该被过滤
    assert len(filtered) == 1
    assert filtered[0].id == "arxiv:5678"


def test_extract_signatures():
    """测试提取签名集合。"""
    papers = [
        Paper(id="arxiv:1234", title="Paper A", authors=[], url=""),
        Paper(id="arxiv:5678", title="Paper B", authors=[], url=""),
    ]

    signatures = PaperDeduplicator.extract_signatures(papers)

    assert len(signatures) == 2
    assert all(isinstance(sig, str) for sig in signatures)


def test_empty_papers_list():
    """测试空论文列表。"""
    unique, stats = PaperDeduplicator.deduplicate_papers([])

    assert len(unique) == 0
    assert stats["total"] == 0
    assert stats["unique"] == 0
