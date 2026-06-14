"""论文总结工具。"""

from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from models.schemas import Paper, PaperSummary
from tools.base import BaseTool, BaseToolInput
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class SummarizePaperInput(BaseToolInput):
    """总结论文工具输入。"""

    paper_id: str = Field(description="论文 ID")
    title: str = Field(description="论文标题")
    abstract: str = Field(description="论文摘要")
    authors: list[str] = Field(default_factory=list, description="作者列表")
    focus: str | None = Field(default=None, description="关注的方面")


class SummarizePaperTool(BaseTool):
    """论文总结工具 - 使用 LLM 生成总结。"""

    name = "summarize_paper"
    description = "使用 LLM 对论文进行总结，提取关键贡献、方法、结果和局限性。"
    args_schema = SummarizePaperInput

    @classmethod
    def _get_llm(cls):
        """获取 LLM 实例。"""
        if config.llm.provider == "anthropic":
            # ChatAnthropic 不支持 base_url 参数
            return ChatAnthropic(
                model=config.llm.model,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                api_key=config.llm.get_api_key(),
            )
        elif config.llm.provider == "deepseek":
            return ChatOpenAI(
                model=config.llm.model,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                api_key=config.llm.get_api_key(),
                base_url=config.llm.base_url or "https://api.deepseek.com",
            )
        else:
            return ChatOpenAI(
                model=config.llm.model,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                api_key=config.llm.get_api_key(),
            )

    @classmethod
    async def run(cls, input: SummarizePaperInput) -> PaperSummary:
        """执行论文总结。

        Args:
            input: 输入参数

        Returns:
            论文总结
        """
        logger.info(f"Summarizing paper: {input.title}")

        llm = cls._get_llm()

        # 构建提示词
        focus_instruction = f"\n\n特别关注以下方面: {input.focus}" if input.focus else ""

        system_prompt = """你是一个专业的学术论文总结专家。你的任务是分析论文并提供高质量的总结。

请按以下结构输出你的总结:

## 总体总结
用2-3句话概括论文的核心内容和贡献。

## 主要贡献
列出3-5个要点，描述论文的主要贡献。

## 方法概述
简述论文采用的方法或技术路线。

## 主要结果
总结论文的关键实验结果或发现。

## 局限性
指出论文的局限性或待改进之处。

## 优势亮点
列出论文的创新点或值得学习的方面。

请使用清晰的学术语言，确保总结准确且全面。"""

        human_prompt = f"""请总结以下论文:

**标题**: {input.title}
**作者**: {', '.join(input.authors) if input.authors else '未知'}
**摘要**: {input.abstract}
{focus_instruction}

请按照指定格式提供总结。"""

        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_prompt),
        ]

        try:
            response = await llm.ainvoke(messages)
            summary_text = response.content

            # 解析响应
            return cls._parse_summary(input.paper_id, summary_text)

        except Exception as e:
            logger.error(f"Error summarizing paper {input.paper_id}: {e}", exc_info=True)
            # 返回基础总结 - 使用与 read_node 一致的格式
            summary_text = f"**标题**: {input.title}\n\n**摘要**: {input.abstract or '暂无摘要'}"
            return PaperSummary(
                paper_id=input.paper_id,
                summary=summary_text,
                key_contributions=[],
                methodology="",
                results="",
                limitations=[],
                strengths=[],
            )

    @classmethod
    def _parse_summary(cls, paper_id: str, text: str) -> PaperSummary:
        """解析 LLM 返回的总结文本。

        Args:
            paper_id: 论文 ID
            text: 总结文本

        Returns:
            结构化总结对象
        """
        sections: dict[str, list[str]] = {
            "总体总结": [],
            "主要贡献": [],
            "方法概述": [],
            "主要结果": [],
            "局限性": [],
            "优势亮点": [],
        }

        current_section = "总体总结"
        current_content: list[str] = []

        lines = text.split("\n")
        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 检测标题
            if line.startswith("##") or line.startswith("**"):
                # 保存当前章节
                if current_content:
                    sections[current_section] = current_content

                # 开始新章节
                header = line.lstrip("#").lstrip("*").strip()
                if header in sections:
                    current_section = header
                else:
                    current_section = "总体总结"
                current_content = []
            else:
                # 处理列表项
                if line.startswith(("-", "*", "•")):
                    current_content.append(line.lstrip("-*•").strip())
                else:
                    if current_content:
                        current_content[-1] += " " + line
                    else:
                        current_content.append(line)

        # 保存最后章节
        if current_content:
            sections[current_section] = current_content

        # 构建 PaperSummary
        summary_text = " ".join(sections.get("总体总结", []))
        key_contributions = sections.get("主要贡献", [])
        methodology = " ".join(sections.get("方法概述", []))
        results = " ".join(sections.get("主要结果", []))
        limitations = sections.get("局限性", [])
        strengths = sections.get("优势亮点", [])

        return PaperSummary(
            paper_id=paper_id,
            summary=summary_text or text[:500],
            key_contributions=key_contributions,
            methodology=methodology,
            results=results,
            limitations=limitations,
            strengths=strengths,
        )


class BatchSummarizeInput(BaseToolInput):
    """批量总结工具输入。"""

    papers: list[tuple[str, str, str, list[str]]] = Field(
        description="论文列表，每个元素为 (paper_id, title, abstract, authors)"
    )


class BatchSummarizeTool(BaseTool):
    """批量总结论文工具。"""

    name = "batch_summarize_papers"
    description = "批量总结多篇论文。"
    args_schema = BatchSummarizeInput

    @classmethod
    async def run(cls, input: BatchSummarizeInput) -> list[PaperSummary]:
        """批量执行论文总结。

        Args:
            input: 输入参数

        Returns:
            论文总结列表
        """
        logger.info(f"Batch summarizing {len(input.papers)} papers")

        summaries = []
        for paper_id, title, abstract, authors in input.papers:
            try:
                summary = await SummarizePaperTool.run(
                    SummarizePaperInput(
                        paper_id=paper_id,
                        title=title,
                        abstract=abstract,
                        authors=authors,
                    )
                )
                summaries.append(summary)
            except Exception as e:
                logger.error(f"Error summarizing paper {paper_id}: {e}")

        return summaries


def get_summarization_tools() -> list[type[BaseTool]]:
    """获取所有总结工具。

    Returns:
        总结工具类列表
    """
    return [
        SummarizePaperTool,
        BatchSummarizeTool,
    ]
