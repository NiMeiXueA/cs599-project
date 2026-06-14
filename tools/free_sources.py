"""免费学术数据源搜索工具。

集成的免费数据源：
1. OpenAlex - 最全面的开源学术索引（完全免费，无限制）
2. PubMed - 生物医学领域权威数据库（完全免费）
3. Crossref - DOI和学术元数据（免费，带限流）
4. CORE - 开放获取论文聚合器（免费）
5. Unpaywall - 开放获取定位器（免费）
6. DataCite - 学术数据索引（免费）
"""

import asyncio
import re
from collections import Counter
from datetime import datetime
from typing import Any

import aiohttp
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

from models.schemas import Paper
from tools.base import BaseTool, BaseToolInput
from tools.search import SearchPapersInput
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


# ============================================================================
# 领域识别系统
# ============================================================================

class ResearchDomain(BaseModel):
    """研究领域模型。"""
    name: str = Field(description="领域名称")
    keywords: list[str] = Field(default_factory=list, description="领域关键词")
    sources: list[str] = Field(default_factory=list, description="推荐数据源")
    description: str = Field(default="", description="领域描述")


# 预定义研究领域映射
DOMAIN_KEYWORDS: dict[str, ResearchDomain] = {
    "biomedical": ResearchDomain(
        name="生物医学",
        keywords=[
            "medicine", "medical", "health", "disease", "clinical", "patient",
            "biology", "biomedical", "pharmaceutical", "therapy", "treatment",
            "cancer", "virus", "vaccine", "genetics", "genomics", "proteomics",
            "neuroscience", "immunology", "pathology", "epidemiology", "public health",
            "医学", "生物", "健康", "疾病", "临床", "癌症", "病毒", "疫苗", "基因"
        ],
        sources=["pubmed", "openalex", "crossref"],
        description="医学、生物学、生命科学相关研究"
    ),
    "computer_science": ResearchDomain(
        name="计算机科学",
        keywords=[
            "machine learning", "deep learning", "artificial intelligence", "neural network",
            "computer vision", "natural language processing", "nlp", "algorithm",
            "software", "programming", "database", "distributed system", "cloud computing",
            "cybersecurity", "information retrieval", "data mining", "big data",
            "机器学习", "深度学习", "人工智能", "算法", "软件", "数据库", "大数据"
        ],
        sources=["arxiv", "semantic_scholar", "openalex"],
        description="计算机科学、人工智能、软件工程相关研究"
    ),
    "physics": ResearchDomain(
        name="物理学",
        keywords=[
            "physics", "quantum", "particle", "astrophysics", "cosmology",
            "thermodynamics", "mechanics", "optics", "electromagnetism",
            "condensed matter", "plasma", "nuclear", "acoustics",
            "物理", "量子", "天文", "力学", "光学", "热力学"
        ],
        sources=["arxiv", "openalex"],
        description="物理学、天文学、材料科学相关研究"
    ),
    "chemistry": ResearchDomain(
        name="化学",
        keywords=[
            "chemistry", "chemical", "molecule", "reaction", "catalysis",
            "organic", "inorganic", "analytical", "biochemistry", "polymer",
            "nanomaterial", "spectroscopy", "synthesis",
            "化学", "分子", "反应", "催化", "有机", "材料"
        ],
        sources=["pubmed", "openalex", "crossref"],
        description="化学、材料科学相关研究"
    ),
    "engineering": ResearchDomain(
        name="工程学",
        keywords=[
            "engineering", "mechanical", "electrical", "civil", "structural",
            "robotics", "control system", "signal processing", "telecommunication",
            "manufacturing", "industrial", "aerospace",
            "工程", "机械", "电气", "土木", "机器人", "控制"
        ],
        sources=["openalex", "crossref", "core"],
        description="工程学、机械、电气、土木相关研究"
    ),
    "social_science": ResearchDomain(
        name="社会科学",
        keywords=[
            "economics", "sociology", "psychology", "political science",
            "education", "management", "business", "marketing", "finance",
            "anthropology", "communication", "media studies",
            "经济", "社会", "心理", "政治", "教育", "管理", "商业"
        ],
        sources=["openalex", "crossref", "core"],
        description="社会科学、经济学、管理学相关研究"
    ),
    "humanities": ResearchDomain(
        name="人文科学",
        keywords=[
            "history", "philosophy", "literature", "linguistics", "religion",
            "cultural studies", "art history", "musicology", "archaeology",
            "历史", "哲学", "文学", "语言", "宗教", "文化", "艺术"
        ],
        sources=["crossref", "core", "datacite"],
        description="历史、哲学、文学、语言学相关研究"
    ),
    "environmental": ResearchDomain(
        name="环境科学",
        keywords=[
            "environment", "climate", "ecology", "sustainability", "biodiversity",
            "conservation", "pollution", "renewable energy", "climate change",
            "environmental science", "ecosystem", "green",
            "环境", "气候", "生态", "可持续", "污染", "能源"
        ],
        sources=["pubmed", "openalex", "crossref"],
        description="环境科学、生态学、气候研究"
    ),
    "mathematics": ResearchDomain(
        name="数学",
        keywords=[
            "mathematics", "statistics", "probability", "calculus", "algebra",
            "geometry", "topology", "number theory", "combinatorics", "optimization",
            "数学", "统计", "概率", "代数", "几何", "拓扑", "优化"
        ],
        sources=["arxiv", "openalex"],
        description="纯数学、应用数学、统计学相关研究"
    ),
    "general": ResearchDomain(
        name="综合/通用",
        keywords=[],
        sources=["openalex", "crossref", "semantic_scholar"],
        description="通用学术搜索"
    ),
}


class DomainClassifier:
    """领域分类器 - 识别查询所属的研究领域。"""

    @classmethod
    def classify(cls, query: str) -> list[tuple[str, float]]:
        """分类查询到研究领域。

        Args:
            query: 搜索查询字符串

        Returns:
            领域置信度列表 [(领域名, 置信度), ...]
        """
        query_lower = query.lower()
        scores = []

        for domain_key, domain in DOMAIN_KEYWORDS.items():
            if domain_key == "general":
                continue

            score = 0.0
            matched_keywords = []

            for keyword in domain.keywords:
                if keyword.lower() in query_lower:
                    # 完全匹配加分更高
                    if keyword.lower() == query_lower:
                        score += 2.0
                    else:
                        score += 1.0
                    matched_keywords.append(keyword)

            if score > 0:
                scores.append((domain_key, score))

        # 按分数排序
        scores.sort(key=lambda x: x[1], reverse=True)

        # 归一化分数
        if scores:
            max_score = scores[0][1]
            normalized = [(name, score / max_score) for name, score in scores]
            return normalized

        return [("general", 1.0)]

    @classmethod
    def get_primary_domain(cls, query: str) -> ResearchDomain:
        """获取主要研究领域。

        Args:
            query: 搜索查询字符串

        Returns:
            主要研究领域
        """
        domains = cls.classify(query)
        primary_name = domains[0][0] if domains else "general"
        return DOMAIN_KEYWORDS.get(primary_name, DOMAIN_KEYWORDS["general"])

    @classmethod
    def extract_keywords(cls, query: str) -> list[str]:
        """从查询中提取关键词。

        Args:
            query: 搜索查询字符串

        Returns:
            关键词列表
        """
        # 移除停用词
        stopwords = {
            "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
            "of", "with", "by", "from", "as", "is", "was", "are", "were", "be",
            "this", "that", "these", "those", "about", "into", "through", "during",
            "before", "after", "above", "below", "between", "under", "again",
            "further", "then", "once", "here", "there", "when", "where", "why",
            "how", "all", "each", "few", "more", "most", "other", "some", "such",
            "no", "nor", "not", "only", "own", "same", "so", "than", "too",
            "研究", "论文", "文章", "综述", "分析", "关于", "以及", "进行", "通过"
        }

        # 分词（简单的空格和标点分割）
        words = re.findall(r'\b[\w-]+\b', query.lower())

        # 过滤停用词和短词
        keywords = [w for w in words if w not in stopwords and len(w) > 2]

        return list(set(keywords))


