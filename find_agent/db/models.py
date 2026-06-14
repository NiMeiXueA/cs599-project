"""数据库模型定义。"""

import sqlite3
import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
import json

import aiosqlite

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class Session:
    """研究会话模型。"""

    id: str
    query: str
    status: str = "processing"  # processing, completed, error
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    result_json: str | None = None
    paper_count: int = 0
    domain: str | None = None
    max_papers: int = 20

    def to_dict(self) -> dict[str, Any]:
        """转换为字典。"""
        return {
            "id": self.id,
            "query": self.query,
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "result": json.loads(self.result_json) if self.result_json else None,
            "paper_count": self.paper_count,
            "domain": self.domain,
            "max_papers": self.max_papers,
        }


class Database:
    """SQLite 数据库管理器。"""

    def __init__(self, db_path: str | None = None):
        """初始化数据库。

        Args:
            db_path: 数据库文件路径，默认为 ./data/sessions.db
        """
        if db_path is None:
            data_dir = Path("./data")
            data_dir.mkdir(exist_ok=True)
            db_path = str(data_dir / "sessions.db")

        self.db_path = db_path
        self._lock = asyncio.Lock()

    async def init(self) -> None:
        """初始化数据库表。"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    query TEXT NOT NULL,
                    status TEXT DEFAULT 'processing',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    result_json TEXT,
                    paper_count INTEGER DEFAULT 0,
                    domain TEXT,
                    max_papers INTEGER DEFAULT 20
                )
            """)
            await db.commit()
            logger.info(f"Database initialized: {self.db_path}")

    async def create_session(
        self,
        session_id: str,
        query: str,
        domain: str | None = None,
        max_papers: int = 20,
    ) -> Session:
        """创建新会话。

        Args:
            session_id: 会话 ID
            query: 研究查询
            domain: 研究领域
            max_papers: 最大论文数

        Returns:
            创建的会话
        """
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    """
                    INSERT INTO sessions (id, query, domain, max_papers)
                    VALUES (?, ?, ?, ?)
                    """,
                    (session_id, query, domain, max_papers),
                )
                await db.commit()

                return Session(
                    id=session_id,
                    query=query,
                    domain=domain,
                    max_papers=max_papers,
                )

    async def update_session(
        self,
        session_id: str,
        status: str | None = None,
        result_json: str | None = None,
        paper_count: int | None = None,
    ) -> None:
        """更新会话状态。

        Args:
            session_id: 会话 ID
            status: 新状态
            result_json: 结果 JSON 字符串
            paper_count: 论文数量
        """
        async with self._lock:
            updates = ["updated_at = ?"]
            params = [datetime.now().isoformat()]

            if status is not None:
                updates.append("status = ?")
                params.append(status)
            if result_json is not None:
                updates.append("result_json = ?")
                params.append(result_json)
            if paper_count is not None:
                updates.append("paper_count = ?")
                params.append(paper_count)

            params.append(session_id)

            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    f"UPDATE sessions SET {', '.join(updates)} WHERE id = ?",
                    params,
                )
                await db.commit()

    async def get_session(self, session_id: str) -> Session | None:
        """获取会话。

        Args:
            session_id: 会话 ID

        Returns:
            会话对象，不存在则返回 None
        """
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM sessions WHERE id = ?",
                (session_id,),
            )
            row = await cursor.fetchone()

            if row:
                return Session(
                    id=row["id"],
                    query=row["query"],
                    status=row["status"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    result_json=row["result_json"],
                    paper_count=row["paper_count"],
                    domain=row["domain"],
                    max_papers=row["max_papers"],
                )
            return None

    async def list_sessions(self, limit: int = 50) -> list[Session]:
        """列出所有会话。

        Args:
            limit: 最大返回数量

        Returns:
            会话列表，按创建时间倒序
        """
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT * FROM sessions
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()

            return [
                Session(
                    id=row["id"],
                    query=row["query"],
                    status=row["status"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    result_json=row["result_json"],
                    paper_count=row["paper_count"],
                    domain=row["domain"],
                    max_papers=row["max_papers"],
                )
                for row in rows
            ]

    async def delete_session(self, session_id: str) -> bool:
        """删除会话。

        Args:
            session_id: 会话 ID

        Returns:
            是否删除成功
        """
        async with self._lock:
            async with aiosqlite.connect(self.db_path) as db:
                cursor = await db.execute(
                    "DELETE FROM sessions WHERE id = ?",
                    (session_id,),
                )
                await db.commit()
                return cursor.rowcount > 0


# 全局数据库实例
_db: Database | None = None


def get_database() -> Database:
    """获取全局数据库实例。"""
    global _db
    if _db is None:
        _db = Database()
    return _db


async def init_database() -> None:
    """初始化全局数据库。"""
    db = get_database()
    await db.init()
