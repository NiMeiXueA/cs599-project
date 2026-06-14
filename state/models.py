"""LangGraph 状态定义。"""

from typing import Annotated, Any, Literal

from langchain_core.messages import BaseMessage
from langgraph.graph import add_messages
from langgraph.managed import IsLastStep
from pydantic import BaseModel
from typing_extensions import TypedDict

from models.schemas import Paper, PaperSummary, ReflectionResult, ResearchPlan


class ResearchTask(BaseModel):
    """研究任务模型。"""

    query: str
    domain: str | None = None
    max_papers: int = 20
    date_range: tuple[str, str] | None = None
    focus_areas: list[str] = []


class ResearchState(TypedDict):
    """研究代理状态。"""

    # 任务相关
    task: ResearchTask
    plan: ResearchPlan | None

    # 消息历史 (langgraph managed)
    messages: Annotated[list[BaseMessage], add_messages]

    # 论文数据
    found_papers: list[Paper]
    selected_papers: list[Paper]
    processed_papers: dict[str, PaperSummary]  # paper_id -> summary

    # 记忆检索结果
    relevant_history: list[dict[str, Any]]

    # 记忆系统（用于嵌入计算和语义相似度判断）
    memory_system: Any | None

    # 配置对象（用于访问配置参数）
    config: Any | None

    # 中间结果
    current_summary: str
    comparison_results: list[dict[str, Any]]

    # 反思相关
    reflection_notes: list[str]
    reflection_result: ReflectionResult | None
    sufficient: bool

    # 控制流
    next_action: Literal[
        "plan",
        "search",
        "filter",
        "read",
        "summarize",
        "compare",
        "reflect",
        "report",
        "end",
    ]

    # 迭代控制
    iterations: int
    max_iterations: int

    # LLM 思考过程（每个节点可写入，前端实时展示）
    current_thinking: str

    # 空搜索防护：连续返回 0 篇论文的次数
    empty_search_count: int

    # 去重和历史记录
    seen_paper_signatures: set[str]  # 会话内已见论文签名
    dedup_stats: dict[str, Any]  # 去重统计信息

    # 最终输出
    final_report: str | None

    # is_last_step 由 langgraph managed
    is_last_step: IsLastStep


class InputState(TypedDict):
    """输入状态 - 用户查询入口。"""

    query: str
    domain: str | None
    max_papers: int
    date_range: tuple[str, str] | None


class OutputState(TypedDict):
    """输出状态 - 最终结果。"""

    final_report: str
    papers: list[Paper]
    reflections: list[str]
    iterations: int