# ============================================================================
# 智能数据源选择器
# ============================================================================

class SourceSelector:
    """数据源选择器 - 根据领域选择最佳数据源。"""

    # 数据源能力配置
    SOURCE_CAPABILITIES: dict[str, dict[str, Any]] = {
        "openalex": {
            "coverage": 2.5e8,  # 2.5亿论文
            "domains": ["all"],
            "rate_limit": float("inf"),  # 无限制
            "requires_key": False,
            "priority": 1,
        },
        "pubmed": {
            "coverage": 35e6,  # 3500万
            "domains": ["biomedical", "chemistry", "environmental"],
            "rate_limit": 3,  # 每秒3请求
            "requires_key": False,
            "priority": 1,
        },
        "arxiv": {
            "coverage": 2e6,  # 200万
            "domains": ["computer_science", "physics", "mathematics"],
            "rate_limit": 1,
            "requires_key": False,
            "priority": 2,
        },
        "semantic_scholar": {
            "coverage": 200e6,  # 2亿
            "domains": ["all"],
            "rate_limit": 100,  # 每分钟100请求（5/秒）
            "requires_key": False,
            "priority": 1,
        },
        "crossref": {
            "coverage": 140e6,  # 1.4亿
            "domains": ["all"],
            "rate_limit": 50,  # 每秒50请求
            "requires_key": False,
            "priority": 2,
        },
        "core": {
            "coverage": 30e6,  # 3000万
            "domains": ["social_science", "humanities", "engineering"],
            "rate_limit": 200,  # 每日200请求（无key）
            "requires_key": True,
            "priority": 3,
        },
        "datacite": {
            "coverage": 20e6,  # 2000万
            "domains": ["all"],
            "rate_limit": float("inf"),
            "requires_key": False,
            "priority": 3,
        },
    }

    @classmethod
    def select_sources(
        cls,
        query: str,
        max_sources: int = 4,
        exclude_sources: list[str] | None = None,
        require_full_text: bool = False,
    ) -> list[str]:
        """根据查询选择最佳数据源。

        Args:
            query: 搜索查询
            max_sources: 最大数据源数量
            exclude_sources: 排除的数据源
            require_full_text: 是否要求全文获取能力

        Returns:
            选中的数据源列表
        """
        exclude = exclude_sources or []
        primary_domain = DomainClassifier.get_primary_domain(query)

        # 基础候选：领域推荐数据源
        candidates = {source: 0 for source in primary_domain.sources}

        # 添加通用数据源
        for source, caps in cls.SOURCE_CAPABILITIES.items():
            if source in exclude:
                continue
            if "all" in caps["domains"]:
                if source not in candidates:
                    candidates[source] = 0

        # 检查 API Key 要求
        for source in list(candidates.keys()):
            if cls.SOURCE_CAPABILITIES[source]["requires_key"]:
                if source == "core" and not config.api.core_api_key:
                    del candidates[source]

        # 如果需要全文，优先 CORE
        if require_full_text and "core" in candidates and config.api.core_api_key:
            candidates["core"] += 10

        # 按优先级和覆盖面评分
        scored_sources = []
        for source in candidates.keys():
            caps = cls.SOURCE_CAPABILITIES[source]
            score = 100 - caps["priority"] * 10  # 优先级越高分数越高
            score += min(caps["coverage"] / 1e6, 50)  # 覆盖面加分
            scored_sources.append((source, score))

        # 按分数排序
        scored_sources.sort(key=lambda x: x[1], reverse=True)

        # 返回前 N 个
        selected = [s[0] for s in scored_sources[:max_sources]]

        logger.info(
            f"Selected sources for query '{query}' "
            f"(domain: {primary_domain.name}): {selected}"
        )

        return selected


# ============================================================================
# 搜索结果评分模型
# ============================================================================

class SearchMetrics(BaseModel):
    """搜索指标统计。"""
    total_papers: int = 0
    papers_by_source: dict[str, int] = Field(default_factory=dict)
    search_duration: float = 0.0
    dedup_removed: int = 0
    avg_citation_count: float = 0.0
    year_distribution: dict[int, int] = Field(default_factory=dict)
    top_venues: list[tuple[str, int]] = Field(default_factory=list)


class PaperRelevanceScore(BaseModel):
    """论文相关性评分。"""
    paper_id: str
    relevance_score: float = 0.0
    citation_score: float = 0.0
    recency_score: float = 0.0
    venue_score: float = 0.0
    total_score: float = 0.0
    reasons: list[str] = Field(default_factory=list)


# ============================================================================
# 智能筛选器
# ============================================================================

