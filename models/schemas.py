"""数据模型定义。"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class Paper(BaseModel):
    """论文模型。"""

    id: str = Field(description="论文唯一标识")
    title: str = Field(description="论文标题")
    authors: list[str] = Field(default_factory=list, description="作者列表")
    abstract: str = Field(default="", description="论文摘要")
    year: Optional[int] = Field(default=None, description="发表年份")
    venue: Optional[str] = Field(default=None, description="发表场所")
    url: str = Field(description="论文链接")
    citation_count: Optional[int] = Field(default=None, description="引用次数")
    influential_citation_count: Optional[int] = Field(
        default=None, description="重要引用次数（排除自引用等）"
    )
    citation_sources: dict[str, Any] = Field(
        default_factory=dict, description="各数据源引用数据"
    )
    citation_trend: dict[str, int] = Field(
        default_factory=dict, description="近年引用趋势 {年份: 次数}"
    )
    source: str = Field(default="unknown", description="数据来源 (arxiv/semantic_scholar)")
    published_date: Optional[datetime] = Field(default=None, description="发表日期")
    keywords: list[str] = Field(default_factory=list, description="关键词")
    embeddings: Optional[list[float]] = Field(default=None, description="向量嵌入")
    metadata: dict[str, Any] = Field(default_factory=dict, description="额外元数据")
    # PDF 全文相关字段
    full_text: str = Field(default="", description="论文全文内容")
    pdf_path: Optional[str] = Field(default=None, description="PDF 本地路径")
    has_full_text: bool = Field(default=False, description="是否已获取全文")
    # 期刊评级相关字段
    journal_rating: Optional[str] = Field(default=None, description="中科院分区 (Q1/Q2/Q3/Q4)")
    journal_category: Optional[str] = Field(default=None, description="学科大类")
    journal_subcategories: list[str] = Field(
        default_factory=list, description="学科小类列表"
    )
    journal_rating_version: Optional[str] = Field(
        default=None, description="分区版本 (basic/upgraded)"
    )
    journal_is_top: Optional[bool] = Field(
        default=None, description="是否为顶尖期刊"
    )

    @property
    def display_name(self) -> str:
        """获取显示名称。"""
        authors_str = ", ".join(self.authors[:3]) + (" et al." if len(self.authors) > 3 else "")
        return f"{self.title} ({self.year or 'n.d.'}) - {authors_str}"


class PaperSummary(BaseModel):
    """论文总结模型。"""

    paper_id: str = Field(description="关联的论文ID")
    summary: str = Field(description="论文总结")
    key_contributions: list[str] = Field(default_factory=list, description="主要贡献")
    methodology: str = Field(default="", description="方法概述")
    results: str = Field(default="", description="主要结果")
    limitations: list[str] = Field(default_factory=list, description="局限性")
    strengths: list[str] = Field(default_factory=list, description="优势点")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")


class PaperComparison(BaseModel):
    """论文对比模型。"""

    paper_ids: list[str] = Field(description="参与对比的论文ID列表")
    comparison_summary: str = Field(description="对比总结")
    similarities: list[str] = Field(default_factory=list, description="相似点")
    differences: list[str] = Field(default_factory=list, description="差异点")
    ranking: list[tuple[str, str]] = Field(
        default_factory=list, description="排名列表 [(paper_id, reason), ...]"
    )
    recommendations: list[str] = Field(default_factory=list, description="推荐意见")
    citation_analysis: str = Field(default="", description="引用分析")
    journal_rating_comparison: str = Field(default="", description="期刊评级对比")


class ResearchPlan(BaseModel):
    """研究计划模型。"""

    query: str = Field(description="研究查询")
    subtopics: list[str] = Field(default_factory=list, description="子主题列表")
    search_queries: list[str] = Field(default_factory=list, description="搜索查询列表")
    target_paper_count: int = Field(default=15, description="目标论文数量")
    aspects_to_cover: list[str] = Field(default_factory=list, description="需要覆盖的方面")
    estimated_steps: int = Field(default=5, description="预估步骤数")


class ReflectionResult(BaseModel):
    """反思结果模型。"""

    sufficient: bool = Field(description="当前信息是否充足")
    reasoning: str = Field(description="判断原因")
    missing_aspects: list[str] = Field(default_factory=list, description="缺失的方面")
    suggested_actions: list[str] = Field(default_factory=list, description="建议行动")
    next_query: Optional[str] = Field(default=None, description="下一个搜索查询")
    confidence: float = Field(default=0.5, description="判断置信度")


class ResearchReport(BaseModel):
    """研究报告模型。"""

    query: str = Field(description="研究查询")
    introduction: str = Field(description="引言")
    methodology_summary: str = Field(description="方法概述")
    key_findings: list[str] = Field(default_factory=list, description="主要发现")
    paper_summaries: list[PaperSummary] = Field(default_factory=list, description="论文总结")
    comparisons: list[PaperComparison] = Field(default_factory=list, description="对比结果")
    conclusions: str = Field(description="结论")
    references: list[Paper] = Field(default_factory=list, description="参考文献")
    future_work: list[str] = Field(default_factory=list, description="未来工作建议")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")

    def to_markdown(self) -> str:
        """转换为 Markdown 格式。"""
        lines = [
            f"# 研究报告: {self.query}\n",
            f"**生成时间**: {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n",
            "---\n",
            "## 引言\n",
            self.introduction,
            "\n---\n",
            "## 方法概述\n",
            self.methodology_summary,
            "\n---\n",
            "## 主要发现\n",
        ]

        for i, finding in enumerate(self.key_findings, 1):
            lines.append(f"{i}. {finding}")

        lines.extend([
            "\n---\n",
            "## 论文总结\n",
        ])

        for summary in self.paper_summaries:
            paper = next((p for p in self.references if p.id == summary.paper_id), None)
            if paper:
                lines.append(f"### {paper.title}")
                lines.append(f"*{paper.display_name}*\n")
            lines.append(f"**总结**: {summary.summary}\n")
            if summary.key_contributions:
                lines.append("**主要贡献**:")
                for contribution in summary.key_contributions:
                    lines.append(f"  - {contribution}")
            if summary.methodology:
                lines.append(f"\n**方法**: {summary.methodology}")
            if summary.results:
                lines.append(f"\n**结果**: {summary.results}")
            if summary.limitations:
                lines.append("**局限性**:")
                for limitation in summary.limitations:
                    lines.append(f"  - {limitation}")
            lines.append("")

        if self.comparisons:
            lines.extend([
                "\n---\n",
                "## 对比分析\n",
            ])
            for comparison in self.comparisons:
                lines.append(f"### 对比 {len(comparison.paper_ids)} 篇论文")
                lines.append(comparison.comparison_summary)
                if comparison.similarities:
                    lines.append("\n**相似点**:")
                    for sim in comparison.similarities:
                        lines.append(f"  - {sim}")
                if comparison.differences:
                    lines.append("\n**差异点**:")
                    for diff in comparison.differences:
                        lines.append(f"  - {diff}")
                lines.append("")

        lines.extend([
            "---\n",
            "## 结论\n",
            self.conclusions,
        ])

        if self.future_work:
            lines.extend([
                "\n### 未来研究方向\n",
            ])
            for work in self.future_work:
                lines.append(f"- {work}")

        lines.extend([
            "\n---\n",
            "## 参考文献\n",
        ])
        for i, paper in enumerate(self.references, 1):
            lines.append(f"{i}. {paper.display_name}. [{paper.url}]({paper.url})")

        return "\n".join(lines)
