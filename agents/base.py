"""代理基类模块。"""

from abc import ABC, abstractmethod
from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI

from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class BaseAgent(ABC):
    """代理基类。"""

    def __init__(self, llm: ChatOpenAI | ChatAnthropic | None = None):
        """初始化代理。

        Args:
            llm: LLM 实例，None 则使用默认配置
        """
        self.llm = llm or self._get_default_llm()
        self.logger = get_logger(self.__class__.__name__)

    @staticmethod
    def _get_default_llm() -> ChatOpenAI | ChatAnthropic:
        """获取默认 LLM 实例。"""
        if config.llm.provider == "anthropic":
            return ChatAnthropic(
                model=config.llm.model,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                api_key=config.llm.get_api_key(),
                base_url=config.llm.base_url,
            )
        elif config.llm.provider == "deepseek":
            return ChatOpenAI(
                model=config.llm.model,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                api_key=config.llm.get_api_key(),
                base_url=config.llm.base_url or "https://api.deepseek",
            )
        else:
            return ChatOpenAI(
                model=config.llm.model,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                api_key=config.llm.get_api_key(),
            )

    @abstractmethod
    async def run(self, *args: Any, **kwargs: Any) -> Any:
        """执行代理任务。

        Args:
            *args: 位置参数
            **kwargs: 关键字参数

        Returns:
            执行结果
        """
        pass

    async def astream(self, *args: Any, **kwargs: Any):
        """流式执行代理任务。

        Args:
            *args: 位置参数
            **kwargs: 关键字参数

        Yields:
            中间结果
        """
        # 默认不支持流式，子类可覆盖
        result = await self.run(*args, **kwargs)
        yield result
