"""PDF 下载工具。"""

import asyncio
from pathlib import Path
from typing import Optional

import aiofiles
import aiohttp
from pydantic import BaseModel, Field
from tenacity import retry, stop_after_attempt, wait_exponential

from tools.base import BaseTool, BaseToolInput
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class DownloadArxivPDFInput(BaseToolInput):
    """下载 Arxiv PDF 工具输入。"""

    arxiv_id: str = Field(description="Arxiv 论文 ID (如: 2301.07041)")
    save_dir: str = Field(default="./data/pdfs", description="PDF 保存目录")


class DownloadArxivPDFTool(BaseTool):
    """下载 Arxiv 论文 PDF 工具。"""

    name = "download_arxiv_pdf"
    description = "从 Arxiv 下载论文 PDF 文件"
    args_schema = DownloadArxivPDFInput

    @classmethod
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def run(cls, input: DownloadArxivPDFInput) -> dict[str, Optional[str]]:
        """下载 Arxiv PDF。

        Args:
            input: 输入参数

        Returns:
            包含 pdf_path 和 error 的字典
        """
        # 确保保存目录存在
        save_path = Path(input.save_dir)
        save_path.mkdir(parents=True, exist_ok=True)

        # 构建下载 URL
        arxiv_id = input.arxiv_id.replace("arxiv:", "").strip()
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

        # 本地文件路径
        filename = f"{arxiv_id.replace('/', '_')}.pdf"
        local_path = save_path / filename

        # 检查是否已存在
        if local_path.exists():
            logger.info(f"PDF already exists: {local_path}")
            return {"pdf_path": str(local_path), "error": None}

        logger.info(f"Downloading PDF from: {pdf_url}")

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=300)) as session:
                async with session.get(pdf_url) as response:
                    if response.status != 200:
                        error_msg = f"HTTP {response.status}: Failed to download PDF"
                        logger.error(error_msg)
                        return {"pdf_path": None, "error": error_msg}

                    # 下载文件
                    async with aiofiles.open(local_path, "wb") as f:
                        async for chunk in response.content.iter_chunked(8192):
                            await f.write(chunk)

            file_size = local_path.stat().st_size / 1024  # KB
            logger.info(f"PDF downloaded successfully: {local_path} ({file_size:.1f} KB)")

            return {"pdf_path": str(local_path), "error": None}

        except asyncio.TimeoutError:
            error_msg = "Download timeout after 300 seconds"
            logger.error(error_msg)
            return {"pdf_path": None, "error": error_msg}
        except Exception as e:
            error_msg = f"Download failed: {e}"
            logger.error(error_msg)
            return {"pdf_path": None, "error": error_msg}

    @classmethod
    async def get_arxiv_pdf_url(cls, arxiv_id: str) -> str:
        """获取 Arxiv PDF 的 URL。

        Args:
            arxiv_id: Arxiv 论文 ID

        Returns:
            PDF URL
        """
        arxiv_id = arxiv_id.replace("arxiv:", "").strip()
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf"


class BatchDownloadPDFsInput(BaseToolInput):
    """批量下载 PDF 工具输入。"""

    arxiv_ids: list[str] = Field(description="Arxiv 论文 ID 列表")
    save_dir: str = Field(default="./data/pdfs", description="PDF 保存目录")


class BatchDownloadPDFsTool(BaseTool):
    """批量下载 Arxiv PDF 工具。"""

    name = "batch_download_arxiv_pdfs"
    description = "批量从 Arxiv 下载多篇论文的 PDF 文件"
    args_schema = BatchDownloadPDFsInput

    @classmethod
    async def run(cls, input: BatchDownloadPDFsInput) -> list[dict[str, Optional[str]]]:
        """批量下载 Arxiv PDF。

        Args:
            input: 输入参数

        Returns:
            下载结果列表
        """
        logger.info(f"Batch downloading {len(input.arxiv_ids)} PDFs")

        tasks = [
            DownloadArxivPDFTool.run(
                DownloadArxivPDFInput(arxiv_id=arxiv_id, save_dir=input.save_dir)
            )
            for arxiv_id in input.arxiv_ids
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 统计成功/失败
        success_count = sum(1 for r in results if isinstance(r, dict) and r.get("pdf_path"))
        logger.info(f"Downloaded {success_count}/{len(input.arxiv_ids)} PDFs successfully")

        return [r if isinstance(r, dict) else {"pdf_path": None, "error": str(r)} for r in results]


def get_pdf_download_tools() -> list[type[BaseTool]]:
    """获取所有 PDF 下载工具。

    Returns:
        下载工具类列表
    """
    return [
        DownloadArxivPDFTool,
        BatchDownloadPDFsTool,
    ]
