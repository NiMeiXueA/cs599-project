"""语义相似度计算工具模块。"""

import numpy as np
from scipy.spatial.distance import cosine

from models.schemas import Paper
from utils.logger import get_logger

logger = get_logger(__name__)


def normalize_citation(citation_count: int | None, max_citations: int = 10000) -> float:
    """归一化引用次数到 [0, 1] 区间。

    使用对数缩放避免高引用论文主导排序。

    Args:
        citation_count: 原始引用次数
        max_citations: 参考最大值（对数缩放）

    Returns:
        归一化后的分数 [0, 1]
    """
    if not citation_count or citation_count <= 0:
        return 0.1  # 无引用论文的基础分
    return min(1.0, np.log1p(citation_count) / np.log1p(max_citations))


def compute_paper_text(paper: Paper) -> str:
    """生成用于嵌入计算的论文文本。

    Args:
        paper: 论文对象

    Returns:
        组合后的文本（标题 + 摘要）
    """
    parts = [paper.title]
    if paper.abstract:
        parts.append(paper.abstract)
    if paper.keywords:
        parts.append(" ".join(paper.keywords))
    return " ".join(parts)


def rank_papers_by_relevance(
    query: str,
    papers: list[Paper],
    memory_system,
) -> list[tuple[Paper, float]]:
    """按语义相似度对论文排序。

    Args:
        query: 查询文本
        papers: 论文列表
        memory_system: MemorySystem 实例（用于 embed() 方法）

    Returns:
        排序后的 (论文, 相似度分数) 列表，按相似度降序
    """
    if not papers:
        return []

    # 计算查询嵌入（只计算一次）
    query_embedding = memory_system.embed(query)

    results = []
    for paper in papers:
        paper_text = compute_paper_text(paper)
        paper_embedding = memory_system.embed(paper_text)
        # cosine 返回距离，1 - distance = 相似度
        similarity = 1 - cosine(query_embedding, paper_embedding)
        results.append((paper, float(similarity)))

    # 按相似度降序排序
    results.sort(key=lambda x: x[1], reverse=True)
    logger.info(f"Ranked {len(results)} papers by relevance, avg similarity: {np.mean([s for _, s in results]):.3f}")
    return results


def filter_by_relevance(
    papers: list[Paper],
    scores: list[float],
    threshold: float,
) -> list[Paper]:
    """按相关性阈值过滤论文。

    Args:
        papers: 论文列表
        scores: 对应的相关性分数列表
        threshold: 最低相似度阈值

    Returns:
        过滤后的论文列表
    """
    filtered = [p for p, s in zip(papers, scores) if s >= threshold]
    logger.info(f"Filtered {len(filtered)}/{len(papers)} papers with threshold {threshold}")
    return filtered
