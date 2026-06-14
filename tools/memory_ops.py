"""记忆操作工具。"""

from typing import Any

from sentence_transformers import SentenceTransformer
from pydantic import BaseModel, Field

from tools.base import BaseTool, BaseToolInput
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)

# 全局嵌入模型
_embedding_model: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    """获取嵌入模型单例。"""
    global _embedding_model
    if _embedding_model is None:
        logger.info(f"Loading embedding model: {config.embedding.model}...")
        _embedding_model = SentenceTransformer(
            config.embedding.model,
            cache_folder=config.embedding.cache_folder,
        )
    return _embedding_model


class SaveMemoryInput(BaseToolInput):
    """保存记忆工具输入。"""

    paper_id: str = Field(description="论文 ID")
    content: str = Field(description="要保存的内容")
    metadata: dict[str, Any] = Field(default_factory=dict, description="元数据")


class SaveMemoryTool(BaseTool):
    """保存到长期记忆工具。"""

    name = "save_memory"
    description = "将论文或总结保存到长期记忆 (Milvus) 中。"
    args_schema = SaveMemoryInput

    @classmethod
    async def run(cls, input: SaveMemoryInput) -> dict[str, Any]:
        """保存到记忆。

        Args:
            input: 输入参数

        Returns:
            保存结果
        """
        logger.info(f"Saving to memory: {input.paper_id}")

        try:
            from memory.long_term import LongTermMemory

            memory = LongTermMemory()

            # 生成嵌入
            model = get_embedding_model()
            embedding = model.encode(input.content).tolist()

            # 保存到 Milvus
            await memory.store(
                id=input.paper_id,
                embedding=embedding,
                content=input.content,
                metadata=input.metadata,
            )

            return {
                "success": True,
                "paper_id": input.paper_id,
                "message": "Successfully saved to memory",
            }

        except Exception as e:
            logger.error(f"Error saving to memory: {e}")
            return {
                "success": False,
                "paper_id": input.paper_id,
                "error": str(e),
            }


class RetrieveMemoryInput(BaseToolInput):
    """检索记忆工具输入。"""

    query: str = Field(description="查询文本")
    n_results: int = Field(default=5, description="返回结果数")


class RetrieveMemoryTool(BaseTool):
    """从长期记忆检索工具。"""

    name = "retrieve_memory"
    description = "从长期记忆中检索相关论文或信息。"
    args_schema = RetrieveMemoryInput

    @classmethod
    async def run(cls, input: RetrieveMemoryInput) -> list[dict[str, Any]]:
        """检索记忆。

        Args:
            input: 输入参数

        Returns:
            检索结果列表
        """
        logger.info(f"Retrieving from memory for: {input.query}")

        try:
            from memory.long_term import LongTermMemory

            memory = LongTermMemory()

            # 生成查询嵌入
            model = get_embedding_model()
            query_embedding = model.encode(input.query).tolist()

            # 从 Milvus 检索
            results = await memory.retrieve(
                query_embedding=query_embedding,
                n_results=input.n_results,
            )

            return results

        except Exception as e:
            logger.error(f"Error retrieving from memory: {e}")
            return []


class ClearMemoryInput(BaseToolInput):
    """清除记忆工具输入。"""

    confirm: bool = Field(description="确认清除操作")


class ClearMemoryTool(BaseTool):
    """清除长期记忆工具。"""

    name = "clear_memory"
    description = "清除长期记忆中的所有数据 (危险操作)。"
    args_schema = ClearMemoryInput

    @classmethod
    async def run(cls, input: ClearMemoryInput) -> dict[str, Any]:
        """清除记忆。

        Args:
            input: 输入参数

        Returns:
            清除结果
        """
        if not input.confirm:
            return {"success": False, "message": "Confirmation required"}

        logger.warning("Clearing all memory")

        try:
            from memory.long_term import LongTermMemory

            memory = LongTermMemory()
            await memory.clear()

            return {
                "success": True,
                "message": "Memory cleared successfully",
            }

        except Exception as e:
            logger.error(f"Error clearing memory: {e}")
            return {
                "success": False,
                "error": str(e),
            }


def get_memory_tools() -> list[type[BaseTool]]:
    """获取所有记忆工具。

    Returns:
        记忆工具类列表
    """
    return [
        SaveMemoryTool,
        RetrieveMemoryTool,
        ClearMemoryTool,
    ]