class ResultFilter:
    """结果筛选器 - 对搜索结果进行评分、过滤和排序。"""

    def __init__(
        self,
        query_keywords: list[str] | None = None,
        min_year: int | None = None,
        max_year: int | None = None,
        min_citations: int | None = None,
        require_abstract: bool = False,
        recency_weight: float = 0.3,
        citation_weight: float = 0.4,
        relevance_weight: float = 0.3,
    ):
        """初始化筛选器。

        Args:
            query_keywords: 查询关键词
            min_year: 最小年份
            max_year: 最大年份
            min_citations: 最小引用数
            require_abstract: 是否要求有摘要
            recency_weight: 时间权重
            citation_weight: 引用权重
            relevance_weight: 相关性权重
        """
        self.query_keywords = query_keywords or []
        self.min_year = min_year
        self.max_year = max_year
        self.min_citations = min_citations
        self.require_abstract = require_abstract
        self.recency_weight = recency_weight
        self.citation_weight = citation_weight
        self.relevance_weight = relevance_weight

        # 当前年份用于计算新近度
        self.current_year = datetime.now().year

    def score_paper(self, paper: Paper) -> PaperRelevanceScore:
        """为单篇论文评分。

        Args:
            paper: 论文对象

        Returns:
            评分结果
        """
        score = PaperRelevanceScore(paper_id=paper.id)

        # 1. 新近度评分 (0-1)
        if paper.year:
            years_old = self.current_year - paper.year
            # 5年内的论文得分高
            if years_old <= 1:
                score.recency_score = 1.0
                score.reasons.append("发表在1年内")
            elif years_old <= 3:
                score.recency_score = 0.8
                score.reasons.append("发表在3年内")
            elif years_old <= 5:
                score.recency_score = 0.6
                score.reasons.append("发表在5年内")
            elif years_old <= 10:
                score.recency_score = 0.3
            else:
                score.recency_score = 0.1

        # 2. 引用评分 (0-1)
        citations = paper.citation_count or 0
        if citations >= 100:
            score.citation_score = 1.0
            score.reasons.append(f"高被引({citations}次)")
        elif citations >= 50:
            score.citation_score = 0.8
            score.reasons.append(f"较高被引({citations}次)")
        elif citations >= 20:
            score.citation_score = 0.6
        elif citations >= 10:
            score.citation_score = 0.4
        elif citations >= 5:
            score.citation_score = 0.2
        else:
            score.citation_score = 0.0

        # 3. 相关性评分 (0-1)
        if self.query_keywords:
            title_lower = paper.title.lower()
            abstract_lower = paper.abstract.lower()

            matched_keywords = 0
            for keyword in self.query_keywords:
                if keyword.lower() in title_lower:
                    matched_keywords += 2
                elif keyword.lower() in abstract_lower:
                    matched_keywords += 1

            score.relevance_score = min(matched_keywords / len(self.query_keywords), 1.0)
            if matched_keywords > 0:
                score.reasons.append(f"匹配{matched_keywords}个关键词")

        # 4. 会议/期刊评分
        if paper.metadata.get("journal_is_top"):
            score.venue_score = 1.0
            score.reasons.append("顶级期刊/会议")
        elif paper.journal_rating == "Q1":
            score.venue_score = 0.8
            score.reasons.append("Q1期刊")
        elif paper.journal_rating in ("Q2", "Q3"):
            score.venue_score = 0.5

        # 计算总分
        score.total_score = (
            score.recency_score * self.recency_weight +
            score.citation_score * self.citation_weight +
            score.relevance_score * self.relevance_weight +
            score.venue_score * 0.1
        )

        return score

    def filter(
        self,
        papers: list[Paper],
        max_results: int | None = None,
    ) -> tuple[list[Paper], SearchMetrics]:
        """筛选和排序论文。

        Args:
            papers: 论文列表
            max_results: 最大返回结果数

        Returns:
            (筛选后的论文列表, 搜索指标)
        """
        metrics = SearchMetrics()
        metrics.total_papers = len(papers)

        # 1. 硬性过滤
        filtered = []
        for paper in papers:
            # 年份过滤
            if self.min_year and paper.year and paper.year < self.min_year:
                continue
            if self.max_year and paper.year and paper.year > self.max_year:
                continue

            # 引用数过滤
            if self.min_citations and (paper.citation_count or 0) < self.min_citations:
                continue

            # 摘要过滤
            if self.require_abstract and not paper.abstract:
                continue

            filtered.append(paper)

        # 2. 评分和排序
        scored_papers = []
        for paper in filtered:
            score = self.score_paper(paper)
            scored_papers.append((paper, score))

        scored_papers.sort(key=lambda x: x[1].total_score, reverse=True)

        # 3. 取前N个结果
        results = [p[0] for p in scored_papers[:max_results]] if max_results else [p[0] for p in scored_papers]

        # 4. 计算指标
        metrics.papers_by_source = {}
        metrics.year_distribution = {}
        citations = []

        for paper in papers:
            source = paper.source
            metrics.papers_by_source[source] = metrics.papers_by_source.get(source, 0) + 1

            if paper.year:
                metrics.year_distribution[paper.year] = metrics.year_distribution.get(paper.year, 0) + 1

            if paper.citation_count:
                citations.append(paper.citation_count)

        if citations:
            metrics.avg_citation_count = sum(citations) / len(citations)

        # 顶级期刊/会议
        venue_counts: Counter = Counter()
        for paper in papers:
            if paper.venue:
                venue_counts[paper.venue] += 1

        metrics.top_venues = venue_counts.most_common(10)

        metrics.total_papers = len(results)
        metrics.dedup_removed = len(papers) - len(filtered)

        logger.info(f"Filtered {len(papers)} -> {len(results)} papers")

        return results, metrics


# ============================================================================
# 结果总结器
# ============================================================================

class ResearchSummary(BaseModel):
    """研究总结。"""
    query: str
    domain: str
    total_papers: int
    sources_used: list[str]
    paper_summaries: list[dict[str, Any]] = Field(default_factory=list)
    research_directions: list[str] = Field(default_factory=list)
    key_findings: list[str] = Field(default_factory=list)
    methodologies: list[str] = Field(default_factory=list)
    venues: list[tuple[str, int]] = Field(default_factory=list)
    year_range: tuple[int, int] | None = None
    avg_citations: float = 0.0
    search_duration: float = 0.0
    generated_at: datetime = Field(default_factory=datetime.now)


