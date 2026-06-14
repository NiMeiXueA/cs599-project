# -*- coding: utf-8 -*-
"""论文去重模块。"""

import hashlib
import re
from difflib import SequenceMatcher
from typing import Any

from models.schemas import Paper
from utils.logger import get_logger

logger = get_logger(__name__)


class PaperDeduplicator:
    """论文去重器 - 多层级去重策略。"""

    # 去重层级
    LEVEL_EXACT_ID = "exact_id"
    LEVEL_SIGNATURE = "signature"
    LEVEL_FUZZY_TITLE = "fuzzy_title"

    @staticmethod
    def normalize_title(title: str) -> str:
        """标准化论文标题。

        - 转小写
        - 去除多余空格
        - 去除标点符号
        - 去除常见停用词

        Args:
            title: 原始标题

        Returns:
            标准化后的标题
        """
        if not title:
            return ""

        # 转小写
        normalized = title.lower().strip()

        # 去除多余空格
        normalized = re.sub(r'\s+', ' ', normalized)

        # 去除标点符号（保留字母数字和空格）
        normalized = re.sub(r'[^\w\s]', '', normalized)

        # 去除常见前缀/后缀
        prefixes_to_remove = ['a ', 'an ', 'the ', 'this ', 'that ']
        for prefix in prefixes_to_remove:
            if normalized.startswith(prefix):
                normalized = normalized[len(prefix):]

        return normalized.strip()

    @staticmethod
    def compute_title_hash(title: str) -> str:
        """计算标题哈希值。

        Args:
            title: 论文标题

        Returns:
            标题的 MD5 哈希值
        """
        normalized = PaperDeduplicator.normalize_title(title)
        return hashlib.md5(normalized.encode()).hexdigest()

    @staticmethod
    def compute_signature(paper: Paper) -> str:
        """计算论文唯一签名。

        组合标题哈希 + 主要作者 + 年份，用于跨数据源去重。

        Args:
            paper: 论文对象

        Returns:
            论文签名
        """
        title_hash = PaperDeduplicator.compute_title_hash(paper.title)

        # 取前两个作者（排序后）
        authors = sorted(paper.authors)[:2] if paper.authors else []
        authors_str = "|".join(authors).lower()

        # 年份
        year = str(paper.year) if paper.year else "0000"

        # 组合签名
        signature_data = f"{title_hash}:{authors_str}:{year}"
        return hashlib.md5(signature_data.encode()).hexdigest()

    @staticmethod
    def fuzzy_title_match(title1: str, title2: str, threshold: float = 0.9) -> bool:
        """模糊标题匹配。

        使用 SequenceMatcher 计算标题相似度。

        Args:
            title1: 标题1
            title2: 标题2
            threshold: 相似度阈值（0-1）

        Returns:
            是否匹配
        """
        if not title1 or not title2:
            return False

        norm1 = PaperDeduplicator.normalize_title(title1)
        norm2 = PaperDeduplicator.normalize_title(title2)

        # 如果完全相同
        if norm1 == norm2:
            return True

        # 计算相似度
        ratio = SequenceMatcher(None, norm1, norm2).ratio()
        return ratio >= threshold

    @classmethod
    def deduplicate_papers(
        cls,
        papers: list[Paper],
        fuzzy_threshold: float = 0.9,
    ) -> tuple[list[Paper], dict[str, Any]]:
        """去重论文列表。

        多层级去重策略：
        1. 精确 ID 去重
        2. 签名去重（标题 + 作者 + 年份）
        3. 模糊标题去重

        Args:
            papers: 论文列表
            fuzzy_threshold: 模糊匹配阈值

        Returns:
            (去重后的论文列表, 统计信息)
        """
        if not papers:
            return [], {
                "total": 0,
                "unique": 0,
                "duplicates": 0,
                "by_level": {
                    cls.LEVEL_EXACT_ID: 0,
                    cls.LEVEL_SIGNATURE: 0,
                    cls.LEVEL_FUZZY_TITLE: 0,
                },
            }

        stats = {
            "total": len(papers),
            "unique": 0,
            "duplicates": 0,
            "by_level": {
                cls.LEVEL_EXACT_ID: 0,
                cls.LEVEL_SIGNATURE: 0,
                cls.LEVEL_FUZZY_TITLE: 0,
            },
        }

        # 第一层：精确 ID 去重
        seen_ids: set[str] = set()
        unique_by_id: list[Paper] = []

        for paper in papers:
            if paper.id not in seen_ids:
                seen_ids.add(paper.id)
                unique_by_id.append(paper)
            else:
                stats["by_level"][cls.LEVEL_EXACT_ID] += 1

        # 第二层：签名去重
        seen_signatures: set[str] = set()
        unique_by_sig: list[Paper] = []

        for paper in unique_by_id:
            sig = cls.compute_signature(paper)
            if sig not in seen_signatures:
                seen_signatures.add(sig)
                unique_by_sig.append(paper)
            else:
                stats["by_level"][cls.LEVEL_SIGNATURE] += 1

        # 第三层：模糊标题去重
        unique_final: list[Paper] = []
        seen_title_hashes: set[str] = set()

        for paper in unique_by_sig:
            title_hash = cls.compute_title_hash(paper.title)
            is_duplicate = False

            # 检查是否与已见论文标题相似
            if title_hash in seen_title_hashes:
                continue

            # 模糊匹配检查
            for existing in unique_final:
                if cls.fuzzy_title_match(paper.title, existing.title, fuzzy_threshold):
                    stats["by_level"][cls.LEVEL_FUZZY_TITLE] += 1
                    is_duplicate = True
                    # 保留引用数更高的论文
                    if paper.citation_count and (
                        not existing.citation_count or paper.citation_count > existing.citation_count
                    ):
                        unique_final.remove(existing)
                        unique_final.append(paper)
                    break

            if not is_duplicate:
                seen_title_hashes.add(title_hash)
                unique_final.append(paper)

        stats["unique"] = len(unique_final)
        stats["duplicates"] = stats["total"] - stats["unique"]

        logger.info(
            f"Deduplication: {stats['total']} -> {stats['unique']} "
            f"(removed {stats['duplicates']} duplicates: "
            f"ID={stats['by_level'][cls.LEVEL_EXACT_ID]}, "
            f"Sig={stats['by_level'][cls.LEVEL_SIGNATURE]}, "
            f"Fuzzy={stats['by_level'][cls.LEVEL_FUZZY_TITLE]})"
        )

        return unique_final, stats

    @classmethod
    def filter_by_signatures(
        cls,
        papers: list[Paper],
        seen_signatures: set[str],
    ) -> list[Paper]:
        """过滤掉已见签名的论文。

        Args:
            papers: 论文列表
            seen_signatures: 已见签名集合

        Returns:
            未见过的论文列表
        """
        unseen = []
        for paper in papers:
            sig = cls.compute_signature(paper)
            if sig not in seen_signatures:
                unseen.append(paper)

        if len(papers) > len(unseen):
            logger.info(f"Filtered {len(papers) - len(unseen)} already-seen papers")

        return unseen

    @classmethod
    def extract_signatures(cls, papers: list[Paper]) -> set[str]:
        """提取论文签名集合。

        Args:
            papers: 论文列表

        Returns:
            签名集合
        """
        return {cls.compute_signature(p) for p in papers}
