# Find-Agent

基于 LangGraph 的自主学术研究代理系统，自动搜索、总结、对比论文并生成结构化研究报告。

## 方向

方向一：Agentic AI 原生开发

## 技术栈

- AI IDE: Claude Code, Codex
- LLM: DeepSeek API（支持 OpenAI / Anthropic）
- 框架: LangGraph + LangChain
- Web: FastAPI + React 18 + TypeScript + Tailwind CSS
- 向量库: PyMilvus（本地文件）
- 嵌入: sentence-transformers (BAAI/bge-base-en-v1.5)
- CLI: Typer + Rich

## 目录结构

```
find-agent/
├── agents/              # 代理实现（BaseAgent → ResearchAgent → PlannerAgent）
├── api/                 # FastAPI 路由 + WebSocket + 数据模型
│   ├── routes/          # REST API 端点
│   └── websocket/       # 实时进度推送
├── find_agent/
│   ├── db/              # SQLite 会话存储
│   └── web/frontend/    # React + Vite + Tailwind 前端
├── tools/               # 工具系统（搜索、总结、对比、PDF、评级）
├── memory/              # 三层记忆（短期/长期 Milvus/情景）
├── workflows/           # LangGraph 状态机（图定义/节点/路由）
├── state/               # 状态模型定义
├── prompts/             # LLM 提示词模板
├── models/              # Pydantic 数据模型
├── utils/               # 配置、日志、去重、相似度
├── static/              # 前端构建产物
├── data/                # 运行时数据（日志/数据库/嵌入模型）
├── main.py              # CLI 入口
└── pyproject.toml       # 项目配置
```

## 环境搭建

### 1. 依赖安装

```bash
git clone <repo-url>
cd Find-Agent
pip install -e .

# 可选：前端开发
cd find_agent/web/frontend && npm install && cd ../../..
```

### 2. 环境变量配置

```bash
cp .env.example .env
```

编辑 `.env`，配置 LLM API Key：

```bash
LLM_PROVIDER=deepseek
LLM_API_KEY=your-api-key-here

# 国内网络下载嵌入模型
HF_ENDPOINT=https://hf-mirror.com
```

完整配置项见 `.env.example`。

### 3. 启动

```bash
# CLI 模式
find-agent research "Federated Learning"

# Web 模式
find-agent web
# 访问 http://localhost:8000
```

## 界面展示

### 主界面

![主界面](docs/images/main-ui.png)

左侧会话历史面板管理多次研究会话，右侧提供预设研究主题快捷入口，底部输入框支持自由输入研究问题。

### 研究报告

![研究报告](docs/images/research-report.png)

系统自动生成结构化研究报告，包含引言、方法概述、主要发现和论文总结，每篇论文附带 LLM 生成的摘要分析。

### 论文列表

![论文列表](docs/images/paper-list.png)

搜索结果以列表形式展示论文标题、作者、来源和年份，支持点击查看原文链接。

## 工作流

```
Planner → QueryExpansion → Search → Filter → Read → Summarize → Compare → Reflect
                                              ↑                        │
                                              └────── Search ←────────┘
                                                          │
                                                    Report → END
```

- **Planner**: LLM 分析研究任务，制定搜索计划
- **Search**: 多数据源论文搜索（OpenAlex / PubMed / Crossref / CORE）
- **Filter**: 语义相似度 + 引用次数混合排序去重
- **Read/Summarize**: 获取论文详情，LLM 生成结构化摘要
- **Compare**: 多论文对比分析
- **Reflect**: LLM 自主决策是否继续搜索（动态搜索次数 + 动态论文数量）
- **Report**: 生成 Markdown 研究报告

## 核心特性

- LLM 动态决策：搜索次数、每次搜索数量、搜索关键词均由反思 LLM 自主判断
- 实时流式输出：思考过程 + 阶段进度 + 论文详情，WebSocket 推送到前端
- 空搜索防护：连续 3 次无结果自动停止，避免死循环
- 三层记忆：短期对话 / 长期向量检索 / 情景任务历史
- 多数据源去重：精确 ID + 签名哈希 + 模糊标题匹配

## 项目状态

- [x] Proposal
- [x] MVP
- [ ] Final

## 许可证

[Apache License 2.0](LICENSE)