class ResultSummarizer:
    """结果总结器 - 生成结构化摘要。"""

    @classmethod
    def summarize(
        cls,
        papers: list[Paper],
        query: str,
        metrics: SearchMetrics,
        domain: ResearchDomain | None = None,
    ) -> ResearchSummary:
        """生成搜索结果摘要。

        Args:
            papers: 论文列表
            query: 搜索查询
            metrics: 搜索指标
            domain: 研究领域

        Returns:
            研究总结
        """
        domain = domain or DomainClassifier.get_primary_domain(query)

        # 提取论文基本信息
        paper_summaries = []
        for paper in papers[:20]:  # 只总结前20篇
            paper_summaries.append({
                "id": paper.id,
                "title": paper.title,
                "authors": paper.authors[:3] if paper.authors else [],
                "year": paper.year,
                "venue": paper.venue,
                "citations": paper.citation_count,
                "url": paper.url,
            })

        # 分析研究方向（从标题中提取）
        research_directions = cls._extract_directions(papers)

        # 提取关键发现（从摘要中）
        key_findings = cls._extract_findings(papers)

        # 分析研究方法
        methodologies = cls._extract_methodologies(papers)

        # 年份范围
        years = [p.year for p in papers if p.year]
        year_range = (min(years), max(years)) if years else None

        summary = ResearchSummary(
            query=query,
            domain=domain.name,
            total_papers=len(papers),
            sources_used=list(metrics.papers_by_source.keys()),
            paper_summaries=paper_summaries,
            research_directions=research_directions,
            key_findings=key_findings,
            methodologies=methodologies,
            venues=metrics.top_venues[:5],
            year_range=year_range,
            avg_citations=metrics.avg_citation_count,
            search_duration=metrics.search_duration,
        )

        return summary

    @classmethod
    def _extract_directions(cls, papers: list[Paper]) -> list[str]:
        """从论文标题提取研究方向。"""
        # 常见研究方向模式
        patterns = [
            r"(?:using|based on|with|via)\s+(\w+(?:\s+\w+){0,2})",
            r"(?:analysis|study|of|for|in)\s+(\w+(?:\s+\w+){0,2})",
        ]

        directions: Counter = Counter()

        for paper in papers[:50]:
            title_lower = paper.title.lower()

            for pattern in patterns:
                matches = re.findall(pattern, title_lower)
                for match in matches:
                    if len(match.split()) >= 2:
                        directions[match] += 1

        return [d[0] for d in directions.most_common(10)]

    @classmethod
    def _extract_findings(cls, papers: list[Paper]) -> list[str]:
        """从摘要提取关键发现。"""
        findings = []

        # 关键词模式
        finding_patterns = [
            r"(?:we find|we show|results indicate|study reveals?|demonstrat(?:e|es|ed))",
            r"(?:significant improvement|better performance|outperform(?:e|s|ed))",
            r"(?:novel|new|innovative) approach",
        ]

        for paper in papers[:10]:
            if not paper.abstract:
                continue

            abstract_lower = paper.abstract.lower()

            for pattern in finding_patterns:
                if re.search(pattern, abstract_lower):
                    # 提取包含关键词的句子
                    sentences = re.split(r'[.!?]+', paper.abstract)
                    for sentence in sentences:
                        if re.search(pattern, sentence.lower()):
                            finding = sentence.strip()[:150]
                            if finding not in findings:
                                findings.append(f"{finding}...")
                            break

        return findings[:8]

    @classmethod
    def _extract_methodologies(cls, papers: list[Paper]) -> list[str]:
        """提取研究方法。"""
        method_keywords: Counter = Counter()

        methods = [
            "deep learning", "machine learning", "neural network",
            "survey", "systematic review", "meta-analysis",
            "randomized trial", "case study", "experimental",
            "simulation", "theoretical", "empirical",
            "qualitative", "quantitative", "mixed methods",
            "convolutional", "recurrent", "transformer", "attention",
            "reinforcement learning", "supervised", "unsupervised",
        ]

        for paper in papers:
            text = f"{paper.title} {paper.abstract}".lower()

            for method in methods:
                if method in text:
                    method_keywords[method] += 1

        return [m[0] for m in method_keywords.most_common(8)]


# ============================================================================
# 并行搜索协调器
# ============================================================================

class ParallelSearchInput(BaseToolInput):
    """并行搜索输入。"""
    query: str = Field(description="搜索查询")
    max_results: int = Field(default=50, description="总最大结果数")
    max_sources: int = Field(default=4, description="使用数据源数量")
    year_range: tuple[int, int] | None = Field(default=None, description="年份范围")
    min_year: int | None = Field(default=None, description="最小年份")
    max_year: int | None = Field(default=None, description="最大年份")
    min_citations: int | None = Field(default=None, description="最小引用数")
    require_abstract: bool = Field(default=False, description="是否要求摘要")
    sources: list[str] | None = Field(default=None, description="指定数据源")
    exclude_sources: list[str] | None = Field(default=None, description="排除数据源")
    auto_select_sources: bool = Field(default=True, description="自动选择数据源")


class ParallelSearchResult(BaseModel):
    """并行搜索结果。"""
    papers: list[Paper]
    summary: ResearchSummary
    metrics: SearchMetrics
    domain: ResearchDomain


