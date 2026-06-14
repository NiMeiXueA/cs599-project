"""FastAPI Web 应用入口。"""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.routes.research import router as research_router
from api.websocket.handler import get_websocket_handler
from find_agent.db import init_database
from utils.logger import get_logger, setup_logger

logger = get_logger(__name__)

# 静态文件路径（前端构建产物）
STATIC_DIR = Path(__file__).parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理。"""
    # 启动时初始化
    setup_logger()
    logger.info("Starting Find-Agent Web API")

    # 初始化数据库
    await init_database()
    logger.info("Database initialized")

    yield

    # 关闭时清理
    logger.info("Shutting down Find-Agent Web API")


# 创建 FastAPI 应用
app = FastAPI(
    title="Find-Agent API",
    description="学术研究代理系统 Web API",
    version="0.1.0",
    lifespan=lifespan,
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发环境允许所有来源
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(research_router)


@app.get("/health")
async def health_check():
    """健康检查端点。"""
    return {"status": "ok", "service": "find-agent-api"}


@app.websocket("/api/v1/ws/research/{task_id}")
async def websocket_research(websocket: WebSocket, task_id: str):
    """研究任务 WebSocket 端点。

    连接后需要发送研究参数：
    {
        "action": "start",
        "query": "...",
        "domain": "...",
        "max_papers": 20
    }
    """
    handler = get_websocket_handler()
    await handler.connect(websocket, task_id)

    try:
        while True:
            # 接收客户端消息
            data = await websocket.receive_json()
            action = data.get("action")

            if action == "start":
                # 启动研究任务
                query = data.get("query")
                domain = data.get("domain")
                max_papers = data.get("max_papers", 20)

                if not query:
                    await websocket.send_json({
                        "type": "error",
                        "data": {"message": "缺少 query 参数"},
                    })
                    continue

                # 更新数据库状态
                from find_agent.db import get_database
                db = get_database()
                session = await db.get_session(task_id)
                if session:
                    await db.update_session(task_id, status="processing")

                # 启动研究任务
                await handler.run_research_task(task_id, query, domain, max_papers)

            elif action == "cancel":
                # 取消研究任务
                handler.disconnect(task_id)
                await websocket.send_json({
                    "type": "cancelled",
                    "data": {"message": "研究任务已取消"},
                })

    except WebSocketDisconnect:
        handler.disconnect(task_id)
    except Exception as e:
        logger.error(f"WebSocket error: {e}", exc_info=True)
        handler.disconnect(task_id)


# 挂载静态文件（如果存在）
if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
    logger.info(f"Static files mounted from {STATIC_DIR}")
else:
    logger.warning(f"Static files directory not found: {STATIC_DIR}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
