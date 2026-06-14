"""工具基类模块。"""

from abc import ABC, abstractmethod
from typing import Any

from langchain_core.tools import StructuredTool
from pydantic import BaseModel


class BaseToolInput(BaseModel):
    """工具输入基类。"""

    pass


class BaseTool(ABC):
    """工具基类。"""

    name: str = ""
    description: str = ""
    args_schema: type[BaseModel] = BaseToolInput

    @classmethod
    @abstractmethod
    async def run(cls, input: BaseModel) -> Any:
        """执行工具逻辑。

        Args:
            input: 工具输入

        Returns:
            工具执行结果
        """
        pass

    @classmethod
    def to_langchain_tool(cls) -> StructuredTool:
        """转换为 LangChain 工具。

        Returns:
            LangChain StructuredTool 实例
        """
        return StructuredTool.from_function(
            func=cls.run,
            name=cls.name,
            description=cls.description,
            args_schema=cls.args_schema,
        )