class ParallelSearchCoordinator(BaseTool):
    """并行搜索协调器 - 智能并行学术论文搜索系统。

    功能：
    1. 问题分析与领域识别
    2. 智能数据源选择
    3. 并行搜索实现
    4. 智能筛选
    5. 结果总结
    """

    name = "parallel_search"
    description = (
        "智能并行学术论文搜索系统。自动识别研究领域、选择最佳数据源、"
        "并行搜索多个数据源、智能筛选结果并生成结构化摘要。"
    )
    args_schema = ParallelSearchInput

    @classmethod
    async def run(cls, search_input: ParallelSearchInput) -> ParallelSearchResult:
        """执行并行搜索。

        Args:
            search_input: 搜索输入

        Returns:
            搜索结果
        """
        import time

        start_time = time.time()

        logger.info(f"Starting parallel search for: {search_input.query}")

        # 1. 领域识别
        domain = DomainClassifier.get_primary_domain(search_input.query)
        keywords = DomainClassifier.extract_keywords(search_input.query)

        logger.info(f"Identified domain: {domain.name}, keywords: {keywords}")

        # 2. 数据源选择
        if search_input.auto_select_sources:
            sources_to_use = SourceSelector.select_sources(
                query=search_input.query,
                max_sources=search_input.max_sources,
                exclude_sources=search_input.exclude_sources,
            )
        else:
            sources_to_use = search_input.sources or SourceSelector.select_sources(
                query=search_input.query,
                max_sources=search_input.max_sources,
            )

        # 3. 并行搜索
        all_papers = await cls._parallel_search(
            query=search_input.query,
            sources=sources_to_use,
            max_results_per_source=search_input.max_results // len(sources_to_use) + 10,
            year_range=search_input.year_range,
        )

        # 4. 去重
        from tools.search import CombinedSearchTool
        unique_papers = CombinedSearchTool._deduplicate_papers(all_papers)

        # 5. 智能筛选
        result_filter = ResultFilter(
            query_keywords=keywords,
            min_year=search_input.min_year,
            max_year=search_input.max_year,
            min_citations=search_input.min_citations,
            require_abstract=search_input.require_abstract,
        )

        filtered_papers, metrics = result_filter.filter(
            papers=unique_papers,
            max_results=search_input.max_results,
        )

        metrics.search_duration = time.time() - start_time

        # 6. 结果总结
        summary = ResultSummarizer.summarize(
            papers=filtered_papers,
            query=search_input.query,
            metrics=metrics,
            domain=domain,
        )

        logger.info(
            f"Parallel search completed: {len(filtered_papers)} papers "
            f"in {metrics.search_duration:.2f}s"
        )

        return ParallelSearchResult(
            papers=filtered_papers,
            summary=summary,
            metrics=metrics,
            domain=domain,
        )

    @classmethod
    async def _parallel_search(
        cls,
        query: str,
        sources: list[str],
        max_results_per_source: int,
        year_range: tuple[int, int] | None = None,
    ) -> list[Paper]:
        """并行搜索多个数据源。

        Args:
            query: 搜索查询
            sources: 数据源列表
            max_results_per_source: 每个数据源的最大结果数
            year_range: 年份范围

        Returns:
            合并的论文列表
        """
        # 导入所有搜索工具
        tools_map = {
            "openalex": OpenAlexSearchTool,
            "pubmed": PubmedSearchTool,
            "crossref": CrossrefSearchTool,
            "core": CoreSearchTool,
            "datacite": DataCiteSearchTool,
        }

        # 导入 Arxiv 和 Semantic Scholar（如果需要）
        if "arxiv" in sources or "semantic_scholar" in sources or "both" in sources:
            from tools.search import ArxivSearchTool, SemanticScholarSearchTool
            tools_map["arxiv"] = ArxivSearchTool
            tools_map["semantic_scholar"] = SemanticScholarSearchTool

        # 筛选可用工具
        search_tasks = []
        for source in sources:
            if source in tools_map:
                search_input = SearchPapersInput(
                    query=query,
                    max_results=max_results_per_source,
                    source=source,
                    year_range=year_range,
                )
                search_tasks.append(tools_map[source].run(search_input))
            else:
                logger.warning(f"Unknown source: {source}")

        # 并行执行
        results = await asyncio.gather(*search_tasks, return_exceptions=True)

        # 收集结果
        all_papers = []
        for i, result in enumerate(results):
            if isinstance(result, list):
                all_papers.extend(result)
                logger.info(f"{sources[i]}: {len(result)} papers")
            elif isinstance(result, Exception):
                logger.error(f"Error searching {sources[i]}: {result}")

        return all_papers

    @classmethod
    async def search_stream(
        cls,
        search_input: ParallelSearchInput,
    ):
        """流式搜索 - 逐步返回结果。

        Args:
            search_input: 搜索输入

        Yields:
            搜索进度和结果
        """
        import time

        start_time = time.time()

        # 1. 领域识别
        domain = DomainClassifier.get_primary_domain(search_input.query)
        keywords = DomainClassifier.extract_keywords(search_input.query)

        yield {
            "status": "analyzing",
            "message": f"识别研究领域: {domain.name}",
            "domain": domain.name,
            "keywords": keywords,
        }

        # 2. 数据源选择
        if search_input.auto_select_sources:
            sources_to_use = SourceSelector.select_sources(
                query=search_input.query,
                max_sources=search_input.max_sources,
                exclude_sources=search_input.exclude_sources,
            )
        else:
            sources_to_use = search_input.sources or ["openalex"]

        yield {
            "status": "sources_selected",
            "message": f"选择数据源: {', '.join(sources_to_use)}",
            "sources": sources_to_use,
        }

        # 3. 逐个搜索并返回
        all_papers = []
        results_by_source = {}

        for source in sources_to_use:
            yield {
                "status": "searching",
                "message": f"正在搜索 {source}...",
                "current_source": source,
            }

            papers = await cls._search_single_source(
                query=search_input.query,
                source=source,
                max_results=search_input.max_results // len(sources_to_use) + 10,
                year_range=search_input.year_range,
            )

            results_by_source[source] = papers
            all_papers.extend(papers)

            yield {
                "status": "source_complete",
                "message": f"{source} 找到 {len(papers)} 篇论文",
                "source": source,
                "count": len(papers),
                "papers": papers[:5],  # 返回前5篇预览
            }

        # 4. 去重和筛选
        yield {
            "status": "filtering",
            "message": "正在去重和筛选结果...",
        }

        from tools.search import CombinedSearchTool
        unique_papers = CombinedSearchTool._deduplicate_papers(all_papers)

        result_filter = ResultFilter(
            query_keywords=keywords,
            min_year=search_input.min_year,
            max_year=search_input.max_year,
            min_citations=search_input.min_citations,
        )

        filtered_papers, metrics = result_filter.filter(
            papers=unique_papers,
            max_results=search_input.max_results,
        )
        metrics.search_duration = time.time() - start_time
        metrics.papers_by_source = {
            s: len(results_by_source.get(s, [])) for s in sources_to_use
        }

        # 5. 生成摘要
        yield {
            "status": "summarizing",
            "message": "正在生成摘要...",
        }

        summary = ResultSummarizer.summarize(
            papers=filtered_papers,
            query=search_input.query,
            metrics=metrics,
            domain=domain,
        )

        # 6. 返回最终结果
        yield {
            "status": "complete",
            "message": f"搜索完成! 找到 {len(filtered_papers)} 篇相关论文",
            "result": ParallelSearchResult(
                papers=filtered_papers,
                summary=summary,
                metrics=metrics,
                domain=domain,
            ),
        }

    @classmethod
    async def _search_single_source(
        cls,
        query: str,
        source: str,
        max_results: int,
        year_range: tuple[int, int] | None = None,
    ) -> list[Paper]:
        """搜索单个数据源。

        Args:
            query: 搜索查询
            source: 数据源名称
            max_results: 最大结果数
            year_range: 年份范围

        Returns:
            论文列表
        """
        # 构建搜索输入
        search_input = SearchPapersInput(
            query=query,
            max_results=max_results,
            source=source,
            year_range=year_range,
        )

        # 根据数据源选择工具
        if source == "openalex":
            return await OpenAlexSearchTool.run(search_input)
        elif source == "pubmed":
            return await PubmedSearchTool.run(search_input)
        elif source == "crossref":
            return await CrossrefSearchTool.run(search_input)
        elif source == "core":
            return await CoreSearchTool.run(search_input)
        elif source == "datacite":
            return await DataCiteSearchTool.run(search_input)
        elif source in ("arxiv", "semantic_scholar", "both"):
            from tools.search import ArxivSearchTool, SemanticScholarSearchTool

            if source == "arxiv":
                return await ArxivSearchTool.run(search_input)
            elif source == "semantic_scholar":
                return await SemanticScholarSearchTool.run(search_input)
            else:
                results = await asyncio.gather(
                    ArxivSearchTool.run(search_input),
                    SemanticScholarSearchTool.run(search_input),
                )
                papers = []
                for r in results:
                    if isinstance(r, list):
                        papers.extend(r)
                return papers

        logger.warning(f"Unknown source: {source}")
        return []


# ============================================================================
# OpenAlex - 最全面的开源学术索引（2.5亿+论文，完全免费，无限制）
# ============================================================================

