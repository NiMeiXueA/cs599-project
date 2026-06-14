"""记忆系统基类模块。"""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class MemoryEntry(BaseModel):
    """记忆条目模型。"""

    id: str
    content: str
    metadata: dict[str, Any]
    timestamp: float
    embedding: list[float] | None = None


class BaseMemory(ABC):
    """记忆系统基类。"""

    @abstractmethod
    async def store(self, id: str, content: str, embedding: list[float], metadata: dict[str, Any]) -> None:
        """存储记忆。

        Args:
            id: 唯一标识
            content: 内容
            embedding: 向量嵌入
            metadata: 元数据
        """
        pass

    @abstractmethod
    async def retrieve(self, query_embedding: list[float], n_results: int = 5) -> list[dict[str, Any]]:
        """检索记忆。

        Args:
            query_embedding: 查询向量
            n_results: 返回结果数

        Returns:
            检索结果列表
        """
        pass

    @abstractmethod
    async def get(self, id: str) -> dict[str, Any] | None:
        """获取特定记忆。

        Args:
            id: 唯一标识

        Returns:
            记忆内容或 None
        """
        pass

    @abstractmethod
    async def delete(self, id: str) -> bool:
        """删除记忆。

        Args:
            id: 唯一标识

        Returns:
            是否成功删除
        """
        pass

    @abstractmethod
    async def clear(self) -> None:
        """清除所有记忆。"""
        pass
