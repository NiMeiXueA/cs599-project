"""PDF 解析工具。"""

import re
from typing import Optional

from pydantic import BaseModel, Field

from tools.base import BaseTool, BaseToolInput
from utils.logger import get_logger

logger = get_logger(__name__)


class ParsePDFInput(BaseToolInput):
    """解析 PDF 工具输入。"""

    pdf_path: str = Field(description="PDF 文件路径")
    extract_sections: bool = Field(default=True, description="是否提取章节结构")
    max_pages: int = Field(default=50, description="最大解析页数")


class PDFParseResult(BaseModel):
    """PDF 解析结果。"""

    full_text: str = Field(description="完整文本")
    sections: dict[str, str] = Field(default_factory=dict, description="章节内容")
    page_count: int = Field(description="总页数")
    word_count: int = Field(description="字数")
    has_references: bool = Field(default=False, description="是否包含参考文献")


class ParsePDFTool(BaseTool):
    """解析 PDF 文件工具。

    使用 PyMuPDF (fitz) 进行 PDF 解析，支持提取全文和章节结构。
    """

    name = "parse_pdf"
    description = "解析 PDF 文件，提取全文内容和章节结构"
    args_schema = ParsePDFInput

    @classmethod
    async def run(cls, input: ParsePDFInput) -> PDFParseResult:
        """解析 PDF 文件。

        Args:
            input: 输入参数

        Returns:
            PDF 解析结果
        """
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError(
                "PyMuPDF is required for PDF parsing. "
                "Install it with: pip install PyMuPDF"
            )

        logger.info(f"Parsing PDF: {input.pdf_path}")

        doc = fitz.open(input.pdf_path)
        page_count = doc.page_count

        # 限制解析页数
        max_pages = min(input.max_pages, page_count)

        full_text = ""
        sections = {}

        current_section = "Introduction"
        section_content = []

        # 常见章节标题模式
        section_patterns = [
            r"^(Abstract|Introduction|Related Work|Background|Method|Methodology|"
            r"Experiments|Results|Discussion|Conclusion|Conclusions|References|"
            r"Acknowledgments|Future Work)$",
            r"^\d+\.\s+(.+)$",  # 1. Title
            r"^[A-Z][A-Za-z\s]+$",  # ALL CAPS TITLE
        ]

        for page_num in range(max_pages):
            page = doc[page_num]
            text = page.get_text("text", flags=fitz.TEXTFLAGS_TEXT)

            # 清理文本
            text = cls._clean_text(text)
            if not text:
                continue

            # 检测章节标题
            lines = text.split("\n")
            for i, line in enumerate(lines):
                stripped = line.strip()
                if not stripped:
                    continue

                # 检查是否是章节标题
                is_section = False
                section_title = None

                for pattern in section_patterns:
                    if re.match(pattern, stripped, re.IGNORECASE):
                        section_title = stripped
                        is_section = True
                        break

                if is_section and section_title:
                    # 保存上一节内容
                    if section_content:
                        sections[current_section] = "\n".join(section_content).strip()
                        section_content = []

                    current_section = section_title
                elif len(stripped) > 20:  # 只保留较长的内容行
                    section_content.append(stripped)

            full_text += text + "\n"

        # 保存最后一节
        if section_content:
            sections[current_section] = "\n".join(section_content).strip()

        doc.close()

        # 检测是否包含参考文献
        has_references = any(
            "References" in s or "Bibliography" in s
            for s in sections.keys()
        )

        word_count = len(full_text.split())

        logger.info(
            f"Parsed {page_count} pages, {word_count} words, "
            f"{len(sections)} sections found"
        )

        return PDFParseResult(
            full_text=full_text.strip(),
            sections=sections,
            page_count=page_count,
            word_count=word_count,
            has_references=has_references,
        )

    @classmethod
    def _clean_text(cls, text: str) -> str:
        """清理文本。

        Args:
            text: 原始文本

        Returns:
            清理后的文本
        """
        # 移除多余空行
        text = re.sub(r"\n{3,}", "\n\n", text)
        # 移除页码等干扰信息
        text = re.sub(r"\n\s*\d+\s*\n", "\n", text)
        return text.strip()


class ExtractSectionsInput(BaseToolInput):
    """提取章节工具输入。"""

    full_text: str = Field(description="论文全文")
    section_names: list[str] = Field(
        default=["Abstract", "Introduction", "Method", "Results", "Conclusion"],
        description="要提取的章节名称"
    )


class ExtractSectionsTool(BaseTool):
    """从全文中提取特定章节工具。"""

    name = "extract_sections"
    description = "从论文全文中提取特定章节内容"
    args_schema = ExtractSectionsInput

    @classmethod
    async def run(cls, input: ExtractSectionsInput) -> dict[str, str]:
        """提取章节内容。

        Args:
            input: 输入参数

        Returns:
            章节名称到内容的映射
        """
        sections = {}
        current_section = None
        current_content = []

        lines = input.full_text.split("\n")

        for line in lines:
            stripped = line.strip()

            # 检查是否是章节标题
            if any(
                section.lower() in stripped.lower()
                for section in input.section_names
            ):
                # 保存上一节
                if current_section and current_content:
                    sections[current_section] = "\n".join(current_content).strip()
                    current_content = []

                current_section = stripped
            elif stripped:
                current_content.append(stripped)

        # 保存最后一节
        if current_section and current_content:
            sections[current_section] = "\n".join(current_content).strip()

        logger.info(f"Extracted {len(sections)} sections")
        return sections


def get_pdf_parse_tools() -> list[type[BaseTool]]:
    """获取所有 PDF 解析工具。

    Returns:
        解析工具类列表
    """
    return [
        ParsePDFTool,
        ExtractSectionsTool,
    ]