class OpenAlexSearchTool(BaseTool):
    """OpenAlex 论文搜索工具。

    OpenAlex 是完全免费的开源学术索引，包含：
    - 2.5亿+ 论文元数据
    - 9.5万+ 期刊
    - 11万+ 机构
    - 无 API 请求限制
    - 无需 API Key（可选 Key 提高限流）

    文档: https://docs.openalex.org/
    """

    name = "openalex_search"
    description = (
        "从 OpenAlex 搜索学术论文。OpenAlex 是完全免费的开源学术索引，"
        "涵盖所有学科领域的2.5亿+篇论文，无请求限制。"
    )
    args_schema = SearchPapersInput

    OPENALEX_API = "https://api.openalex.org"
    OPENALEX_MAILTO = "find-agent@local"  # OpenAlex 要求提供邮箱

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """执行 OpenAlex 搜索。

        Args:
            input: 搜索输入参数

        Returns:
            论文列表
        """
        logger.info(f"Searching OpenAlex for: {input.query}")

        # 构建查询参数
        params: dict[str, Any] = {
            "filter": f"title.search:{input.query}",
            "per-page": min(input.max_results, 200),  # OpenAlex 最大200
            "sort": "cited_by_count:desc",  # 按引用量排序
        }

        # 添加年份过滤
        if input.year_range:
            start_year, end_year = input.year_range
            params["filter"] += f",publication_year:{start_year}-{end_year}"

        # 发送请求
        headers = {}
        if config.api.openalex_api_key:
            headers["Authorization"] = f"Bearer {config.api.openalex_api_key}"
        else:
            headers["User-Agent"] = f"mailto:{cls.OPENALEX_MAILTO}"

        url = f"{cls.OPENALEX_API}/works"

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.get(url, params=params, headers=headers) as response:
                    response.raise_for_status()
                    data = await response.json()

            papers = []
            for work in data.get("results", []):
                # 提取作者
                authors = []
                if work.get("authorships"):
                    authors = [
                        author.get("author", {}).get("display_name", "")
                        for author in work["authorships"]
                        if author.get("author")
                    ]

                # 提取期刊/会议信息
                venue = None
                if work.get("primary_location"):
                    source = work["primary_location"].get("source")
                    if source:
                        venue = source.get("display_name")

                # 提取年份
                year = work.get("publication_year")

                # 构建URL
                url = work.get("id", "")
                if work.get("primary_location") and work["primary_location"].get("landing_page_url"):
                    url = work["primary_location"]["landing_page_url"]

                # 提取摘要
                abstract = work.get("abstract_inverted_index")
                if abstract and isinstance(abstract, dict):
                    # OpenAlex 存储倒排索引 {word: [pos1, pos2, ...], ...}
                    # 需要重建原始文本
                    word_positions = {}
                    for word, positions in abstract.items():
                        for pos in positions:
                            word_positions[pos] = word

                    # 按位置排序重建文本
                    if word_positions:
                        sorted_positions = sorted(word_positions.keys())
                        abstract_str = " ".join(word_positions[pos] for pos in sorted_positions)
                    else:
                        abstract_str = ""
                else:
                    abstract_str = work.get("abstract", "") or ""

                paper = Paper(
                    id=work.get("id", "").split("/")[-1] or f"oa-{work.get('corpusid', '')}",
                    title=work.get("title", ""),
                    authors=authors,
                    abstract=abstract_str,
                    year=year,
                    venue=venue,
                    url=url,
                    citation_count=work.get("cited_by_count"),
                    source="openalex",
                    keywords=work.get("concepts", [])[:5] if work.get("concepts") else [],
                    metadata={
                        "openalex_id": work.get("id"),
                        "corpus_id": work.get("corpusid"),
                        "type": work.get("type"),
                        "concepts": [c.get("display_name") for c in (work.get("concepts") or [])[:5]],
                    },
                )
                papers.append(paper)

            logger.info(f"Found {len(papers)} papers from OpenAlex")
            return papers

        except aiohttp.ClientError as e:
            logger.error(f"OpenAlex search error: {e}")
            return []


# ============================================================================
# PubMed - 生物医学领域权威数据库（免费）
# ============================================================================

class PubmedSearchTool(BaseTool):
    """PubMed 论文搜索工具。

    PubMed 是美国国家医学图书馆维护的生物医学文献数据库：
    - 3500万+ 生物医学文献
    - 免费，无 API Key 需要
    - 支持 E-utilities API
    - 擅长：医学、生物学、生命科学

    文档: https://www.ncbi.nlm.nih.gov/books/NBK25501/
    """

    name = "pubmed_search"
    description = (
        "从 PubMed 搜索生物医学论文。涵盖医学、生物学、生命科学等领域，"
        "包含3500万+篇文献。"
    )
    args_schema = SearchPapersInput

    PUBMED_API = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """执行 PubMed 搜索。

        Args:
            input: 搜索输入参数

        Returns:
            论文列表
        """
        logger.info(f"Searching PubMed for: {input.query}")

        try:
            # 第一步：搜索获取 PMIDs
            search_url = f"{cls.PUBMED_API}/esearch.fcgi"
            search_params = {
                "db": "pubmed",
                "term": input.query,
                "retmax": input.max_results,
                "retmode": "json",
            }

            # 添加年份过滤
            if input.year_range:
                start_year, end_year = input.year_range
                search_params["datetype"] = "pubdate"
                search_params["reldate"] = f"{start_year}:{end_year}"

            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.get(search_url, params=search_params) as response:
                    response.raise_for_status()
                    search_data = await response.json()

            pmids = search_data.get("esearchresult", {}).get("idlist", [])
            if not pmids:
                logger.info("No papers found in PubMed")
                return []

            # 第二步：使用 efetch 获取完整记录（包含摘要）
            fetch_url = f"{cls.PUBMED_API}/efetch.fcgi"
            fetch_params = {
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "xml",
            }

            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.get(fetch_url, params=fetch_params) as response:
                    response.raise_for_status()
                    xml_data = await response.text()

            # 解析 XML 获取摘要
            import xml.etree.ElementTree as ET
            abstracts = {}
            root = ET.fromstring(xml_data)

            for article in root.findall(".//PubmedArticle"):
                pmid_elem = article.find(".//PMID")
                if pmid_elem is None:
                    continue
                pmid = pmid_elem.text

                # 提取摘要
                abstract_elem = article.find(".//Abstract/AbstractText")
                abstract = ""
                if abstract_elem is not None:
                    # 处理多段落摘要
                    abstract_texts = []
                    for elem in article.findall(".//Abstract/AbstractText"):
                        text = elem.text or ""
                        label = elem.get("Label", "")
                        if label:
                            abstract_texts.append(f"{label}: {text}")
                        else:
                            abstract_texts.append(text)
                    abstract = " ".join(abstract_texts)

                abstracts[pmid] = abstract

            # 第三步：使用 esummary 获取其他元数据
            summary_url = f"{cls.PUBMED_API}/esummary.fcgi"
            summary_params = {
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "json",
            }

            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.get(summary_url, params=summary_params) as response:
                    response.raise_for_status()
                    summary_data = await response.json()

            papers = []
            for pmid in pmids:
                article = summary_data.get("result", {}).get(pmid)
                if not article:
                    continue

                # 提取作者
                authors = []
                if article.get("authors"):
                    authors = [a.get("name", "") for a in article["authors"]]

                # 提取期刊和年份
                venue = article.get("source", "")
                year = None
                if article.get("pubdate"):
                    try:
                        year = int(article["pubdate"].split()[0])
                    except (ValueError, IndexError):
                        pass

                paper = Paper(
                    id=pmid,
                    title=article.get("title", ""),
                    authors=authors,
                    abstract=abstracts.get(pmid, ""),  # 使用 efetch 获取的摘要
                    year=year,
                    venue=venue,
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                    source="pubmed",
                    metadata={"pubmed_id": pmid},
                )
                papers.append(paper)

            logger.info(f"Found {len(papers)} papers from PubMed")
            return papers

        except aiohttp.ClientError as e:
            logger.error(f"PubMed search error: {e}")
            return []


