"""论文对比工具。"""

from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from models.schemas import Paper, PaperComparison
from tools.base import BaseTool, BaseToolInput
from tools.summarization import SummarizePaperInput, SummarizePaperTool
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class ComparePapersInput(BaseToolInput):
    """论文对比工具输入。"""

    paper_ids: list[str] = Field(description="要对比的论文 ID 列表")
    papers: list[tuple[str, str, str, list[str]]] = Field(
        description="论文详情列表，每个元素为 (paper_id, title, abstract, authors)"
    )
    summaries: dict[str, str] = Field(
        default_factory=dict, description="论文 ID 到总结的映射"
    )
    comparison_aspect: str | None = Field(
        default=None, description="特定的对比方面，如方法、结果等"
    )
    include_citation_analysis: bool = Field(
        default=True, description="是否包含引用分析"
    )
    include_journal_rating: bool = Field(
        default=True, description="是否包含期刊评级对比"
    )


class ComparePapersTool(BaseTool):
    """论文对比工具 - 使用 LLM 对比多篇论文。"""

    name = "compare_papers"
    description = "对比多篇论文的方法、结果和贡献。"
    args_schema = ComparePapersInput

    @classmethod
    def _get_llm(cls):
        """获取 LLM 实例。"""
        if config.llm.provider == "anthropic":
            return ChatAnthropic(
                model=config.llm.model,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                api_key=config.llm.get_api_key(),
            )
        else:
            return ChatOpenAI(
                model=config.llm.model,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                api_key=config.llm.get_api_key(),
                base_url=config.llm.base_url,
            )

    @classmethod
    async def run(cls, input: ComparePapersInput) -> PaperComparison:
        """执行论文对比。

        Args:
            input: 输入参数

        Returns:
            论文对比结果
        """
        if len(input.paper_ids) < 2:
            raise ValueError("至少需要2篇论文才能进行对比")

        logger.info(f"Comparing {len(input.paper_ids)} papers")

        # 如果没有提供总结先生成总结
        if not input.summaries:
            logger.info("No summaries provided, generating...")
            for paper_id, title, abstract, authors in input.papers:
                if paper_id not in input.summaries:
                    summary = await SummarizePaperTool.run(
                        SummarizePaperInput(
                            paper_id=paper_id,
                            title=title,
                            abstract=abstract,
                            authors=authors,
                        )
                    )
                    input.summaries[paper_id] = summary.summary

        llm = cls._get_llm()

        # 构建对比提示词
        aspect_instruction = f"\n\n特别关注以下方面: {input.comparison_aspect}" if input.comparison_aspect else ""

        system_prompt = """你是一个专业的学术论文分析专家。你的任务是对比分析多篇学术论文。

请按以下结构输出你的分析:

## 对比总结
用2-3句话概括这些论文的总体异同。

## 相似点
列出这些论文在方法、目标、结论等方面的相似之处。

## 差异点
详细说明这些论文在方法、结果、应用场景等方面的差异。

## 排名推荐
根据论文的贡献、方法创新性、结果可信度等方面进行排名，并说明理由。

请使用清晰的学术语言，确保对比分析客观且全面。"""

        # 构建论文描述
        paper_descriptions = []
        for paper_id, title, abstract, authors in input.papers:
            summary = input.summaries.get(paper_id, abstract)
            paper_descriptions.append(f"""
**论文 {paper_id}**
- 标题: {title}
- 作者: {', '.join(authors) if authors else '未知'}
- 总结: {summary}
""")

        human_prompt = f"""请对比以下 {len(input.papers)} 篇论文:{aspect_instruction}

{chr(10).join(paper_descriptions)}

请按照指定格式提供对比分析。"""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_prompt),
        ]

        try:
            response = await llm.ainvoke(messages)
            comparison_text = response.content

            return cls._parse_comparison(input, comparison_text)

        except Exception as e:
            logger.error(f"Error comparing papers: {e}")
            return PaperComparison(
                paper_ids=input.paper_ids,
                comparison_summary=f"对比 {len(input.paper_ids)} 篇论文时发生错误",
                similarities=[],
                differences=[],
                ranking=[],
                recommendations=[],
                citation_analysis="",
                journal_rating_comparison="",
            )

    @classmethod
    def _parse_comparison(cls, input: ComparePapersInput, comparison_text: str = "") -> PaperComparison:
        """解析 LLM 返回的对比文本并添加引用和评级对比。

        Args:
            input: 对比输入参数
            comparison_text: 已获取的 LLM 对比文本（可选）

        Returns:
            结构化对比对象
        """
        # 如果没有提供对比文本，则调用 LLM 生成
        if not comparison_text and (input.summaries or input.papers):
            llm = cls._get_llm()
            aspect_instruction = (
                f"\n\n特别关注以下方面: {input.comparison_aspect}"
                if input.comparison_aspect
                else ""
            )

            system_prompt = """你是一个专业的学术论文分析专家。你的任务是对比分析多篇学术论文。

请按以下结构输出你的分析:

## 对比总结
用2-3句话概括这些论文的总体异同。

## 相似点
列出这些论文在方法、目标、结论等方面的相似之处。

## 差异点
详细说明这些论文在方法、结果、应用场景等方面的差异。

## 排名推荐
根据论文的贡献、方法创新性、结果可信度等方面进行排名，并说明理由。

请使用清晰的学术语言，确保对比分析客观且全面。"""

            paper_descriptions = []
            for paper_id, title, abstract, authors in input.papers:
                summary = input.summaries.get(paper_id, abstract or "")
                paper_descriptions.append(
                    f"""
**论文 {paper_id}**
- 标题: {title}
- 作者: {', '.join(authors) if authors else '未知'}
- 总结: {summary}
"""
                )

            human_prompt = f"""请对比以下 {len(input.papers)} 篇论文:{aspect_instruction}

{chr(10).join(paper_descriptions)}

请按照指定格式提供对比分析。"""

            from langchain_core.messages import HumanMessage, SystemMessage

            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_prompt),
            ]

            try:
                response = llm.invoke(messages)
                comparison_text = response.content
            except Exception as e:
                logger.warning(f"LLM comparison failed: {e}")
                comparison_text = ""

        # 解析对比文本
        sections: dict[str, list[str]] = {
            "对比总结": [],
            "相似点": [],
            "差异点": [],
            "排名推荐": [],
        }

        current_section = "对比总结"
        current_content: list[str] = []

        lines = comparison_text.split("\n")
        for line in lines:
            line = line.strip()
            if not line:
                continue

            if line.startswith("##") or line.startswith("**"):
                if current_content:
                    sections[current_section] = current_content

                header = line.lstrip("#").lstrip("*").strip()
                if header in sections:
                    current_section = header
                else:
                    current_section = "对比总结"
                current_content = []
            else:
                if line.startswith(("-", "*", "•")):
                    current_content.append(line.lstrip("-*•").strip())
                else:
                    if current_content:
                        current_content[-1] += " " + line
                    else:
                        current_content.append(line)

        if current_content:
            sections[current_section] = current_content

        comparison_summary = " ".join(sections.get("对比总结", []))
        similarities = sections.get("相似点", [])
        differences = sections.get("差异点", [])

        # 解析排名
        ranking = []
        for line in sections.get("排名推荐", []):
            # 尝试匹配 "1. paper_id: reason" 格式
            parts = line.split(":", 1)
            if len(parts) == 2:
                paper_id = parts[0].strip().split()[0]
                reason = parts[1].strip()
                if paper_id in input.paper_ids:
                    ranking.append((paper_id, reason))

        # 生成引用分析
        citation_analysis = ""
        if input.include_citation_analysis:
            citation_analysis = cls._format_citation_comparison(input.papers)

        # 生成期刊评级对比
        journal_rating_comparison = ""
        if input.include_journal_rating:
            journal_rating_comparison = cls._format_rating_comparison(input.papers)

        return PaperComparison(
            paper_ids=input.paper_ids,
            comparison_summary=comparison_summary or comparison_text[:500],
            similarities=similarities,
            differences=differences,
            ranking=ranking,
            recommendations=similarities + differences,
            citation_analysis=citation_analysis,
            journal_rating_comparison=journal_rating_comparison,
        )

    @classmethod
    def _format_citation_comparison(cls, papers: list[tuple[str, str, str, list[str]]]) -> str:
        """格式化引用对比。

        Args:
            papers: 论文详情列表

        Returns:
            引用对比文本
        """
        lines = ["## 引用分析\n"]

        for paper_id, title, abstract, authors in papers:
            # 从全局状态或缓存获取引用信息
            # 这里简化处理，实际实现可能需要传入更多参数
            lines.append(f"- **{title[:60]}...**")
            lines.append(f"  - 论文ID: {paper_id}")

        return "\n".join(lines)

    @classmethod
    def _format_rating_comparison(cls, papers: list[tuple[str, str, str, list[str]]]) -> str:
        """格式化期刊评级对比。

        Args:
            papers: 论文详情列表

        Returns:
            期刊评级对比文本
        """
        lines = ["## 期刊评级对比\n"]

        for paper_id, title, abstract, authors in papers:
            lines.append(f"- **{title[:60]}...**")
            lines.append(f"  - 论文ID: {paper_id}")

        return "\n".join(lines)


def get_comparison_tools() -> list[type[BaseTool]]:
    """获取所有对比工具。

    Returns:
        对比工具类列表
    """
    return [
        ComparePapersTool,
    ]
