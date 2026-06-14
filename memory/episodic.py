"""情景记忆模块。"""

from datetime import datetime
from pathlib import Path
from typing import Any

import aiofiles
import aiofiles.os
from pydantic import BaseModel

from utils.logger import get_logger

logger = get_logger(__name__)


class Episode(BaseModel):
    """情景记忆条目。"""

    id: str
    timestamp: str
    task: str
    actions: list[dict[str, Any]]
    results: dict[str, Any]
    papers_accessed: list[str]
    duration_seconds: float | None = None
    metadata: dict[str, Any] = {}


class EpisodicMemory:
    """情景记忆 - 任务历史记录。"""

    def __init__(self, storage_dir: str | None = None):
        """初始化情景记忆。

        Args:
            storage_dir: 存储目录
        """
        self.storage_dir = Path(storage_dir or "./data/episodic")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._episodes: dict[str, Episode] = {}

    async def store_episode(
        self,
        task: str,
        actions: list[dict[str, Any]],
        results: dict[str, Any],
        papers_accessed: list[str] | None = None,
        duration_seconds: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Episode:
        """存储情景记忆。

        Args:
            task: 任务描述
            actions: 执行的操作列表
            results: 执行结果
            papers_accessed: 访问的论文 ID 列表
            duration_seconds: 执行时长
            metadata: 额外元数据

        Returns:
            创建的情景记忆
        """
        import uuid

        episode_id = str(uuid.uuid4())
        timestamp = datetime.now().isoformat()

        episode = Episode(
            id=episode_id,
            timestamp=timestamp,
            task=task,
            actions=actions,
            results=results,
            papers_accessed=papers_accessed or [],
            duration_seconds=duration_seconds,
            metadata=metadata or {},
        )

        # 存储到内存
        self._episodes[episode_id] = episode

        # 持久化到磁盘
        await self._persist_episode(episode)

        logger.info(f"Stored episode: {episode_id} for task: {task[:50]}...")
        return episode

    async def _persist_episode(self, episode: Episode) -> None:
        """持久化情景记忆到磁盘。

        Args:
            episode: 情景记忆对象
        """
        import json

        # 按日期组织存储
        date_str = datetime.fromisoformat(episode.timestamp).strftime("%Y-%m-%d")
        date_dir = self.storage_dir / date_str
        date_dir.mkdir(exist_ok=True)

        file_path = date_dir / f"{episode.id}.json"

        async with aiofiles.open(file_path, "w", encoding="utf-8") as f:
            await f.write(episode.model_dump_json(indent=2))

        logger.debug(f"Persisted episode to: {file_path}")

    async def get_episode(self, episode_id: str) -> Episode | None:
        """获取情景记忆。

        Args:
            episode_id: 情景记忆 ID

        Returns:
            情景记忆对象或 None
        """
        # 先从内存查找
        if episode_id in self._episodes:
            return self._episodes[episode_id]

        # 从磁盘加载
        episode = await self._load_episode(episode_id)
        if episode:
            self._episodes[episode_id] = episode

        return episode

    async def _load_episode(self, episode_id: str) -> Episode | None:
        """从磁盘加载情景记忆。

        Args:
            episode_id: 情景记忆 ID

        Returns:
            情景记忆对象或 None
        """
        import json

        # 搜索所有日期目录
        async for date_dir in aiofiles.os.scandir(self.storage_dir):
            if date_dir.is_dir():
                file_path = Path(date_dir.path) / f"{episode_id}.json"
                if file_path.exists():
                    async with aiofiles.open(file_path, "r", encoding="utf-8") as f:
                        content = await f.read()
                        return Episode.model_validate_json(content)

        return None

    async def find_episodes(
        self,
        task_query: str | None = None,
        paper_id: str | None = None,
        limit: int = 10,
    ) -> list[Episode]:
        """查找情景记忆。

        Args:
            task_query: 任务查询字符串
            paper_id: 论文 ID
            limit: 最大返回数量

        Returns:
            情景记忆列表
        """
        results = []

        for episode in self._episodes.values():
            # 按任务查询过滤
            if task_query and task_query.lower() not in episode.task.lower():
                continue

            # 按论文 ID 过滤
            if paper_id and paper_id not in episode.papers_accessed:
                continue

            results.append(episode)

            if len(results) >= limit:
                break

        return sorted(results, key=lambda e: e.timestamp, reverse=True)[:limit]

    async def get_recent_episodes(self, n: int = 10) -> list[Episode]:
        """获取最近的情景记忆。

        Args:
            n: 返回数量

        Returns:
            最近的情景记忆列表
        """
        episodes = sorted(self._episodes.values(), key=lambda e: e.timestamp, reverse=True)
        return episodes[:n]

    async def clear(self) -> None:
        """清除所有情景记忆。"""
        self._episodes.clear()
        # 注意: 不删除磁盘文件
        logger.info("Cleared in-memory episodes")

    def get_statistics(self) -> dict[str, Any]:
        """获取统计信息。

        Returns:
            统计信息
        """
        total_duration = sum(
            e.duration_seconds or 0 for e in self._episodes.values()
        )
        total_papers = sum(len(e.papers_accessed) for e in self._episodes.values())

        return {
            "total_episodes": len(self._episodes),
            "total_duration_seconds": total_duration,
            "total_papers_accessed": total_papers,
            "average_duration_seconds": total_duration / len(self._episodes) if self._episodes else 0,
        }