# ============================================================================
# Crossref - DOI和学术元数据（免费，带限流）
# ============================================================================

class CrossrefSearchTool(BaseTool):
    """Crossref 论文搜索工具。

    Crossref 维护全球最大的DOI注册表：
    - 1.4亿+ DOI 记录
    - 免费 API，每秒50个请求（无需注册）
    - 注册后可达每秒3000个请求
    - 擅长：DOI 解析、引文数据

    文档: https://api.crossref.org/
    """

    name = "crossref_search"
    description = (
        "从 Crossref 搜索学术论文。Crossref 维护全球最大的DOI注册表，"
        "包含1.4亿+篇论文的元数据，擅长DOI解析和引文数据。"
    )
    args_schema = SearchPapersInput

    CROSSREF_API = "https://api.crossref.org/works"

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """执行 Crossref 搜索。

        Args:
            input: 搜索输入参数

        Returns:
            论文列表
        """
        logger.info(f"Searching Crossref for: {input.query}")

        # 构建 Polymorphic 查询
        params: dict[str, Any] = {
            "query": input.query,
            "rows": input.max_results,
            "sort": "is-referenced-count",
            "order": "desc",
            "select": "id,title,abstract,author,published,container-title,DOI,link,type",
        }

        # 添加年份过滤
        if input.year_range:
            start_year, end_year = input.year_range
            params["filter"] = f"from-pub-date:{start_year},until-pub-date:{end_year}"

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.get(cls.CROSSREF_API, params=params) as response:
                    response.raise_for_status()
                    data = await response.json()

            papers = []
            for item in data.get("message", {}).get("items", []):
                # 提取作者
                authors = []
                if item.get("author"):
                    authors = [
                        f"{a.get('given', '')} {a.get('family', '')}".strip()
                        for a in item["author"]
                    ]

                # 提取期刊
                venue = None
                if item.get("container-title"):
                    venue = item["container-title"][0] if isinstance(item["container-title"], list) else item["container-title"]

                # 提取年份
                year = None
                if item.get("published") and item["published"].get("date-parts"):
                    try:
                        year = item["published"]["date-parts"][0][0]
                    except (IndexError, TypeError):
                        pass

                # 构建URL
                url = item.get("URL", "")
                if item.get("link"):
                    for link in item["link"]:
                        if link.get("URL"):
                            url = link["URL"]
                            break

                paper = Paper(
                    id=item.get("DOI", f"cr-{item.get('id', '')}"),
                    title=item.get("title", [""])[0] if item.get("title") else "",
                    authors=authors,
                    abstract=item.get("abstract", ""),
                    year=year,
                    venue=venue,
                    url=url,
                    source="crossref",
                    metadata={
                        "doi": item.get("DOI"),
                        "type": item.get("type"),
                    },
                )
                papers.append(paper)

            logger.info(f"Found {len(papers)} papers from Crossref")
            return papers

        except aiohttp.ClientError as e:
            logger.error(f"Crossref search error: {e}")
            return []


# ============================================================================
# CORE - 开放获取论文聚合器（免费）
# ============================================================================

class CoreSearchTool(BaseTool):
    """CORE 开放获取论文搜索工具。

    CORE 是全球最大的开放获取聚合器：
    - 3000万+ 开放获取论文
    - 免费 API Key 可申请
    - 无 API Key 每日200个请求
    - 擅长：查找免费全文

    文档: https://core.ac.uk/services/api
    """

    name = "core_search"
    description = (
        "从 CORE 搜索开放获取论文。CORE 是全球最大的开放获取聚合器，"
        "擅长查找可直接访问的免费全文论文。"
    )
    args_schema = SearchPapersInput

    CORE_API = "https://api.core.ac.uk/v3"

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """执行 CORE 搜索。

        Args:
            input: 搜索输入参数

        Returns:
            论文列表
        """
        logger.info(f"Searching CORE for: {input.query}")

        # CORE 需要 API Key（免费申请）
        api_key = config.api.core_api_key  # 需要在配置中添加
        if not api_key:
            logger.warning("CORE API key not configured, skipping CORE search")
            return []

        params: dict[str, Any] = {
            "q": input.query,
            "limit": min(input.max_results, 100),
        }

        # 添加年份过滤
        if input.year_range:
            start_year, end_year = input.year_range
            params["year"] = f"{start_year}-{end_year}"

        headers = {"Authorization": f"Bearer {api_key}"}

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.get(
                    f"{cls.CORE_API}/search/works",
                    params=params,
                    headers=headers,
                ) as response:
                    response.raise_for_status()
                    data = await response.json()

            papers = []
            for item in data.get("results", []):
                # 提取作者
                authors = []
                if item.get("authors"):
                    authors = [a.get("name", "") for a in item["authors"]]

                # 提取年份
                year = None
                if item.get("yearPublished"):
                    try:
                        year = int(item["yearPublished"])
                    except (ValueError, TypeError):
                        pass

                # 构建URL
                url = item.get("downloadUrl") or item.get("landingPageUrl", "")

                paper = Paper(
                    id=item.get("id", f"core-{item.get('identifiers', [''])[0] if item.get('identifiers') else ''}"),
                    title=item.get("title", ""),
                    authors=authors,
                    abstract=item.get("abstract", "") or "",
                    year=year,
                    venue=item.get("publisher", "") or item.get("journal", ""),
                    url=url,
                    source="core",
                    metadata={
                        "core_id": item.get("id"),
                        "is_oa": item.get("isOa", False),
                        "oa_type": item.get("oaType"),
                    },
                )
                papers.append(paper)

            logger.info(f"Found {len(papers)} papers from CORE")
            return papers

        except aiohttp.ClientError as e:
            logger.error(f"CORE search error: {e}")
            return []


# ============================================================================
# Unpaywall - 开放获取定位器（免费）
# ============================================================================

