"""API 请求和响应模型。"""

from pydantic import BaseModel, Field
from typing import Any, Optional


class ResearchRequest(BaseModel):
    """研究任务请求。"""

    query: str = Field(..., description="研究查询", min_length=1)
    domain: Optional[str] = Field(None, description="研究领域")
    max_papers: int = Field(20, description="最大论文数", ge=1, le=100)
    date_range: Optional[tuple[str, str]] = Field(None, description="日期范围")


class ResearchResponse(BaseModel):
    """研究任务响应。"""

    task_id: str = Field(..., description="任务 ID")
    status: str = Field(..., description="状态: processing, completed, error")
    message: str = Field(..., description="状态消息")


class TaskStatusResponse(BaseModel):
    """任务状态响应。"""

    task_id: str
    status: str
    query: str
    created_at: str
    updated_at: str
    result: Optional[dict[str, Any]] = None
    paper_count: int = 0
    error: Optional[str] = None


class SessionListItem(BaseModel):
    """会话列表项。"""

    id: str
    query: str
    status: str
    created_at: str
    paper_count: int


class SessionListResponse(BaseModel):
    """会话列表响应。"""

    sessions: list[SessionListItem]
    total: int


class SessionDetailResponse(BaseModel):
    """会话详情响应（含消息列表）。"""

    id: str
    query: str
    status: str
    created_at: str
    updated_at: str
    messages: list[dict[str, Any]] = Field(default_factory=list, description="消息列表")
    paper_count: int = 0


class WebSocketMessage(BaseModel):
    """WebSocket 消息。"""

    type: str = Field(..., description="消息类型: progress, paper, complete, error")
    data: dict[str, Any] = Field(default_factory=dict, description="消息数据")


class ProgressData(BaseModel):
    """进度数据。"""

    stage: str
    message: str = ""
    iteration: int = 0
    max_iterations: int = 5


class PaperData(BaseModel):
    """论文数据。"""

    id: str
    title: str
    authors: list[str] = []
    year: int = 0
    venue: str = ""
    url: str = ""
    abstract: str = ""
    citation_count: int = 0
    journal_rating: Optional[str] = None


class CompleteData(BaseModel):
    """完成数据。"""

    report: str
    papers: list[dict[str, Any]]
    papers_found: int
    papers_processed: int
    iterations: int
    duration: float
