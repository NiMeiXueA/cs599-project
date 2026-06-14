"""研究任务 API 路由。"""

import json
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import ValidationError

from api.models.schemas import (
    CompleteData,
    PaperData,
    ResearchRequest,
    ResearchResponse,
    SessionListResponse,
    SessionListItem,
    SessionDetailResponse,
    TaskStatusResponse,
)
from find_agent.db import Database, get_database

router = APIRouter(prefix="/api/v1", tags=["research"])


def get_db() -> Database:
    """获取数据库实例。"""
    return get_database()


@router.post("/research", response_model=ResearchResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_research_task(request: ResearchRequest) -> ResearchResponse:
    """创建研究任务。

    Args:
        request: 研究请求

    Returns:
        任务响应
    """
    task_id = str(uuid.uuid4())

    # 创建会话记录
    db = get_db()
    await db.create_session(
        session_id=task_id,
        query=request.query,
        domain=request.domain,
        max_papers=request.max_papers,
    )

    return ResearchResponse(
        task_id=task_id,
        status="processing",
        message="研究任务已创建，请通过 WebSocket 获取进度",
    )


@router.get("/research/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str) -> TaskStatusResponse:
    """获取任务状态。

    Args:
        task_id: 任务 ID

    Returns:
        任务状态响应
    """
    db = get_db()
    session = await db.get_session(task_id)

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"任务 {task_id} 不存在",
        )

    result = None
    if session.result_json:
        try:
            result = json.loads(session.result_json)
        except json.JSONDecodeError:
            pass

    return TaskStatusResponse(
        task_id=session.id,
        status=session.status,
        query=session.query,
        created_at=session.created_at,
        updated_at=session.updated_at,
        result=result,
        paper_count=session.paper_count,
    )


@router.get("/history", response_model=SessionListResponse)
async def get_history(limit: int = 50) -> SessionListResponse:
    """获取历史会话列表。

    Args:
        limit: 最大返回数量

    Returns:
        会话列表响应
    """
    db = get_db()
    sessions = await db.list_sessions(limit=limit)

    return SessionListResponse(
        sessions=[
            SessionListItem(
                id=s.id,
                query=s.query,
                status=s.status,
                created_at=s.created_at,
                paper_count=s.paper_count,
            )
            for s in sessions
        ],
        total=len(sessions),
    )


@router.get("/history/{session_id}", response_model=SessionDetailResponse)
async def get_session_detail(session_id: str) -> SessionDetailResponse:
    """获取会话详情（含消息列表）。

    Args:
        session_id: 会话 ID

    Returns:
        会话详情响应
    """
    db = get_db()
    session = await db.get_session(session_id)

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"会话 {session_id} 不存在",
        )

    messages = [
        {
            "type": "user",
            "content": session.query,
            "timestamp": session.created_at,
        }
    ]

    if session.result_json:
        try:
            result = json.loads(session.result_json)
            report = result.get("report", "")
            papers = result.get("papers", [])

            if report:
                messages.append({
                    "type": "assistant",
                    "content": report,
                    "papers": papers,
                    "timestamp": session.updated_at,
                })
        except json.JSONDecodeError:
            pass

    return SessionDetailResponse(
        id=session.id,
        query=session.query,
        status=session.status,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=messages,
        paper_count=session.paper_count,
    )


@router.delete("/history/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: str) -> None:
    """删除会话。

    Args:
        session_id: 会话 ID
    """
    db = get_db()
    success = await db.delete_session(session_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"会话 {session_id} 不存在",
        )


@router.delete("/memory", status_code=status.HTTP_204_NO_CONTENT)
async def clear_memory() -> None:
    """清除所有记忆。"""
    from memory.retrieval import MemorySystem

    memory = MemorySystem()
    await memory.clear_all()