class UnpaywallTool(BaseTool):
    """Unpaywall 开放获取定位器。

    Unpaywall 帮助找到论文的合法免费版本：
    - 3000万+ 论文的开放获取状态
    - 完全免费，无 API Key 需要
    - 通过 DOI 查询
    - 擅长：查找付费论文的免费版本

    文档: https://unpaywall.org/data/api
    """

    name = "unpaywall"
    description = "通过 DOI 查找论文的开放获取版本。"
    args_schema = SearchPapersInput

    UNPAYWALL_API = "https://api.unpaywall.org/v2"

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """Unpaywall 主要用于补充已有论文的 OA 信息。

        此方法不直接搜索，而是返回空列表。
        实际使用时应在获取论文后调用 update_oa_links。

        Args:
            input: 搜索输入参数

        Returns:
            空列表（此工具用于补充元数据）
        """
        logger.info("Unpaywall tool called - use update_oa_links method instead")
        return []

    @classmethod
    async def update_oa_links(cls, papers: list[Paper]) -> list[Paper]:
        """为论文列表更新开放获取链接。

        Args:
            papers: 论文列表

        Returns:
            更新后的论文列表
        """
        if not papers:
            return papers

        logger.info(f"Updating OA links for {len(papers)} papers")

        # 批量查询 Unpaywall
        tasks = []
        for paper in papers:
            # 提取 DOI
            doi = None
            if "doi.org" in paper.url:
                doi = paper.url.split("doi.org/")[-1]
            elif paper.metadata.get("doi"):
                doi = paper.metadata["doi"]

            if doi:
                tasks.append(cls._fetch_oa_info(doi, paper.id))

        # 并行查询
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 更新论文
        oa_info_map = {}
        for result in results:
            if isinstance(result, dict):
                paper_id = result.get("paper_id")
                if paper_id:
                    oa_info_map[paper_id] = result

        for paper in papers:
            oa_info = oa_info_map.get(paper.id)
            if oa_info:
                paper.metadata["oa_info"] = {
                    "is_oa": oa_info.get("is_oa", False),
                    "oa_location": oa_info.get("oa_location"),
                    "oa_version": oa_info.get("version"),
                }
                # 如果找到 OA 链接且论文无 URL，则更新
                if oa_info.get("oa_url") and not paper.url:
                    paper.url = oa_info["oa_url"]

        logger.info(f"Updated OA info for {len(oa_info_map)} papers")
        return papers

    @classmethod
    async def _fetch_oa_info(cls, doi: str, paper_id: str) -> dict[str, Any]:
        """查询单个论文的 OA 信息。

        Args:
            doi: 论文 DOI
            paper_id: 论文 ID

        Returns:
            OA 信息字典
        """
        try:
            url = f"{cls.UNPAYWALL_API}/{doi}"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                async with session.get(url) as response:
                    response.raise_for_status()
                    data = await response.json()

            oa_location = data.get("best_oa_location", {})
            return {
                "paper_id": paper_id,
                "is_oa": data.get("is_oa", False),
                "oa_url": oa_location.get("url_for_html") or oa_location.get("url_for_pdf"),
                "oa_location": oa_location,
                "version": oa_location.get("version"),
            }

        except Exception as e:
            logger.debug(f"Failed to fetch OA info for {doi}: {e}")
            return {"paper_id": paper_id}


# ============================================================================
# DataCite - 学术数据索引（免费）
# ============================================================================

class DataCiteSearchTool(BaseTool):
    """DataCite 学术数据搜索工具。

    DataCite 提供学术研究数据的 DOI 和元数据：
    - 2000万+ 数据集 DOI
    - 免费 API，无限制
    - 擅长：研究数据、数据集、软件

    文档: https://api.datacite.org/
    """

    name = "datacite_search"
    description = (
        "从 DataCite 搜索学术研究数据。涵盖数据集、软件、"
        "研究论文的元数据，擅长查找研究数据。"
    )
    args_schema = SearchPapersInput

    DATACITE_API = "https://api.datacite.org/dois"

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: SearchPapersInput) -> list[Paper]:
        """执行 DataCite 搜索。

        Args:
            input: 搜索输入参数

        Returns:
            论文列表
        """
        logger.info(f"Searching DataCite for: {input.query}")

        params: dict[str, Any] = {
            "query": input.query,
            "page[size]": input.max_results,
            "sort": "citation-count",
            "affiliation": "true",
        }

        # 添加年份过滤
        if input.year_range:
            start_year, end_year = input.year_range
            params["filter"] = f"publicationYear:{start_year},{end_year}"

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.get(cls.DATACITE_API, params=params) as response:
                    response.raise_for_status()
                    data = await response.json()

            papers = []
            for item in data.get("data", []):
                attrs = item.get("attributes", {})

                # 提取作者
                authors = []
                if attrs.get("creators"):
                    authors = [
                        c.get("name", "")
                        for c in attrs["creators"]
                    ]

                # 提取年份
                year = None
                if attrs.get("publicationYear"):
                    try:
                        year = int(attrs["publicationYear"])
                    except (ValueError, TypeError):
                        pass

                # 构建URL
                url = attrs.get("url", "")

                paper = Paper(
                    id=item.get("id", f"dc-{attrs.get('doi', '')}"),
                    title=attrs.get("title", ""),
                    authors=authors,
                    abstract=attrs.get("description", "") or attrs.get("descriptionText", ""),
                    year=year,
                    venue=attrs.get("publisher", ""),
                    url=url,
                    source="datacite",
                    metadata={
                        "doi": attrs.get("doi"),
                        "resource_type": attrs.get("types", {}).get("resourceType"),
                        "schema_version": attrs.get("schemaVersion"),
                    },
                )
                papers.append(paper)

            logger.info(f"Found {len(papers)} papers from DataCite")
            return papers

        except aiohttp.ClientError as e:
            logger.error(f"DataCite search error: {e}")
            return []


# ============================================================================
# 通用搜索工具函数
# ============================================================================

def get_free_source_tools() -> list[type[BaseTool]]:
    """获取所有免费数据源搜索工具。

    Returns:
        免费数据源工具类列表
    """
    return [
        OpenAlexSearchTool,
        PubmedSearchTool,
        CrossrefSearchTool,
        CoreSearchTool,
        DataCiteSearchTool,
        UnpaywallTool,
        ParallelSearchCoordinator,
    ]


async def search_all_free_sources(
    query: str,
    max_results: int = 10,
    year_range: tuple[int, int] | None = None,
    sources: list[str] | None = None,
) -> list[Paper]:
    """并行搜索所有免费数据源。

    Args:
        query: 搜索查询
        max_results: 每个数据源最大结果数
        year_range: 年份范围
        sources: 指定数据源，None 表示全部

    Returns:
        去重后的论文列表
    """
    from tools.search import CombinedSearchTool

    # 可用工具
    all_tools = {
        "openalex": OpenAlexSearchTool,
        "pubmed": PubmedSearchTool,
        "crossref": CrossrefSearchTool,
        "core": CoreSearchTool,
        "datacite": DataCiteSearchTool,
    }

    # 筛选工具
    tools_to_use = [all_tools[s] for s in (sources or all_tools.keys()) if s in all_tools]

    if not tools_to_use:
        logger.warning("No valid sources specified")
        return []

    logger.info(f"Searching {len(tools_to_use)} free sources: {[t.name for t in tools_to_use]}")

    # 构建输入
    search_input = SearchPapersInput(
        query=query,
        max_results=max_results,
        year_range=year_range,
    )

    # 并行搜索
    tasks = [tool().run(search_input) for tool in tools_to_use]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # 收集结果
    all_papers = []
    for i, result in enumerate(results):
        if isinstance(result, list):
            all_papers.extend(result)
        elif isinstance(result, Exception):
            logger.warning(f"Error in {tools_to_use[i].name}: {result}")

    # 去重
    unique_papers = CombinedSearchTool._deduplicate_papers(all_papers)

    # 排序
    unique_papers.sort(key=lambda p: p.citation_count or 0, reverse=True)

    logger.info(f"All free sources search found {len(unique_papers)} unique papers")
    return unique_papers
