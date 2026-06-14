"""检索管道模块。"""

from typing import Any

from sentence_transformers import SentenceTransformer

from memory.episodic import EpisodicMemory
from memory.long_term import LongTermMemory
from memory.short_term import ShortTermMemory
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class MemorySystem:
    """记忆系统 - 整合短期、长期和情景记忆。"""

    def __init__(self):
        """初始化记忆系统。"""
        self.short_term = ShortTermMemory()
        self.long_term = LongTermMemory()
        self.episodic = EpisodicMemory()

        # 延迟加载嵌入模型
        self._embedding_model: SentenceTransformer | None = None

    @property
    def embedding_model(self) -> SentenceTransformer:
        """获取嵌入模型。"""
        if self._embedding_model is None:
            logger.info(f"Loading embedding model: {config.embedding.model}...")
            self._embedding_model = SentenceTransformer(
                config.embedding.model,
                cache_folder=config.embedding.cache_folder,
            )
        return self._embedding_model

    def embed(self, text: str) -> list[float]:
        """生成文本嵌入。

        Args:
            text: 输入文本

        Returns:
            向量嵌入
        """
        return self.embedding_model.encode(text).tolist()

    async def retrieve_relevant(
        self,
        query: str,
        n_results: int = 5,
        memory_types: list[str] | None = None,
    ) -> dict[str, Any]:
        """检索相关记忆。

        Args:
            query: 查询文本
            n_results: 每种记忆类型返回的结果数
            memory_types: 要检索的记忆类型，None 表示全部

        Returns:
            检索结果字典
        """
        if memory_types is None:
            memory_types = ["long_term", "episodic"]

        results = {
            "long_term": [],
            "episodic": [],
        }

        query_embedding = self.embed(query)

        # 检索长期记忆
        if "long_term" in memory_types:
            lt_results = await self.long_term.retrieve(
                query_embedding=query_embedding,
                n_results=n_results,
            )
            results["long_term"] = lt_results

        # 检索情景记忆
        if "episodic" in memory_types:
            ep_results = await self.episodic.find_episodes(
                task_query=query,
                limit=n_results,
            )
            results["episodic"] = [
                {
                    "id": ep.id,
                    "task": ep.task,
                    "timestamp": ep.timestamp,
                    "papers_accessed": ep.papers_accessed,
                    "results": ep.results,
                }
                for ep in ep_results
            ]

        logger.info(
            f"Retrieved {len(results['long_term'])} long-term and "
            f"{len(results['episodic'])} episodic memories"
        )

        return results

    async def store_paper(
        self,
        paper_id: str,
        content: str,
        metadata: dict[str, Any],
    ) -> None:
        """存储论文到长期记忆。

        Args:
            paper_id: 论文 ID
            content: 论文内容
            metadata: 元数据
        """
        embedding = self.embed(content)
        await self.long_term.store(
            id=paper_id,
            content=content,
            embedding=embedding,
            metadata=metadata,
        )
        logger.info(f"Stored paper {paper_id} to long-term memory")

    async def store_episode(
        self,
        task: str,
        actions: list[dict[str, Any]],
        results: dict[str, Any],
        papers_accessed: list[str] | None = None,
        duration_seconds: float | None = None,
    ) -> None:
        """存储情景记忆。

        Args:
            task: 任务描述
            actions: 执行的操作
            results: 执行结果
            papers_accessed: 访问的论文 ID
            duration_seconds: 执行时长
        """
        await self.episodic.store_episode(
            task=task,
            actions=actions,
            results=results,
            papers_accessed=papers_accessed,
            duration_seconds=duration_seconds,
        )
        logger.info(f"Stored episode for task: {task[:50]}...")

    def get_short_term_context(self, key: str, default: Any = None) -> Any:
        """获取短期记忆上下文。

        Args:
            key: 键
            default: 默认值

        Returns:
            上下文值
        """
        return self.short_term.get_context(key, default)

    def set_short_term_context(self, key: str, value: Any) -> None:
        """设置短期记忆上下文。

        Args:
            key: 键
            value: 值
        """
        self.short_term.set_context(key, value)

    async def get_statistics(self) -> dict[str, Any]:
        """获取记忆系统统计信息。

        Returns:
            统计信息
        """
        return {
            "short_term": self.short_term.get_summary(),
            "long_term_count": await self.long_term.count(),
            "episodic": self.episodic.get_statistics(),
        }

    async def clear_all(self) -> None:
        """清除所有记忆。"""
        self.short_term.clear_messages()
        self.short_term.clear_context()
        await self.long_term.clear()
        await self.episodic.clear()
        logger.info("Cleared all memory")
