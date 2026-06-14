"""短期记忆模块。"""

from collections import deque
from typing import Any

from langchain_core.messages import BaseMessage

from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class ShortTermMemory:
    """短期记忆 - 对话上下文和临时状态。"""

    def __init__(self, max_messages: int = 100):
        """初始化短期记忆。

        Args:
            max_messages: 最大消息数
        """
        self.max_messages = max_messages
        self.messages: deque[BaseMessage] = deque(maxlen=max_messages)
        self.context: dict[str, Any] = {}

    def add_message(self, message: BaseMessage) -> None:
        """添加消息。

        Args:
            message: 消息对象
        """
        self.messages.append(message)
        logger.debug(f"Added message to short-term memory. Total: {len(self.messages)}")

    def get_messages(self, last_n: int | None = None) -> list[BaseMessage]:
        """获取消息。

        Args:
            last_n: 获取最后 n 条消息，None 表示全部

        Returns:
            消息列表
        """
        if last_n is None:
            return list(self.messages)
        return list(self.messages)[-last_n:]

    def clear_messages(self) -> None:
        """清除所有消息。"""
        self.messages.clear()
        logger.debug("Cleared short-term memory messages")

    def set_context(self, key: str, value: Any) -> None:
        """设置上下文变量。

        Args:
            key: 键
            value: 值
        """
        self.context[key] = value
        logger.debug(f"Set context: {key}")

    def get_context(self, key: str, default: Any = None) -> Any:
        """获取上下文变量。

        Args:
            key: 键
            default: 默认值

        Returns:
            上下文值
        """
        return self.context.get(key, default)

    def clear_context(self) -> None:
        """清除所有上下文。"""
        self.context.clear()
        logger.debug("Cleared short-term memory context")

    def get_summary(self) -> dict[str, Any]:
        """获取记忆摘要。

        Returns:
            记忆摘要
        """
        return {
            "message_count": len(self.messages),
            "context_keys": list(self.context.keys()),
        }
