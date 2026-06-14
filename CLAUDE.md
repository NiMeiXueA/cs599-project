# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

Find-Agent 是基于 LangGraph 的学术研究代理系统，通过自主论文搜索、总结和对比生成研究报告。

### 常用命令

```bash
# 安装依赖
pip install -e .

# 运行研究任务
find-agent research "query"
find-agent research "Federated Learning" -n 30 -o report.md --stream

# 启动 Web 服务（FastAPI + 前端）
find-agent web                                 # 默认 0.0.0.0:8000
find-agent web --port 3000 --reload            # 开发模式

# 前端开发（需要先 cd find_agent/web/frontend）
cd find_agent/web/frontend
npm install                                    # 安装前端依赖
npm run dev                                    # Vite 开发服务器（代理 API 到 localhost:8000）
npm run build                                  # 构建到根目录 static/

# 模型管理（国内推荐使用镜像）
find-agent download-model                               # 下载默认嵌入模型
find-agent download-model --hf-endpoint https://hf-mirror.com
find-agent download-model --show-path                   # 查看模型缓存路径

# 查看统计/清除记忆
find-agent stats
find-agent clear

# 测试
pytest                           # 运行所有测试
pytest tests/test_imports.py     # 运行单个测试文件
pytest -k "test_name"            # 运行匹配的测试

# 代码质量
ruff check .                     # Lint
ruff check --fix .               # 自动修复
black .                          # 格式化
mypy .                           # 类型检查

# 代码风格（项目配置）
line-length: 100                 # ruff/black 统一配置
target-version: py311
asyncio_mode: auto               # pytest 自动处理异步
```

## 核心架构

### LangGraph 状态机工作流

研究流程通过 `workflows/graph.py` 中的 `StateGraph` 定义，状态为 `ResearchState`（`state/models.py`）。

**节点流程**：planner → search → filter → read → summarize/compare → reflect → (search/compare/report)

- **条件路由**：`workflows/edges.py` 根据状态决定下一步
- **节点实现**：`workflows/nodes.py` 包含各节点的执行逻辑

**搜索策略**：采用"固定搜索次数"策略
- 最多执行 5 次搜索迭代（`max_search_iterations = 5`）
- 使用 `plan.search_queries` 中的查询词，由 `reflection_node` 动态生成新搜索词
- 不强制要求达到目标论文数，接受实际找到的结果
- 在 `filter_node` 中递增 `iterations` 计数器

### Web 子系统

项目包含完整的 Web UI，由 FastAPI 后端 + React 前端组成。

**后端**（`api/`）：
- `api/main.py` — FastAPI 应用，生命周期管理，静态文件挂载
- `api/routes/research.py` — REST API（`/api/v1/research`、`/history`、`/memory`）
- `api/websocket/handler.py` — WebSocket 实时研究进度推送
- `api/models/schemas.py` — 请求/响应 Pydantic 模型

**前端**（`find_agent/web/frontend/`）：
- Vite 5 + React 18 + TypeScript + Tailwind CSS
- 状态管理：Zustand；数据获取：React Query
- Vite 开发模式代理 API 到 `localhost:8000`，构建输出到根 `static/`

**会话存储**（`find_agent/db/`）：
- SQLite 数据库（`./data/sessions.db`），使用 `aiosqlite` 异步操作
- `Database` 类提供会话 CRUD（创建、查询、列表、删除）
- 启动时通过 `init_database()` 初始化

**API 端点**：

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/research` | 创建研究任务 |
| GET | `/api/v1/research/{task_id}` | 查询任务状态 |
| GET | `/api/v1/history` | 历史会话列表 |
| DELETE | `/api/v1/history/{session_id}` | 删除会话 |
| DELETE | `/api/v1/memory` | 清除记忆 |
| WS | `/api/v1/ws/research/{task_id}` | 实时研究进度 |
| GET | `/health` | 健康检查 |

### 代理系统

- **基类**：`agents/base.py` 中的 `BaseAgent` 是抽象基类
  - 子类**必须实现** `async def run(self, *args, **kwargs)` 方法
  - 支持 `astream()` 实现流式输出
- **ResearchAgent**：主代理，协调研究流程（`agents/researcher.py`）
- **PlannerAgent**：研究规划代理（`agents/planner.py`）

### 工具系统

- **基类**：`tools/base.py` 中的 `BaseTool`
  - 使用 `args_schema` 指定输入类（Pydantic BaseModel）
  - 实现 `@classmethod async def run(cls, input: BaseModel)`
- **使用模式**：直接调用 `ToolClass.run(InputClass(...))`
  - **错误**：`tool.Input(...)`（BaseTool 没有 Input 属性）
  - **正确**：`import InputClass; ToolClass.run(InputClass(...))`

### 记忆系统

`memory/retrieval.py` 中的 `MemorySystem` 整合三层记忆：

1. **短期记忆** (`ShortTermMemory`)：当前会话消息和上下文
2. **长期记忆** (`LongTermMemory`)：Milvus 向量存储论文内容
3. **情景记忆** (`EpisodicMemory`)：任务执行历史

嵌入模型默认使用 `BAAI/bge-base-en-v1.5`（768 维，COSINE 相似度）。

## 重要开发规范

### Bug 修复记录

**每次 Bug 修复后必须追加记录到** `docs/bug_fix_log.md`，格式：
（规范定义在 `.codemoss/prompt.json`）

```markdown
# Bug XXX

