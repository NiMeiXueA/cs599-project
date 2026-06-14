"""WebSocket 处理器。"""

import asyncio
import json
import uuid
import urllib.parse
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from utils.logger import get_logger

logger = get_logger(__name__)


def _ensure_paper_url(paper: dict[str, Any]) -> dict[str, Any]:
    """确保论文字典有有效的 URL。

    如果 URL 为空，按优先级生成备用链接：
    1. DOI 链接（如有 DOI）
    2. Google Scholar 搜索链接
    """
    url = paper.get("url", "")

    if not url or not url.strip():
        doi = paper.get("doi") or (paper.get("metadata") or {}).get("doi")
        if doi:
            paper["url"] = f"https://doi.org/{doi}"
        else:
            title = paper.get("title", "")
            if title:
                paper["url"] = f"https://scholar.google.com/scholar?q={urllib.parse.quote(title)}"

    return paper


class WebSocketHandler:
    """WebSocket 连接处理器。"""

    def __init__(self):
        """初始化处理器。"""
        self.active_connections: dict[str, WebSocket] = {}
        self._agent: Any = None
        self.running_tasks: dict[str, asyncio.Task] = {}

    @property
    def agent(self):
        """延迟获取代理实例。"""
        if self._agent is None:
            from agents.researcher import ResearchAgent
            from memory.retrieval import MemorySystem

            self._agent = ResearchAgent(memory_system=MemorySystem())
        return self._agent

    async def connect(self, websocket: WebSocket, task_id: str) -> None:
        """接受 WebSocket 连接。

        Args:
            websocket: WebSocket 连接
            task_id: 任务 ID
        """
        await websocket.accept()
        self.active_connections[task_id] = websocket
        logger.info(f"WebSocket connected: {task_id}")

    def disconnect(self, task_id: str) -> None:
        """断开连接。

        Args:
            task_id: 任务 ID
        """
        if task_id in self.active_connections:
            del self.active_connections[task_id]
            logger.info(f"WebSocket disconnected: {task_id}")

        # 取消正在运行的任务
        if task_id in self.running_tasks:
            task = self.running_tasks[task_id]
            if not task.done():
                task.cancel()
            del self.running_tasks[task_id]

    async def send_message(self, task_id: str, message: dict[str, Any]) -> None:
        """发送消息到客户端。

        Args:
            task_id: 任务 ID
            message: 消息内容
        """
        websocket = self.active_connections.get(task_id)
        if websocket:
            try:
                logger.info(f"Sending message to {task_id}: type={message.get('type')}")
                await websocket.send_json(message)
                logger.info(f"Message sent successfully to {task_id}")
            except Exception as e:
                logger.error(f"Failed to send message: {e}", exc_info=True)
                self.disconnect(task_id)
        else:
            logger.warning(f"No active WebSocket connection for task {task_id}")

    async def start_research(
        self,
        task_id: str,
        query: str,
        domain: str | None = None,
        max_papers: int = 20,
    ) -> None:
        """启动研究任务。

        Args:
            task_id: 任务 ID
            query: 研究查询
            domain: 研究领域
            max_papers: 最大论文数
        """
        # 发送开始消息
        await self.send_message(task_id, {
            "type": "start",
            "data": {"query": query, "domain": domain, "max_papers": max_papers},
        })

        try:
            # 流式执行研究
            async for update in self.agent.astream_research(query, domain, max_papers):
                stage = update.get("stage", "unknown")
                logger.info(f"WebSocket update: stage={stage}, keys={list(update.keys())}")

                if stage == "complete":
                    logger.info(f"Sending complete message for task {task_id}")
                    papers_list = []
                    for p in update.get("papers", []):
                        paper_dict = {
                            "id": p.id,
                            "title": p.title,
                            "authors": p.authors,
                            "year": p.year,
                            "venue": p.venue,
                            "url": p.url,
                            "abstract": p.abstract,
                            "citation_count": p.citation_count,
                            "metadata": p.metadata if hasattr(p, "metadata") else {},
                        }
                        papers_list.append(_ensure_paper_url(paper_dict))
                    await self.send_message(task_id, {
                        "type": "complete",
                        "data": {
                            "report": update.get("report", ""),
                            "papers": papers_list,
                        },
                    })

                    # 保存研究结果到数据库
                    try:
                        from find_agent.db import get_database
                        db = get_database()
                        result_data = {
                            "report": update.get("report", ""),
                            "papers": papers_list,
                        }
                        await db.update_session(
                            task_id,
                            status="completed",
                            result_json=json.dumps(result_data, ensure_ascii=False),
                            paper_count=len(papers_list),
                        )
                    except Exception as save_err:
                        logger.error(f"Failed to save session result: {save_err}")

                elif stage == "thinking":
                    # 实时推送 LLM 思考过程
                    thinking_text = update.get("thinking", "")
                    node_name = update.get("node", "")
                    if thinking_text:
                        await self.send_message(task_id, {
                            "type": "thinking",
                            "data": {
                                "thinking": thinking_text,
                                "node": node_name,
                            },
                        })

                elif stage.endswith("_papers") and "papers" in update:
                    papers_data = []
                    for p in update["papers"]:
                        paper_dict = {
                            "id": p.get("id", ""),
                            "title": p.get("title", ""),
                            "authors": p.get("authors", []),
                            "year": p.get("year"),
                            "venue": p.get("venue", ""),
                            "url": p.get("url", ""),
                            "abstract": p.get("abstract", ""),
                            "citation_count": p.get("citation_count", 0),
                        }
                        papers_data.append(_ensure_paper_url(paper_dict))
                    await self.send_message(task_id, {
                        "type": "papers",
                        "data": {"papers": papers_data},
                    })
                else:
                    # 进度更新
                    await self.send_message(task_id, {
                        "type": "progress",
                        "data": {
                            "stage": stage,
                            "message": self._get_stage_message(stage),
                        },
                    })

        except asyncio.CancelledError:
            logger.info(f"Research task cancelled: {task_id}")
            await self.send_message(task_id, {
                "type": "cancelled",
                "data": {"message": "研究任务已取消"},
            })
        except Exception as e:
            logger.error(f"Research task failed: {e}", exc_info=True)
            await self.send_message(task_id, {
                "type": "error",
                "data": {"message": str(e)},
            })

    def _get_stage_message(self, stage: str) -> str:
        """获取阶段消息。

        Args:
            stage: 阶段名称

        Returns:
            阶段消息
        """
        messages = {
            "plan": "制定研究计划...",
            "search": "搜索相关论文...",
            "filter": "筛选高质量论文...",
            "read": "读取论文内容...",
            "summarize": "生成论文摘要...",
            "compare": "对比分析论文...",
            "reflect": "评估研究结果...",
        }
        return messages.get(stage, f"执行 {stage}...")

    async def run_research_task(
        self,
        task_id: str,
        query: str,
        domain: str | None = None,
        max_papers: int = 20,
    ) -> None:
        """运行研究任务（在后台）。

        Args:
            task_id: 任务 ID
            query: 研究查询
            domain: 研究领域
            max_papers: 最大论文数
        """
        task = asyncio.create_task(
            self.start_research(task_id, query, domain, max_papers)
        )
        self.running_tasks[task_id] = task


# 全局处理器实例
_handler: WebSocketHandler | None = None


def get_websocket_handler() -> WebSocketHandler:
    """获取全局 WebSocket 处理器。"""
    global _handler
    if _handler is None:
        _handler = WebSocketHandler()
    return _handler