## Bug 原因
一句话描述真正根因

## 修复前代码
```python
# 关键代码
```

## 修复后代码
```python
# 修复后代码
```

## 修复方式
* 修改了什么
* 为什么有效

---
```

### 数据源系统

`tools/search.py` 的 `CombinedSearchTool` 整合多个数据源：
- **付费数据源**：Arxiv, Semantic Scholar
- **免费数据源**（`tools/free_sources.py`）：
  - OpenAlex（论文 + 摘要）
  - PubMed（生物医学，通过 efetch 获取摘要）
  - Crossref, CORE, DataCite

使用 `source="all_free"` 调用免费数据源（工作流默认配置）。

### 去重系统

`utils/deduplication.py` 实现三层去重机制（由 `tools/search.py` 的 `CombinedSearchTool` 使用）：

1. **Level 1**: 精确 ID 去重（arxiv_id、corpusId）
2. **Level 2**: 签名去重（标题 + 第一作者 + 年份的 SHA256）
3. **Level 3**: 模糊标题去重（Levenshtein 相似度，阈值 0.9）

会话级去重通过 `ResearchState.seen_paper_signatures` 追踪。

### 常见陷阱

| 问题 | 正确做法 |
|------|----------|
| Pydantic BaseModel 访问 | `model.field` 而非 `model['field']` |
| PyMilvus DataType | `from pymilvus import DataType` 使用 `DataType.XXX` |
| BaseTool 输入 | 导入独立的 Input 类，不用 `Tool.Input` |
| LLM Provider | 默认 `deepseek`，支持 openai/anthropic，检查 `config.llm.provider` |
| HF 模型下载 | 国内网络设置 `HF_ENDPOINT=https://hf-mirror.com` |
| ChatAnthropic | 不支持 `base_url` 参数，只 ChatOpenAI 支持 |

### 日志系统

使用 `loguru`，日志文件位于 `./data/logs/`：
- 自动轮转：100 MB
- 保留时间：30 天
- 开启思考过程：`SHOW_THINKING=1`（仅 Anthropic 有效）

### 环境变量

必需：`LLM_API_KEY` 或 `<PROVIDER>_API_KEY`（默认 provider 为 `deepseek`）

```bash
# LLM 配置
LLM_PROVIDER=deepseek                    # openai | anthropic | deepseek
LLM_API_KEY=your-key                     # 通用 API Key
# 或使用 provider 专用 Key
DEEPSEEK_API_KEY=your-key
OPENAI_API_KEY=your-key
ANTHROPIC_API_KEY=your-key

# 可选配置
SHOW_THINKING=1                          # 显示 Claude 思考过程（仅 Anthropic）
SENTENCE_TRANSFORMERS_HOME=./cache      # 嵌入模型缓存目录
HF_ENDPOINT=https://hf-mirror.com        # HuggingFace 镜像（国内网络）

# 代理行为
AGENT_ENABLE_PDF_DOWNLOAD=true           # 启用 PDF 下载
AGENT_PDF_SAVE_DIR=./data/pdfs           # PDF 保存目录
AGENT_ENABLE_JOURNAL_RATING=true         # 启用期刊评级查询

# API 配置（可选，提高限流）
API_OPENALEX_API_KEY=...                 # OpenAlex
API_CORE_API_KEY=...                     # CORE（免费申请）
API_PUBMED_API_KEY=...                   # PubMed
API_FENQUBIAO_API_KEY=...                # 中科院分区表
```

### 配置文件结构

所有配置通过 `utils/config.py` 的单例 `config` 访问：
- `config.llm` - LLM 配置
- `config.milvus` - 向量数据库配置
- `config.embedding` - 嵌入模型配置
- `config.api` - API 客户端配置
- `config.agent` - 代理行为配置
- `config.logging` - 日志配置

## 扩展开发

### 添加新工具

```python
from tools.base import BaseTool, BaseToolInput
from pydantic import BaseModel, Field

class MyToolInput(BaseToolInput):
    query: str = Field(description="查询")

class MyTool(BaseTool):
    name = "my_tool"
    description = "我的工具"
    args_schema = MyToolInput

    @classmethod
    async def run(cls, input: MyToolInput):
        # 实现逻辑
        pass
```

### 添加新代理

```python
from agents.base import BaseAgent

class MyAgent(BaseAgent):
    async def run(self, *args, **kwargs):
        # 实现逻辑
        pass
```

### 修改工作流

在 `workflows/graph.py` 的 `create_research_graph()` 中：
- `add_node()` 添加新节点
- `add_edge()` 或 `add_conditional_edges()` 添加路由
- 在 `workflows/nodes.py` 实现节点函数
- 在 `workflows/edges.py` 实现条件路由函数

## 技术栈

- **后端框架**：LangGraph, LangChain, FastAPI
- **LLM**：OpenAI / Anthropic / DeepSeek（默认）
- **向量数据库**：PyMilvus (本地文件存储 `./data/milvus.db`)
- **会话存储**：SQLite（`aiosqlite`，`./data/sessions.db`）
- **嵌入**：sentence-transformers (默认 `BAAI/bge-base-en-v1.5`)
- **数据源**：Arxiv, Semantic Scholar, OpenAlex, PubMed, Crossref, CORE
- **前端**：React 18 + TypeScript + Tailwind CSS + Vite 5
- **CLI**：Typer + Rich
- **Python**：≥3.11
