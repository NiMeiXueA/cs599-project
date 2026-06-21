# Find-Agent 规格文档 (Specs)

> **项目名称**：Find-Agent — 基于 LangGraph 的学术研究代理系统
> **文档版本**：v1.0.0
> **最后更新**：2026-06-21
> **Python 版本**：≥ 3.11

---

## 目录

1. [项目背景](#1-项目背景)
2. [项目目标](#2-项目目标)
3. [用户角色](#3-用户角色)
4. [功能模块](#4-功能模块)
5. [页面设计](#5-页面设计)
6. [业务流程](#6-业务流程)
7. [接口设计](#7-接口设计)
8. [数据库设计](#8-数据库设计)
9. [Agent / AI 能力设计](#9-agent--ai-能力设计)
10. [权限与鉴权](#10-权限与鉴权)
11. [异常处理](#11-异常处理)
12. [验收标准](#12-验收标准)
13. [后续扩展](#13-后续扩展)
14. [开发优先级建议](#14-开发优先级建议)
15. [推荐项目目录结构](#15-推荐项目目录结构)

---

## 1. 项目背景

### 1.1 学术研究痛点

学术研究中论文调研工作存在以下系统性问题：

**检索效率低**
- 手动搜索需要在 Google Scholar、Arxiv、PubMed、Semantic Scholar 等多个平台间切换
- 不同数据库的检索语法不统一，检索策略难以复用
- 单次检索通常只能覆盖 20-50 篇论文，难以全面覆盖研究主题

**多源结果重复严重**
- 同一篇论文可能被 OpenAlex、Crossref、Semantic Scholar 同时索引
- 手动去重工作量大，容易遗漏或误判
- 跨数据库的论文 ID 体系不统一（arxiv_id vs corpusId vs DOI）

**论文阅读与对比耗时**
- 阅读一篇论文摘要和结论需要 10-30 分钟
- 对比 5 篇以上论文的方法、数据集、实验指标需要数小时
- 撰写文献综述需要反复整理和格式化

**研究过程难以持续记录**
- 研究者往往在多次会话间丢失上下文
- 之前找到的论文和笔记难以跨会话复用
- 研究计划和反思过程没有结构化记录

### 1.2 为什么需要 AI Research Agent

传统的论文检索工具（如 Connected Papers、Elicit、Semantic Scholar Reader）提供的是被动查询能力。AI Research Agent 的核心价值在于：

1. **自主规划**：根据研究主题自动制定检索策略，生成多组搜索关键词
2. **闭环执行**：完成"计划 → 搜索 → 过滤 → 阅读 → 总结 → 对比 → 反思 → 报告"的完整闭环
3. **自适应调整**：反思已有结果是否充分，动态生成新搜索方向
4. **知识积累**：通过记忆系统跨会话复用研究成果

### 1.3 LangGraph 状态机的适用性

LangGraph 的 `StateGraph` 天然适合本项目的以下特性：

- **有状态流转**：研究流程需要在 planner → search → filter → read → summarize → compare → reflect → report 间流转，每个节点读写共享状态
- **条件路由**：反思节点需要根据当前状态动态决定继续搜索还是生成报告，LangGraph 的 `add_conditional_edges` 直接支持
- **循环与终止**：搜索-反思循环是核心能力，StateGraph 原生支持有界循环
- **可观测性**：每个节点的状态变更可以被流式捕获，支持实时进度展示
- **可恢复性**：StateGraph 的 checkpoint 机制支持任务中断后恢复

### 1.4 项目价值

| 用户群体 | 价值 |
|---------|------|
| 研究生 | 快速了解新领域的论文分布和核心方法 |
| 科研人员 | 系统化文献调研，减少重复劳动 |
| 论文写作 | 自动生成结构化对比表和综述框架 |
| 方向探索 | 通过反思循环发现研究空白 |
| 团队协作 | 通过记忆系统积累团队知识库 |

---

## 2. 项目目标

### 2.1 业务目标

| 编号 | 目标 | 衡量指标 |
|------|------|---------|
| B1 | 自动完成指定主题的论文调研 | 从输入 query 到输出报告全流程自动化 |
| B2 | 输出结构化研究报告 | 报告包含引言、论文总结、对比分析、结论、参考文献 |
| B3 | 支持多轮搜索和反思 | 最多执行 10 次搜索迭代，LLM 自主决策是否继续 |
| B4 | 提高论文筛选效率 | 语义相似度 + 引用次数混合排序，过滤低相关论文 |
| B5 | 降低人工整理文献成本 | 自动生成单篇摘要和多篇对比分析 |
| B6 | 跨会话知识复用 | 通过记忆系统检索历史研究结果 |
| B7 | 支持多数据源免费搜索 | 整合 5 个免费数据源，无需付费即可使用核心功能 |

### 2.2 技术目标

| 编号 | 目标 | 实现方式 |
|------|------|---------|
| T1 | LangGraph 状态机工作流 | `workflows/graph.py` 中的 `StateGraph` |
| T2 | 统一研究状态管理 | `state/models.py` 中的 `ResearchState` TypedDict |
| T3 | 代理和工具抽象 | `agents/base.py` 的 `BaseAgent`，`tools/base.py` 的 `BaseTool` |
| T4 | Milvus 长期论文记忆 | `memory/long_term.py` 中的 `LongTermMemory` |
| T5 | CLI 交互与流式输出 | Typer + Rich，`main.py` 中的 CLI 命令 |
| T6 | 多模型 Provider 支持 | `utils/config.py` 中的 `LLMConfig`，支持 openai/anthropic/deepseek |
| T7 | 免费与付费数据源 | `tools/search.py` + `tools/free_sources.py` |
| T8 | 嵌入模型本地缓存 | sentence-transformers + HuggingFace 镜像下载 |
| T9 | 代码质量保障 | pytest + ruff + black + mypy |
| T10 | Web API 扩展 | `api/main.py` 中的 FastAPI + WebSocket |

### 2.3 AI 能力目标

| 编号 | 能力 | 节点 |
|------|------|------|
| A1 | 自动生成研究计划 | `planner_node` |
| A2 | 自动扩展搜索关键词 | `query_expansion_node` + `QueryExpansionTool` |
| A3 | 自动判断论文相关性 | `filter_node` + 语义相似度排序 |
| A4 | 自动摘要论文 | `summarize_node` + `SummarizePaperTool` |
| A5 | 自动比较论文 | `compare_node` + `ComparePapersTool` |
| A6 | 自动反思搜索充分性 | `reflection_node` + LLM 决策 |
| A7 | 自动生成 Markdown 报告 | `report_node` + `ResearchReport.to_markdown()` |
| A8 | 自动去重论文 | `utils/deduplication.py` 三层去重 |
| A9 | 智能数据源选择 | `free_sources.py` 的 `SourceSelector` |
| A10 | 领域自动识别 | `free_sources.py` 的 `DomainClassifier` |

---

## 3. 用户角色

### 3.1 普通研究用户

| 属性 | 说明 |
|------|------|
| **职责** | 输入研究主题，查看研究过程和结果 |
| **可操作功能** | `find-agent research "query"`、`--stream` 流式输出、`-o` 导出报告 |
| **权限边界** | 只能使用默认配置，不能修改数据源和模型 |
| **典型场景** | 研究生快速调研一个新方向的论文 |

### 3.2 高级研究用户

| 属性 | 说明 |
|------|------|
| **职责** | 定制化研究流程，调整搜索策略 |
| **可操作功能** | 配置数据源（`source` 参数）、配置模型 Provider、调整 `-n` 搜索数量、`find-agent stats` 查看统计 |
| **权限边界** | 可修改 Agent 行为配置，不可修改系统核心逻辑 |
| **典型场景** | 资深研究员需要特定领域的深度调研 |

### 3.3 系统开发者

| 属性 | 说明 |
|------|------|
| **职责** | 开发新功能、修复 Bug、扩展系统 |
| **可操作功能** | 添加新工具（继承 `BaseTool`）、添加新 Agent（继承 `BaseAgent`）、修改 LangGraph 工作流、扩展数据源、编写测试 |
| **权限边界** | 可修改所有代码文件，需遵守 `AGENTS.md` 中的开发规范 |
| **典型场景** | 为系统添加 DBLP 数据源支持 |

### 3.4 系统维护者

| 属性 | 说明 |
|------|------|
| **职责** | 管理环境配置、维护模型缓存、排查问题 |
| **可操作功能** | 管理环境变量、`find-agent download-model` 下载模型、`find-agent clear` 清理记忆、查看 `./data/logs/` 日志 |
| **权限边界** | 只修改配置和运维相关文件 |
| **典型场景** | 部署和运维 Find-Agent 服务 |

### 3.5 ResearchAgent（系统主代理）

| 属性 | 说明 |
|------|------|
| **职责** | 协调 planner、search、filter、read、summarize、compare、reflect、report 等节点 |
| **实现位置** | `agents/researcher.py` 中的 `ResearchAgent` |
| **核心方法** | `research()`、`astream_research()` |
| **状态管理** | 通过 `ResearchState` 维护完整研究状态 |
| **依赖** | `MemorySystem`、`create_research_graph()` |

### 3.6 外部数据源服务

| 数据源 | 类型 | 是否免费 | API Key | 主要用途 |
|--------|------|---------|---------|---------|
| Arxiv | 付费（免费使用） | 是 | 不需要 | CS、Physics、Math |
| Semantic Scholar | 付费（有限免费） | 有限 | 可选 | 全学科 |
| OpenAlex | 免费 | 是 | 可选（提高限流） | 全学科，2.5亿论文 |
| PubMed | 免费 | 是 | 可选（提高限流） | 生物医学 |
| Crossref | 免费 | 是 | 可选（提高限流） | DOI 元数据，1.4亿 |
| CORE | 免费 | 需要 Key | 必填 | 开放获取，3000万 |
| DataCite | 免费 | 是 | 不需要 | 学术数据索引 |

### 3.7 LLM Provider

| Provider | 默认模型 | base_url 支持 | 扩展思考支持 |
|----------|---------|--------------|-------------|
| DeepSeek | deepseek-v4-flash | https://api.deepseek.com | 否 |
| OpenAI | gpt-4o | 支持 | 否 |
| Anthropic | claude-sonnet-4-20250514 | **不支持** | 是（SHOW_THINKING=1） |

---

## 4. 功能模块

### 4.1 CLI 命令模块

- **主要文件**：`main.py`
- **核心类**：`typer.Typer` 应用 `app`
- **输入**：命令行参数
- **输出**：终端富文本输出、Markdown 报告文件
- **核心命令**：`research`、`download-model`、`stats`、`clear`、`web`、`version`
- **依赖**：`agents.researcher.ResearchAgent`、`memory.retrieval.MemorySystem`、`utils.config.config`
- **扩展点**：可添加 `export`（导出 BibTeX）、`compare`（手动对比指定论文）等命令

### 4.2 ResearchAgent 主代理模块

- **主要文件**：`agents/researcher.py`、`agents/base.py`
- **核心类**：`ResearchAgent(BaseAgent)`
- **输入**：`query`、`domain`、`max_papers`
- **输出**：研究结果字典（含 report、papers、iterations、duration）
- **核心方法**：`run()`、`astream()`、`research()`、`astream_research()`
- **依赖**：`MemorySystem`、`PlannerAgent`、`create_research_graph()`
- **扩展点**：可继承 `BaseAgent` 添加 `ComparisonAgent`、`ReportAgent` 等专职代理

### 4.3 LangGraph 工作流模块

- **主要文件**：`workflows/graph.py`
- **核心函数**：`create_research_graph()` → `StateGraph` 编译图
- **输入**：`ResearchState` 初始状态
- **输出**：编译后的状态图
- **节点列表**：`planner`、`query_expansion`、`search`、`filter`、`read`、`summarize`、`compare`、`reflect`、`report`
- **依赖**：`workflows/nodes.py`、`workflows/edges.py`
- **扩展点**：可添加 `evaluation`（评估论文质量）、`citation_analysis`（引用分析）等节点

### 4.4 状态管理模块

- **主要文件**：`state/models.py`
- **核心类**：`ResearchState(TypedDict)`、`ResearchTask(BaseModel)`、`InputState`、`OutputState`
- **输入**：用户查询参数
- **输出**：统一的 `ResearchState` 字典
- **核心字段**：`task`、`plan`、`messages`、`found_papers`、`selected_papers`、`processed_papers`、`iterations`、`next_action`、`final_report`
- **依赖**：`models.schemas` 中的 `Paper`、`PaperSummary`、`ReflectionResult`、`ResearchPlan`
- **扩展点**：可添加 `quality_scores`、`citation_graph` 等字段

### 4.5 论文搜索模块

- **主要文件**：`tools/search.py`
- **核心类**：`ArxivSearchTool`、`SemanticScholarSearchTool`、`CombinedSearchTool`
- **输入**：`SearchPapersInput`（query、max_results、source、year_range）
- **输出**：`list[Paper]`
- **核心逻辑**：`CombinedSearchTool.run()` 根据 `source` 参数并行调用多个数据源
- **依赖**：`arxiv` 库、`aiohttp`、`tools/free_sources.py`
- **扩展点**：可添加 `DBLPSearchTool`、`GoogleScholarTool` 等

### 4.6 免费数据源模块

- **主要文件**：`tools/free_sources.py`
- **核心类**：`OpenAlexSearchTool`、`PubmedSearchTool`、`CrossrefSearchTool`、`CoreSearchTool`、`DataCiteSearchTool`、`ParallelSearchCoordinator`、`DomainClassifier`、`SourceSelector`、`ResultFilter`、`ResultSummarizer`
- **输入**：`SearchPapersInput`
- **输出**：`list[Paper]` 或 `ParallelSearchResult`
- **核心逻辑**：领域识别 → 数据源选择 → 并行搜索 → 去重 → 评分筛选 → 结果总结
- **依赖**：`aiohttp`、`tools/search.py` 的 `CombinedSearchTool._deduplicate_papers()`
- **扩展点**：可添加更多免费数据源、增强领域分类器

### 4.7 论文过滤模块

- **主要文件**：`workflows/nodes.py`（`filter_node`）
- **核心函数**：`filter_node(state: ResearchState) → dict`
- **输入**：`state["found_papers"]`、`state["memory_system"]`
- **输出**：`selected_papers`（排序后的论文列表）、`iterations`（递增）
- **核心逻辑**：语义相似度 + 引用次数混合排序，可配置权重
- **依赖**：`utils/similarity.py` 的 `rank_papers_by_relevance()`、`normalize_citation()`
- **扩展点**：可添加期刊评级过滤、年份过滤、作者 H-index 过滤

### 4.8 论文去重模块

- **主要文件**：`utils/deduplication.py`
- **核心类**：`PaperDeduplicator`
- **输入**：`list[Paper]`、`fuzzy_threshold`
- **输出**：`(list[Paper], dict[str, Any])`（去重后列表 + 统计信息）
- **核心逻辑**：三层去重策略（精确 ID → 签名 → 模糊标题）
- **依赖**：`hashlib`、`difflib.SequenceMatcher`
- **扩展点**：可添加 DOI 去重、摘要相似度去重

### 4.9 论文阅读模块

- **主要文件**：`workflows/nodes.py`（`read_node`）、`tools/reading.py`、`tools/pdf_download.py`、`tools/pdf_parse.py`
- **核心函数**：`read_node(state: ResearchState) → dict`
- **输入**：`state["selected_papers"]`
- **输出**：`processed_papers`（`dict[str, PaperSummary]`）
- **核心逻辑**：遍历未处理论文，创建基础 Summary，可选下载和解析 PDF 全文
- **依赖**：`models.schemas.PaperSummary`、`tools/pdf_download.py`、`tools/pdf_parse.py`
- **扩展点**：可增强 PDF 正文解析、图表提取、公式识别

### 4.10 论文摘要模块

- **主要文件**：`workflows/nodes.py`（`summarize_node`）、`tools/summarization.py`
- **核心类**：`SummarizePaperTool`
- **输入**：`SummarizePaperInput`（paper_id、title、abstract、authors）
- **输出**：`PaperSummary`（含 key_contributions、methodology、results、limitations）
- **核心逻辑**：使用 LLM 对论文全文或摘要进行结构化总结
- **依赖**：LLM Provider、`prompts/researcher.py`
- **扩展点**：可添加多语言摘要、关键引用提取

### 4.11 论文对比模块

- **主要文件**：`workflows/nodes.py`（`compare_node`）、`tools/comparison.py`
- **核心类**：`ComparePapersTool`
- **输入**：`ComparePapersInput`（paper_ids、papers、summaries）
- **输出**：`PaperComparison`（含 comparison_summary、similarities、differences、ranking）
- **核心逻辑**：使用 LLM 对多篇论文进行横向对比
- **依赖**：LLM Provider、`models.schemas.PaperComparison`
- **扩展点**：可添加方法对比表、数据集对比、实验指标对比

### 4.12 反思与补充搜索模块

- **主要文件**：`workflows/nodes.py`（`reflection_node`）、`workflows/edges.py`
- **核心函数**：`reflection_node(state: ResearchState) → dict`
- **输入**：当前研究状态（iterations、found_papers、processed_papers、used_queries）
- **输出**：`ReflectionResult`（sufficient、next_query、papers_per_search）
- **核心逻辑**：LLM 评估当前进度，输出 JSON 决策，三层防护（LLM 决策 / 空搜索计数 / 硬性上限）
- **依赖**：`prompts/reflection.py` 的 `REFLECTION_PROMPT`
- **扩展点**：可添加基于引用网络的反思、基于覆盖率的反思

### 4.13 报告生成模块

- **主要文件**：`workflows/nodes.py`（`report_node`）、`models/schemas.py`
- **核心类**：`ResearchReport`
- **输入**：`selected_papers`、`processed_papers`、`comparison_results`
- **输出**：Markdown 格式研究报告
- **核心逻辑**：构建 `ResearchReport` 对象，调用 `to_markdown()` 生成报告
- **依赖**：`models.schemas.PaperSummary`、`PaperComparison`
- **扩展点**：可添加 LaTeX 输出、BibTeX 生成、PPT 生成

### 4.14 记忆系统模块

- **主要文件**：`memory/retrieval.py`、`memory/short_term.py`、`memory/long_term.py`、`memory/episodic.py`
- **核心类**：`MemorySystem`、`ShortTermMemory`、`LongTermMemory`、`EpisodicMemory`
- **输入**：查询文本、论文内容、任务信息
- **输出**：检索结果、存储确认
- **核心逻辑**：整合三层记忆，提供统一的检索和存储接口
- **依赖**：`sentence-transformers`、`pymilvus`、`aiofiles`
- **扩展点**：可添加工作记忆、程序记忆

### 4.15 嵌入模型管理模块

- **主要文件**：`main.py`（`download-model` 命令）、`memory/retrieval.py`（`embedding_model` 属性）
- **核心功能**：下载、缓存、加载 BAAI/bge-base-en-v1.5 嵌入模型
- **输入**：模型名称、HF 镜像地址
- **输出**：本地缓存路径
- **核心逻辑**：检查本地缓存 → 从 HuggingFace 下载 → 验证
- **依赖**：`sentence-transformers`、`SENTENCE_TRANSFORMERS_HOME` 环境变量
- **扩展点**：可添加模型版本管理、多模型切换

### 4.16 向量数据库模块

- **主要文件**：`memory/long_term.py`
- **核心类**：`LongTermMemory`
- **输入**：论文内容、嵌入向量
- **输出**：检索结果
- **核心逻辑**：Milvus 本地文件存储，HNSW 索引，COSINE 相似度
- **依赖**：`pymilvus`、`MilvusClient`
- **扩展点**：可切换到 Milvus Cloud、添加多 Collection

### 4.17 配置管理模块

- **主要文件**：`utils/config.py`
- **核心类**：`Config`（单例）、`LLMConfig`、`MilvusConfig`、`EmbeddingConfig`、`APIConfig`、`AgentConfig`、`LoggingConfig`
- **输入**：环境变量
- **输出**：统一配置对象 `config`
- **核心逻辑**：基于 pydantic-settings 的环境变量解析，单例模式
- **依赖**：`pydantic-settings`
- **扩展点**：可添加 YAML 配置文件支持、配置热重载

### 4.18 日志模块

- **主要文件**：`utils/logger.py`、`utils/thinking.py`
- **核心功能**：loguru 日志初始化、思考过程展示
- **输入**：日志消息
- **输出**：控制台输出 + 文件日志
- **核心逻辑**：自动轮转（100 MB）、保留 30 天、`SHOW_THINKING=1` 开启思考展示
- **依赖**：`loguru`
- **扩展点**：可添加结构化日志、日志远程收集

### 4.19 测试与代码质量模块

- **主要文件**：`tests/` 目录
- **核心工具**：pytest、ruff、black、mypy
- **测试文件**：`test_imports.py`、`test_deduplication.py`、`test_query_expansion.py`
- **配置**：`pyproject.toml` 中的 `[tool.ruff]`、`[tool.black]`、`[tool.mypy]`、`[tool.pytest.ini_options]`
- **扩展点**：可添加集成测试、端到端测试、性能测试

### 4.20 Bug 修复记录模块

- **主要文件**：`docs/bug_fix_log.md`
- **核心功能**：记录每次 Bug 修复的根因、修复前后代码、修复方式
- **格式要求**：遵循 `AGENTS.md` 中定义的标准格式
- **依赖**：无
- **扩展点**：可自动化 Bug 修复记录生成

---

## 5. 页面设计

### 5.1 当前 CLI 交互设计

#### 5.1.1 研究任务启动命令

```bash
# 基础用法
find-agent research "Personalized Federated Learning"

# 完整参数
find-agent research "Federated Learning" -n 30 -o report.md --stream -d "Computer Science"
```

**参数说明**：

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `query` | str | 是 | - | 研究主题 |
| `-n` / `--max-papers` | int | 否 | 20 | 目标论文数量 |
| `-o` / `--output` | str | 否 | None | 报告输出路径 |
| `-d` / `--domain` | str | 否 | None | 研究领域 |
| `-s` / `--stream` | bool | 否 | False | 开启流式输出 |

#### 5.1.2 流式输出展示（`--stream`）

```
┌──────────────────────────────────────────────────┐
│ Find-Agent                                        │
│ 研究查询: Federated Learning                      │
└──────────────────────────────────────────────────┘

→ planner...
  [规划] 分析查询: Federated Learning, 识别核心概念...

→ query_expansion...
  已生成 6 个扩展搜索词, 策略: comprehensive

→ search...
  搜索完成，找到 15 篇新论文

→ filter...
  已选择 12 篇论文进行深入分析

→ read...
  📚 准备读取论文详情
  ┌─────────────────────────────────────────────────────┐
  │ 待读取论文 (5 篇)                                     │
  ├─────┬──────────────────────────┬──────┬──────┬──────┤
  │ #   │ 标题                      │ 年份  │ 来源  │ 评级  │
  ├─────┼──────────────────────────┼──────┼──────┼──────┤
  │ 1   │ Personalized FL Survey   │ 2024 │ arxiv│ Q1   │
  │ 2   │ FedAvg with Adaptation   │ 2023 │ s2   │ Q2   │
  │ ... │ ...                      │ ...  │ ...  │ ...  │
  └─────┴──────────────────────────┴──────┴──────┴──────┘

→ summarize...
  ✓ 完成: Personalized FL Survey...
  ✓ 完成: FedAvg with Adaptation...

→ compare...
  已完成 5 篇论文的对比分析

→ reflect...
  [反思] 继续搜索, 生成新查询词: "federated learning privacy"

→ search (iteration 2)...
  搜索完成，找到 8 篇新论文

→ ... (重复 filter → read → summarize → compare → reflect)

→ reflect...
  [反思] 信息充足，生成报告
  ✓ 已完成 3 轮搜索迭代

→ report...
  研究报告生成完成！

┌──────────────────────────────────────────────────┐
│ ✓ 研究完成!                                       │
│   - 找到论文: 28 篇                                │
│   - 处理论文: 15 篇                                │
│   - 迭代次数: 3                                    │
│   - 耗时: 145.3秒                                  │
│ 报告已保存到: report.md                            │
└──────────────────────────────────────────────────┘
```

#### 5.1.3 模型管理命令

```bash
# 下载默认嵌入模型
find-agent download-model

# 使用 HF 镜像下载（国内网络）
find-agent download-model --hf-endpoint https://hf-mirror.com

# 指定模型名称
find-agent download-model -m BAAI/bge-base-en-v1.5

# 仅查看缓存路径
find-agent download-model --show-path

# 强制重新下载
find-agent download-model --force
```

**输出示例**：
```
┌──────────────────────────────────────┐
│ Find-Agent                            │
│ 模型: BAAI/bge-base-en-v1.5          │
└──────────────────────────────────────┘
✓ 模型已存在 (408.0 MB)
是否重新下载? [y/N]:
```

#### 5.1.4 记忆管理命令

```bash
# 查看统计
find-agent stats

# 清除记忆
find-agent clear
```

**stats 输出示例**：
```
┌──────────────────────────────────────┐
│ Find-Agent 统计                       │
└──────────────────────────────────────┘

记忆系统:
  短期消息: 0
  长期记忆: 42 条
  情景记忆: 3 条
  总耗时: 425.6秒
```

#### 5.1.5 Web 服务启动命令

```bash
# 启动 Web 服务
find-agent web

# 自定义端口和自动重载
find-agent web --port 3000 --reload
```

#### 5.1.6 错误提示设计

| 错误场景 | 用户提示文案 | 退出码 |
|---------|------------|--------|
| 缺少 API Key | `Error: LLM API key not found. Set LLM_API_KEY or DEEPSEEK_API_KEY environment variable.` | 1 |
| Provider 配置错误 | `Error: Unknown LLM provider: xxx. Supported: openai, anthropic, deepseek` | 1 |
| 模型下载失败 | `✗ 下载失败: Connection timeout` | 1 |
| 数据源请求失败 | `⚠ Search error: OpenAlex timeout, continuing with other sources` | 不退出 |
| Milvus 初始化失败 | `Error: Failed to initialize Milvus: connection refused` | 1 |
| LLM 返回异常 | `✗ 研究失败: API rate limit exceeded` | 1 |
| PDF 下载失败 | `⚠ PDF download failed for paper xxx: 404 Not Found` | 不退出 |
| 报告写入失败 | `Error: Cannot write to path: /readonly/report.md: Permission denied` | 1 |
| 任务不存在 | `Error: 任务 xxx 不存在 (HTTP 404)` | - |

### 5.2 未来 Web 控制台页面设计

#### 5.2.1 研究任务创建页

- **页面用途**：创建新的研究任务
- **核心组件**：
  - 研究主题输入框（必填）
  - 论文数量滑块（1-100，默认 20）
  - 数据源多选（OpenAlex、PubMed、Arxiv、Semantic Scholar 等）
  - 模型 Provider 下拉框
  - 高级选项折叠面板（PDF 下载、期刊评级、查询扩展）
- **用户操作流程**：输入主题 → 配置参数 → 点击"开始研究" → 跳转监控页
- **后端对应能力**：`POST /api/v1/research` + `WebSocket /api/v1/ws/research/{task_id}`

#### 5.2.2 研究过程监控页

- **页面用途**：实时展示研究任务执行进度
- **核心组件**：
  - LangGraph 节点进度条（planner → search → filter → read → summarize → compare → reflect）
  - 当前搜索迭代次数 / 最大次数
  - 实时日志面板
  - LLM 思考过程展示（`SHOW_THINKING`）
- **用户操作流程**：查看进度 → 查看实时论文列表 → 可选取消任务
- **后端对应能力**：`WebSocket` 推送 `progress`、`thinking`、`papers` 消息

#### 5.2.3 论文候选列表页

- **页面用途**：展示搜索到的论文列表
- **核心组件**：
  - 可排序表格（标题、作者、年份、数据源、引用数、相关性评分）
  - 过滤器（年份范围、最低引用数、数据源）
  - 论文详情弹窗
- **展示字段**：标题、作者、年份、数据源、DOI / Arxiv ID、摘要、相关性评分、是否重复
- **后端对应能力**：从 `ResearchState.found_papers` 提取

#### 5.2.4 论文详情页

- **页面用途**：展示单篇论文详细信息
- **核心组件**：
  - 元信息卡片（标题、作者、年份、期刊、引用数）
  - 摘要展示
  - PDF 链接
  - Agent 总结（来自 `PaperSummary`）
  - 创新点、局限性、可引用内容
- **后端对应能力**：从 `ResearchState.processed_papers` 提取

#### 5.2.5 对比分析页

- **页面用途**：展示多论文对比结果
- **核心组件**：
  - 对比表格（方法、数据集、实验指标、创新点、局限性）
  - 差异高亮
  - 排名展示
- **后端对应能力**：从 `ResearchState.comparison_results` 提取

#### 5.2.6 报告预览页

- **页面用途**：预览和导出研究报告
- **核心组件**：
  - Markdown 实时预览（使用 markdown-it 或 similar）
  - 导出按钮（report.md、PDF）
  - 历史报告列表
- **后端对应能力**：从 `ResearchState.final_report` 提取

#### 5.2.7 记忆管理页

- **页面用途**：查看和管理记忆系统
- **核心组件**：
  - 短期记忆（当前会话消息列表）
  - 长期记忆（Milvus 论文向量列表，支持搜索）
  - 情景记忆（任务历史时间线）
  - 清理按钮
- **后端对应能力**：`MemorySystem.get_statistics()`、`MemorySystem.clear_all()`

#### 5.2.8 配置管理页

- **页面用途**：管理系统配置
- **核心组件**：
  - LLM Provider 配置（Provider、模型、API Key 状态）
  - 嵌入模型配置
  - 数据源 API Key 配置
  - PDF 下载配置
  - 日志配置
- **后端对应能力**：`utils/config.py` 的 `Config` 单例

---

## 6. 业务流程

### 6.1 完整研究任务流程

```
用户输入 query
    │
    ▼
┌─────────────┐
│   Planner   │ ← LLM 分析 query，生成 ResearchPlan
└──────┬──────┘
       │
       ▼
┌──────────────────┐
│ Query Expansion  │ ← LLM 生成 6 个扩展搜索词
└──────┬───────────┘
       │
       ▼
┌──────────┐
│  Search  │ ← CombinedSearchTool 并行搜索 5 个免费数据源
└──────┬───┘
       │
       ▼
┌──────────┐
│  Filter  │ ← 语义相似度 + 引用次数混合排序，递增 iterations
└──────┬───┘
       │
       ├─────────────────┐
       │ continue        │ proceed
       ▼                 ▼
┌──────────┐        ┌──────────┐
│  Search  │        │   Read   │
└──────────┘        └──────┬───┘
                           │
                           ├──────────────┐
                           │ summarize    │ compare
                           ▼              ▼
                    ┌───────────┐   ┌──────────┐
                    │ Summarize │   │ Compare  │
                    └─────┬─────┘   └────┬─────┘
                          │              │
                          ├──────┬───────┘
                          │      │
                          ▼      ▼
                    ┌──────────┐
                    │ Reflect  │ ← LLM 评估是否继续搜索
                    └────┬─────┘
                         │
                         ├───────────┬───────────┐
                         │ search    │ compare   │ report
                         ▼           ▼           ▼
                    ┌──────────┐ ┌──────────┐ ┌──────────┐
                    │  Search  │ │ Compare  │ │  Report  │
                    └──────────┘ └──────────┘ └────┬─────┘
                                                    │
                                                    ▼
                                                  ┌─────┐
                                                  │ END │
                                                  └─────┘
```

### 6.2 固定搜索次数流程

```
初始化: iterations = 0, empty_search_count = 0

循环:
  1. search_node 执行搜索
  2. filter_node 过滤并递增 iterations
  3. 检查终止条件:
     - iterations >= MAX_SEARCH_ITERATIONS (10) → 强制停止
     - empty_search_count >= MAX_EMPTY_SEARCHES (3) → 强制停止
     - LLM reflect 决策 sufficient=True → 停止
  4. reflection_node 生成新搜索词
  5. 回到步骤 1

停止后进入 report_node 生成报告
```

### 6.3 论文去重流程

```
输入: list[Paper]

第一层: 精确 ID 去重
  ├─ 遍历论文，用 paper.id 去重
  ├─ 保留首次出现的论文
  └─ 统计: exact_id 去重数

第二层: 签名去重
  ├─ 计算签名: MD5(normalize_title + sorted_authors[:2] + year)
  ├─ 用签名去重
  └─ 统计: signature 去重数

第三层: 模糊标题去重
  ├─ 计算标题哈希: MD5(normalize_title)
  ├─ 对已见论文做 SequenceMatcher 相似度比较
  ├─ 阈值: 0.9
  ├─ 保留引用数更高的论文
  └─ 统计: fuzzy_title 去重数

输出: (去重后 list[Paper], 统计 dict)
```

### 6.4 记忆写入流程

```
研究任务完成后:

1. 长期记忆写入
   ├─ 遍历 selected_papers
   ├─ 获取每个 paper 的 PaperSummary
   ├─ 调用 MemorySystem.store_paper(paper_id, summary, metadata)
   ├─ 生成嵌入向量 (BAAI/bge-base-en-v1.5)
   └─ 存入 Milvus Collection (research_papers)

2. 情景记忆写入
   ├─ 记录 task、actions、results、papers_accessed、duration
   ├─ 生成唯一 episode_id (UUID)
   ├─ 持久化到 ./data/episodic/YYYY-MM-DD/<id>.json
   └─ 保留在内存中供快速检索

3. 短期记忆
   ├─ 当前会话的 messages 已由 LangGraph add_messages 自动维护
   └─ 不需要额外写入
```

### 6.5 CLI 流式输出流程

```
用户开启 --stream
    │
    ▼
ResearchAgent.astream_research()
    │
    ▼
graph.astream(initial_state)
    │
    ├─ event: {node_name: node_state}
    │   ├─ 如果 node_name == "__end__" → final_state = node_state
    │   ├─ 提取 current_thinking → yield {stage: "thinking", thinking, node}
    │   ├─ 如果 node_name in (search, filter, read, ...) → yield {stage: node_name, state}
    │   └─ 如果 node_name in (read, summarize) → yield papers 预览
    │
    ▼
CLI 收到 update
    ├─ stage == "complete" → 保存报告，显示统计
    ├─ stage == "thinking" → 显示思考过程
    └─ 其他 → 显示进度: "→ {stage}..."
```

### 6.6 模型下载流程

```
find-agent download-model
    │
    ├─ 检查本地缓存: ~/.cache/sentence_transformers/<model_id>/
    │   ├─ 存在 → 显示大小，询问是否重新下载
    │   └─ 不存在 → 开始下载
    │
    ├─ 设置 HF_ENDPOINT (如果指定了 --hf-endpoint)
    │
    ├─ SentenceTransformer(model, cache_folder=SENTENCE_TRANSFORMERS_HOME)
    │   └─ 自动从 HuggingFace 下载到缓存目录
    │
    └─ 完成后显示模型信息
```

### 6.7 Bug 修复流程

```
1. 复现问题
   ├─ 运行相关测试确认失败
   └─ 记录错误信息和堆栈

2. 定位根因
   ├─ 阅读相关代码
   ├─ 使用 loguru 日志分析
   └─ 确定根因（一句话描述）

3. 修改代码
   ├─ 遵循项目代码风格（line-length=100, black 格式化）
   ├─ 遵循 AGENTS.md 中的常见陷阱
   └─ 确保 Pydantic BaseModel 使用 model.field 访问

4. 运行测试
   ├─ pytest（全部测试通过）
   ├─ ruff check .（无 lint 错误）
   ├─ black .（格式化后无差异）
   └─ mypy .（类型检查通过）

5. 更新 docs/bug_fix_log.md
   ├─ 记录 Bug 编号、原因、修复前后代码
   └─ 遵循标准格式
```

---

## 7. 接口设计

### 7.1 CLI 命令接口设计

#### find-agent research

```bash
find-agent research "query" -n 30 -o report.md --stream -d "Computer Science"
```

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `query` | str | 是 | - | 研究主题 |
| `-n` / `--max-papers` | int | 否 | 20 | 最大论文数 |
| `-o` / `--output` | str | 否 | None | 输出文件路径 |
| `-s` / `--stream` | bool | 否 | False | 流式输出 |
| `-d` / `--domain` | str | 否 | None | 研究领域 |

**输出结果**：终端富文本进度 + Markdown 报告文件（如果指定 `-o`）
**异常情况**：缺少 API Key → exit(1)、数据源全部失败 → 降级处理、LLM 异常 → exit(1)

#### find-agent download-model

```bash
find-agent download-model -m BAAI/bge-base-en-v1.5 --hf-endpoint https://hf-mirror.com --show-path
```

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `-m` / `--model` | str | 否 | all-MiniLM-L6-v2 | 模型名称 |
| `-f` / `--force` | bool | 否 | False | 强制重新下载 |
| `-p` / `--show-path` | bool | 否 | False | 仅显示缓存路径 |
| `-e` / `--hf-endpoint` | str | 否 | None | HuggingFace 镜像源 |

**输出结果**：模型缓存路径、下载状态
**异常情况**：网络超时 → 提示使用 HF 镜像、磁盘空间不足 → exit(1)

#### find-agent stats

```bash
find-agent stats
```

**输出结果**：记忆系统统计（短期消息数、长期记忆条数、情景记忆条数、总耗时）

#### find-agent clear

```bash
find-agent clear
```

**输出结果**：确认提示 → 清除所有记忆 → 显示成功

#### find-agent web

```bash
find-agent web --host 0.0.0.0 --port 8000 --reload
```

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `-H` / `--host` | str | 否 | 0.0.0.0 | 监听地址 |
| `-p` / `--port` | int | 否 | 8000 | 监听端口 |
| `-r` / `--reload` | bool | 否 | False | 自动重载 |

#### find-agent version

```bash
find-agent version
```

**输出结果**：`Find-Agent v0.1.0`

### 7.2 Python 内部接口设计

#### ResearchAgent.run()

```python
# agents/researcher.py
async def run(
    self,
    query: str,
    domain: str | None = None,
    max_papers: int = 20,
    date_range: tuple[str, str] | None = None,
) -> dict[str, Any]:
```

- **输入**：研究查询、领域、最大论文数、日期范围
- **输出**：`{"query", "report", "papers", "papers_found", "papers_processed", "iterations", "duration", "success"}`
- **异步要求**：async
- **调用方**：CLI `research` 命令、Web API
- **被调用方**：`research()` → `graph.ainvoke()`
- **注意事项**：内部调用 `research()` 方法，不直接使用

#### ResearchAgent.astream_research()

```python
# agents/researcher.py
async def astream_research(
    self,
    query: str,
    domain: str | None = None,
    max_papers: int = 20,
):
```

- **输入**：研究查询、领域、最大论文数
- **输出**：`AsyncGenerator[dict]`，每次 yield `{"stage": ..., "state": ..., "thinking": ...}`
- **异步要求**：async generator
- **调用方**：CLI `--stream` 模式、WebSocket handler
- **被调用方**：`graph.astream()`
- **注意事项**：流式模式下最终结果通过 `yield {"stage": "complete", "report": ..., "papers": ...}` 返回

#### BaseAgent.run()

```python
# agents/base.py
@abstractmethod
async def run(self, *args: Any, **kwargs: Any) -> Any:
```

- **输入**：任意参数
- **输出**：任意结果
- **异步要求**：async
- **调用方**：子类实现
- **注意事项**：所有 Agent 子类必须实现此方法

#### BaseTool.run()

```python
# tools/base.py
@classmethod
@abstractmethod
async def run(cls, input: BaseModel) -> Any:
```

- **输入**：Pydantic BaseModel 输入类
- **输出**：任意结果
- **异步要求**：async classmethod
- **调用方**：工作流节点、其他工具
- **注意事项**：必须定义 `args_schema`，输入必须使用独立的 `InputClass`

#### CombinedSearchTool.run()

```python
# tools/search.py
@classmethod
async def run(cls, input: SearchPapersInput) -> list[Paper]:
```

- **输入**：`SearchPapersInput`（query、max_results、source、year_range）
- **输出**：去重后的 `list[Paper]`
- **异步要求**：async classmethod
- **调用方**：`search_node`
- **注意事项**：`source="all_free"` 时并行调用 5 个免费数据源

#### MemorySystem 接口

```python
# memory/retrieval.py
class MemorySystem:
    def embed(self, text: str) -> list[float]                         # 生成嵌入
    async def retrieve_relevant(self, query, n_results=5) -> dict     # 检索相关记忆
    async def store_paper(self, paper_id, content, metadata) -> None  # 存储论文
    async def store_episode(self, task, actions, results, ...) -> None # 存储情景
    async def get_statistics(self) -> dict                            # 获取统计
    async def clear_all(self) -> None                                 # 清除所有
```

#### create_research_graph()

```python
# workflows/graph.py
def create_research_graph() -> StateGraph:
```

- **输入**：无
- **输出**：编译后的 `StateGraph`
- **异步要求**：同步函数
- **调用方**：`ResearchAgent.__init__()`

#### workflows/nodes.py 各节点函数

```python
async def planner_node(state: ResearchState) -> dict[str, Any]
async def query_expansion_node(state: ResearchState) -> dict[str, Any]
async def search_node(state: ResearchState) -> dict[str, Any]
async def filter_node(state: ResearchState) -> dict[str, Any]
async def read_node(state: ResearchState) -> dict[str, Any]
async def summarize_node(state: ResearchState) -> dict[str, Any]
async def compare_node(state: ResearchState) -> dict[str, Any]
async def reflection_node(state: ResearchState) -> dict[str, Any]
async def report_node(state: ResearchState) -> dict[str, Any]
```

- **输入**：`ResearchState`
- **输出**：`dict[str, Any]`（状态更新字典）
- **异步要求**：async
- **注意事项**：返回的字典会合并到 `ResearchState` 中

#### workflows/edges.py 条件路由函数

```python
def should_search_more(state: ResearchState) -> Literal["continue", "proceed"]
def should_compare(state: ResearchState) -> Literal["summarize", "compare"]
def should_reflect(state: ResearchState) -> Literal["reflect", "continue"]
def should_continue(state: ResearchState) -> Literal["search", "compare", "report"]
```

- **输入**：`ResearchState`
- **输出**：路由决策字符串
- **异步要求**：同步函数
- **注意事项**：三层防护逻辑在 `should_search_more` 和 `should_continue` 中实现

### 7.3 未来 HTTP API 扩展设计

#### 创建研究任务

```
POST /api/v1/research
```

**请求参数**：
```json
{
  "query": "Federated Learning",
  "domain": "Computer Science",
  "max_papers": 20,
  "date_range": ["2020-01-01", "2026-12-31"]
}
```

**返回参数**：
```json
{
  "task_id": "uuid",
  "status": "processing",
  "message": "研究任务已创建，请通过 WebSocket 获取进度"
}
```

#### 查询任务状态

```
GET /api/v1/research/{task_id}
```

**返回参数**：
```json
{
  "task_id": "uuid",
  "status": "completed",
  "query": "Federated Learning",
  "created_at": "2026-06-21T10:00:00",
  "updated_at": "2026-06-21T10:05:00",
  "result": { "report": "...", "papers": [...] },
  "paper_count": 15
}
```

#### 获取流式任务事件

```
WebSocket /api/v1/ws/research/{task_id}
```

**客户端发送**：
```json
{"action": "start", "query": "Federated Learning", "max_papers": 20}
```

**服务端推送**：
```json
{"type": "progress", "data": {"stage": "search", "message": "搜索相关论文..."}}
{"type": "thinking", "data": {"thinking": "...", "node": "planner"}}
{"type": "papers", "data": {"papers": [...]}}
{"type": "complete", "data": {"report": "...", "papers": [...]}}
{"type": "error", "data": {"message": "..."}}
```

#### 查询历史会话

```
GET /api/v1/history?limit=50
```

**返回参数**：
```json
{
  "sessions": [
    {"id": "uuid", "query": "...", "status": "completed", "created_at": "...", "paper_count": 15}
  ],
  "total": 3
}
```

#### 查询会话详情

```
GET /api/v1/history/{session_id}
```

#### 删除会话

```
DELETE /api/v1/history/{session_id}
```

#### 清除记忆

```
DELETE /api/v1/memory
```

#### 健康检查

```
GET /health
```

**返回参数**：
```json
{"status": "ok", "service": "find-agent-api"}
```

---

## 8. 数据库设计

### 8.1 当前向量存储设计

#### Collection: `research_papers`

| 字段名 | 数据类型 | 维度/长度 | 是否主键 | 说明 |
|--------|---------|----------|---------|------|
| `id` | VARCHAR | 100 | 是 | 论文唯一标识（paper_id） |
| `embeddings` | FLOAT_VECTOR | 768 | 否 | 嵌入向量（BAAI/bge-base-en-v1.5） |
| `content` | VARCHAR | 65535 | 否 | 论文摘要或总结文本 |
| `timestamp` | DOUBLE | - | 否 | 存储时间戳 |

**索引配置**：
- 索引类型：HNSW
- 度量类型：COSINE
- 参数：`{"M": 16, "efConstruction": 256}`

**本地存储路径**：`./data/milvus.db`

**检索流程**：
1. 用户查询 → `MemorySystem.embed(query)` → 生成 768 维向量
2. `LongTermMemory.retrieve(query_embedding, n_results=5)` → Milvus 向量搜索
3. 返回 `[{id, content, distance, metadata}]`

#### 情景记忆存储

**存储路径**：`./data/episodic/YYYY-MM-DD/<episode_id>.json`

**数据格式**：
```json
{
  "id": "uuid",
  "timestamp": "2026-06-21T10:05:00",
  "task": "Federated Learning",
  "actions": [...],
  "results": {"papers_found": 28, "papers_processed": 15, "iterations": 3},
  "papers_accessed": ["paper_id_1", "paper_id_2", ...],
  "duration_seconds": 145.3
}
```

#### Web API SQLite 存储

**存储路径**：`./data/sessions.db`

**表结构**：
```sql
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    query TEXT NOT NULL,
    status TEXT DEFAULT 'processing',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    result_json TEXT,
    paper_count INTEGER DEFAULT 0,
    domain TEXT,
    max_papers INTEGER DEFAULT 20
);
```

### 8.2 文件存储设计

| 目录/文件 | 用途 | 说明 |
|----------|------|------|
| `./data/logs/` | 日志文件 | loguru 自动轮转，100 MB/文件，保留 30 天 |
| `./data/pdfs/` | PDF 下载目录 | `AGENT_ENABLE_PDF_DOWNLOAD=true` 时启用 |
| `./data/milvus.db` | Milvus 向量数据库 | 本地文件存储 |
| `./data/episodic/` | 情景记忆 | 按日期组织的 JSON 文件 |
| `./data/sessions.db` | Web API 会话数据 | SQLite 数据库 |
| `./cache/` | 嵌入模型缓存 | `SENTENCE_TRANSFORMERS_HOME` 环境变量指定 |
| `docs/bug_fix_log.md` | Bug 修复记录 | 每次修复后追加记录 |
| 输出报告路径 | 研究报告 | 如 `report.md`，用户指定 |

### 8.3 未来关系型数据库扩展设计

如果未来加入 Web 控制台，建议使用 PostgreSQL。

#### user

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 用户 ID | PK | - |
| username | VARCHAR(50) | 是 | 用户名 | - | UNIQUE |
| email | VARCHAR(100) | 是 | 邮箱 | - | UNIQUE |
| password_hash | VARCHAR(255) | 是 | 密码哈希 | - | - |
| role | ENUM | 是 | user/admin | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |
| updated_at | TIMESTAMP | 是 | 更新时间 | - | - |

#### research_task

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 任务 ID | PK | - |
| user_id | UUID | 是 | 用户 ID | FK → user.id | IDX |
| query | TEXT | 是 | 研究查询 | - | - |
| domain | VARCHAR(100) | 否 | 研究领域 | - | - |
| max_papers | INT | 是 | 目标论文数 | - | - |
| status | ENUM | 是 | processing/completed/error | - | IDX |
| config_json | JSON | 否 | 任务配置快照 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | IDX |
| updated_at | TIMESTAMP | 是 | 更新时间 | - | - |
| completed_at | TIMESTAMP | 否 | 完成时间 | - | - |

#### research_plan

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 计划 ID | PK | - |
| task_id | UUID | 是 | 关联任务 | FK → research_task.id | IDX |
| search_queries | JSON | 是 | 搜索查询列表 | - | - |
| target_paper_count | INT | 是 | 目标论文数 | - | - |
| aspects_to_cover | JSON | 否 | 覆盖方面 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |

#### paper

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 记录 ID | PK | - |
| task_id | UUID | 是 | 关联任务 | FK → research_task.id | IDX |
| paper_id | VARCHAR(100) | 是 | 论文原始 ID | - | IDX |
| title | TEXT | 是 | 标题 | - | - |
| authors | JSON | 否 | 作者列表 | - | - |
| abstract | TEXT | 否 | 摘要 | - | - |
| year | INT | 否 | 年份 | - | - |
| venue | VARCHAR(200) | 否 | 会议/期刊 | - | - |
| url | TEXT | 否 | 论文链接 | - | - |
| citation_count | INT | 否 | 引用次数 | - | - |
| source | VARCHAR(50) | 是 | 数据来源 | - | - |
| journal_rating | VARCHAR(10) | 否 | 期刊评级 | - | - |
| found_in_iteration | INT | 是 | 发现时的迭代次数 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |

#### paper_chunk

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 分块 ID | PK | - |
| paper_id | UUID | 是 | 关联论文 | FK → paper.id | IDX |
| chunk_text | TEXT | 是 | 分块文本 | - | - |
| embedding | VECTOR(768) | 否 | 嵌入向量 | - | - |
| chunk_index | INT | 是 | 分块序号 | - | - |

#### paper_summary

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 摘要 ID | PK | - |
| paper_id | UUID | 是 | 关联论文 | FK → paper.id | UNIQUE |
| summary | TEXT | 是 | 总结内容 | - | - |
| key_contributions | JSON | 否 | 主要贡献 | - | - |
| methodology | TEXT | 否 | 方法概述 | - | - |
| results | TEXT | 否 | 主要结果 | - | - |
| limitations | JSON | 否 | 局限性 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |

#### paper_comparison

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 对比 ID | PK | - |
| task_id | UUID | 是 | 关联任务 | FK → research_task.id | IDX |
| paper_ids | JSON | 是 | 参与对比的论文 ID 列表 | - | - |
| comparison_summary | TEXT | 是 | 对比总结 | - | - |
| similarities | JSON | 否 | 相似点 | - | - |
| differences | JSON | 否 | 差异点 | - | - |
| ranking | JSON | 否 | 排名 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |

#### research_report

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 报告 ID | PK | - |
| task_id | UUID | 是 | 关联任务 | FK → research_task.id | UNIQUE |
| report_markdown | TEXT | 是 | Markdown 报告内容 | - | - |
| report_html | TEXT | 否 | HTML 格式报告 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |

#### memory_record

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 记录 ID | PK | - |
| memory_type | ENUM | 是 | long_term/episodic/short_term | - | IDX |
| content | TEXT | 是 | 记忆内容 | - | - |
| embedding | VECTOR(768) | 否 | 嵌入向量 | - | - |
| metadata | JSON | 否 | 元数据 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |
| expires_at | TIMESTAMP | 否 | 过期时间 | - | - |

#### tool_call_log

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 日志 ID | PK | - |
| task_id | UUID | 是 | 关联任务 | FK → research_task.id | IDX |
| tool_name | VARCHAR(100) | 是 | 工具名称 | - | - |
| input_json | JSON | 是 | 输入参数 | - | - |
| output_json | JSON | 否 | 输出结果 | - | - |
| duration_ms | INT | 否 | 耗时（毫秒） | - | - |
| status | ENUM | 是 | success/error | - | - |
| error_message | TEXT | 否 | 错误信息 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |

#### llm_call_log

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | UUID | 是 | 日志 ID | PK | - |
| task_id | UUID | 是 | 关联任务 | FK → research_task.id | IDX |
| provider | VARCHAR(50) | 是 | LLM Provider | - | - |
| model | VARCHAR(100) | 是 | 模型名称 | - | - |
| stage | VARCHAR(50) | 是 | 调用阶段（planner/reflect/...） | - | - |
| input_tokens | INT | 否 | 输入 token 数 | - | - |
| output_tokens | INT | 否 | 输出 token 数 | - | - |
| duration_ms | INT | 否 | 耗时（毫秒） | - | - |
| status | ENUM | 是 | success/error | - | - |
| thinking_text | TEXT | 否 | 思考过程 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |

#### bug_fix_log

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| id | INT | 是 | 自增 ID | PK | - |
| bug_number | INT | 是 | Bug 编号 | - | UNIQUE |
| cause | TEXT | 是 | Bug 原因 | - | - |
| before_code | TEXT | 是 | 修复前代码 | - | - |
| after_code | TEXT | 是 | 修复后代码 | - | - |
| fix_description | TEXT | 是 | 修复方式 | - | - |
| fixed_by | VARCHAR(100) | 否 | 修复者 | - | - |
| created_at | TIMESTAMP | 是 | 创建时间 | - | - |

#### system_config

| 字段名 | 类型 | 必填 | 说明 | 主键 | 索引 |
|--------|------|------|------|------|------|
| key | VARCHAR(100) | 是 | 配置键 | PK | - |
| value | TEXT | 是 | 配置值 | - | - |
| description | TEXT | 否 | 配置说明 | - | - |
| updated_at | TIMESTAMP | 是 | 更新时间 | - | - |

---

## 9. Agent / AI 能力设计

### 9.1 Planner 能力

**实现位置**：`workflows/nodes.py` → `planner_node()`
**提示词**：`prompts/planner.py` → `PLANNER_PROMPT`

| 属性 | 说明 |
|------|------|
| **输入** | `state["task"].query`、`state["task"].domain`、`state["relevant_history"]` |
| **输出** | `ResearchPlan`（query、subtopics、search_queries、target_paper_count、aspects_to_cover） |
| **Prompt 设计** | 要求 LLM 理解研究目标、拆分任务、设计搜索序列、规划分析方向 |
| **LLM 调用** | `_get_llm().ainvoke(messages)`，使用 `SystemMessage(RESEARCHER_PROMPT + PLANNER_PROMPT)` |
| **减少幻觉** | 基于真实 query 生成计划，不编造不存在的概念 |
| **状态传递** | 返回 `{"plan": plan, "next_action": "query_expansion"}` |
| **错误处理** | LLM 调用失败时返回默认 plan（仅含原始 query） |

### 9.2 Query Expansion 能力

**实现位置**：`workflows/nodes.py` → `query_expansion_node()`
**工具**：`tools/query_expansion.py` → `QueryExpansionTool`

| 属性 | 说明 |
|------|------|
| **输入** | `state["task"].query`、`state["task"].domain` |
| **输出** | 更新后的 `plan.search_queries`（原始查询 + 扩展查询） |
| **核心逻辑** | 调用 `QueryExpansionTool.run()` 生成 6 个扩展搜索词 |
| **扩展策略** | comprehensive / focused / survey |
| **配置** | `config.agent.enable_query_expansion`（默认 True）、`config.agent.max_expanded_queries`（默认 6） |
| **错误处理** | 扩展失败时继续使用原始查询 |

### 9.3 Search 能力

**实现位置**：`workflows/nodes.py` → `search_node()`
**工具**：`tools/search.py` → `CombinedSearchTool`

| 属性 | 说明 |
|------|------|
| **输入** | `plan.search_queries[min(iterations, len-1)]`、`config.agent.papers_per_search` |
| **输出** | `found_papers`（累积）、`seen_paper_signatures`、`dedup_stats`、`empty_search_count` |
| **核心逻辑** | 从 `plan.search_queries` 选取当前查询词 → `CombinedSearchTool.run(source="all_free")` → 去重 → 合并到 `found_papers` |
| **去重策略** | 会话级 `seen_paper_signatures` 过滤 + `PaperDeduplicator.deduplicate_papers()` |
| **空搜索防护** | 连续 3 次空搜索 → `empty_search_count` 递增，触发强制停止 |
| **错误处理** | 数据源请求失败时 logger.warning，继续处理其他结果 |

### 9.4 Filter 能力

**实现位置**：`workflows/nodes.py` → `filter_node()`

| 属性 | 说明 |
|------|------|
| **输入** | `state["found_papers"]`、`state["memory_system"]` |
| **输出** | `selected_papers`（排序后）、`iterations`（+1） |
| **核心逻辑** | 语义相似度（weight=0.7）+ 引用次数归一化（weight=0.3）混合排序 |
| **配置** | `enable_semantic_filtering`、`semantic_relevance_weight`、`citation_count_weight`、`min_relevance_threshold` |
| **降级策略** | 所有论文低于阈值时回退到原始列表 |
| **迭代控制** | 每次 filter 递增 `iterations` |

### 9.5 Read 能力

**实现位置**：`workflows/nodes.py` → `read_node()`

| 属性 | 说明 |
|------|------|
| **输入** | `state["selected_papers"]`、`state["processed_papers"]` |
| **输出** | `processed_papers`（新增基础 Summary） |
| **核心逻辑** | 找出未处理论文（最多 5 篇），创建 `PaperSummary`（仅含标题和摘要） |
| **显示** | 使用 Rich 表格展示待读取论文列表 |
| **扩展** | 可调用 `tools/pdf_download.py` 下载 PDF，`tools/pdf_parse.py` 解析全文 |

### 9.6 Summarize 能力

**实现位置**：`workflows/nodes.py` → `summarize_node()`
**工具**：`tools/summarization.py` → `SummarizePaperTool`

| 属性 | 说明 |
|------|------|
| **输入** | `processed_papers` 中 `key_contributions` 为空的论文 |
| **输出** | 更新后的 `processed_papers`（含完整 Summary） |
| **核心逻辑** | 使用 LLM 对论文全文或摘要进行结构化总结 |
| **Prompt 设计** | 提取研究问题、方法、实验结果、创新点、局限性 |
| **输入限制** | `abstract[:10000]` 避免超长 |
| **错误处理** | 单篇总结失败不影响其他论文，记录 error 日志 |

### 9.7 Compare 能力

**实现位置**：`workflows/nodes.py` → `compare_node()`
**工具**：`tools/comparison.py` → `ComparePapersTool`

| 属性 | 说明 |
|------|------|
| **输入** | `processed_papers`（最多 5 篇） |
| **输出** | `comparison_results` 列表（含 `PaperComparison`） |
| **核心逻辑** | 使用 LLM 对多篇论文进行横向对比 |
| **Prompt 设计** | 对比方法、数据集、实验指标、优缺点 |
| **最小论文数** | 少于 2 篇时跳过对比 |

### 9.8 Reflect 能力

**实现位置**：`workflows/nodes.py` → `reflection_node()`
**提示词**：`prompts/reflection.py` → `REFLECTION_PROMPT`

| 属性 | 说明 |
|------|------|
| **输入** | iterations、found_count、processed_count、empty_count、used_queries、paper_titles |
| **输出** | `ReflectionResult`（sufficient、next_query、papers_per_search）、更新后的 `plan.search_queries` |
| **核心逻辑** | LLM 评估进度 → 解析 JSON 决策 → 决定继续搜索或生成报告 |
| **三层防护** | ① LLM 决策 sufficient=True → 停止 ② 空搜索 ≥ 3 次 → 强制停止 ③ 迭代 ≥ 10 次 → 强制停止 |
| **搜索词生成** | 优先使用 LLM 生成的 `next_query`，失败时使用预定义变体 |
| **错误处理** | JSON 解析失败时使用正则提取，仍失败时使用默认策略 |
| **状态传递** | 更新 `plan.search_queries` 添加新搜索词 |

### 9.9 Report 能力

**实现位置**：`workflows/nodes.py` → `report_node()`

| 属性 | 说明 |
|------|------|
| **输入** | `selected_papers`、`processed_papers`、`comparison_results` |
| **输出** | `final_report`（Markdown 格式） |
| **核心逻辑** | 构建 `ResearchReport` 对象 → `to_markdown()` |
| **报告结构** | 引言 → 方法概述 → 主要发现 → 论文总结 → 对比分析 → 结论 → 未来方向 → 参考文献 |
| **可追溯性** | 每篇论文总结关联 `paper_id`，参考文献包含完整元信息 |

### 9.10 Memory 能力

**实现位置**：`memory/retrieval.py` → `MemorySystem`

| 记忆类型 | 实现 | 存储位置 | 检索方式 |
|---------|------|---------|---------|
| 短期记忆 | `ShortTermMemory` | 内存（deque） | 直接访问 |
| 长期记忆 | `LongTermMemory` | Milvus 向量数据库 | 向量相似度搜索 |
| 情景记忆 | `EpisodicMemory` | 磁盘 JSON + 内存 | 关键词匹配 |

**跨会话复用**：新研究任务启动时，`MemorySystem.retrieve_relevant(query)` 检索相关历史 → `planner_node` 使用历史上下文辅助规划

---

## 10. 权限与鉴权

### 10.1 当前 CLI 安全设计

| 安全措施 | 实现方式 |
|---------|---------|
| API Key 从环境变量读取 | `utils/config.py` → `LLMConfig.get_api_key()` |
| 不写入日志 | `loguru` 不记录 API Key 相关内容 |
| 不写入报告 | `ResearchReport.to_markdown()` 不含 API Key |
| LLM Provider 配置隔离 | 通过 `config.llm.provider` 切换 |
| HuggingFace 镜像 | `HF_ENDPOINT` 环境变量 |
| PDF 下载目录限制 | `config.agent.pdf_save_dir`（默认 `./data/pdfs`） |
| 日志目录限制 | `config.logging.log_dir`（默认 `./data/logs`） |

### 10.2 外部 API 鉴权

| API | 是否必填 | 无 Key 时降级 |
|-----|---------|--------------|
| LLM API Key | **必填** | 无法运行 |
| OpenAlex API Key | 可选 | 无限制，Key 仅提高限流 |
| CORE API Key | 可选 | 每日 200 请求限制 |
| PubMed API Key | 可选 | 每秒 3 请求限制 |
| Crossref API Key | 可选 | 每秒 50 请求限制 |
| FENQUBIAO API Key | 可选 | 不查询期刊评级 |

### 10.3 未来 Web 版本权限设计

| 功能 | 说明 |
|------|------|
| 用户登录 | JWT Token 认证 |
| 用户任务隔离 | 每个用户只能访问自己的研究任务 |
| 管理员配置权限 | 只有 admin 可以修改系统配置 |
| API Key 加密存储 | 使用 AES 加密存储在数据库中 |
| 操作日志 | 记录所有 API 调用和配置变更 |
| 多用户任务权限 | 任务所有者可分享只读链接 |

---

## 11. 异常处理

### 11.1 缺少 LLM_API_KEY

- **异常场景**：启动研究任务时找不到 API Key
- **可能原因**：未设置 `LLM_API_KEY` 或 `<PROVIDER>_API_KEY` 环境变量
- **系统处理**：`LLMConfig.get_api_key()` 抛出 `ValueError`
- **用户提示**：`Error: LLM API key not found. Set LLM_API_KEY or DEEPSEEK_API_KEY environment variable.`
- **日志记录**：`logger.error(f"LLM API key not found for provider: {provider}")`
- **是否终止**：是（exit(1)）

### 11.2 Provider 配置错误

- **异常场景**：`config.llm.provider` 设置了不支持的值
- **可能原因**：环境变量 `LLM_PROVIDER` 拼写错误
- **系统处理**：`_get_llm()` 中的 `if/elif` 无法匹配
- **用户提示**：`Error: Unknown LLM provider: xxx. Supported: openai, anthropic, deepseek`
- **是否终止**：是

### 11.3 DeepSeek / OpenAI 调用失败

- **异常场景**：LLM API 返回错误（限流、网络超时、认证失败）
- **可能原因**：API Key 无效、网络问题、配额耗尽
- **系统处理**：`tenacity` 重试机制（3 次，指数退避），最终抛出异常
- **用户提示**：`✗ 研究失败: API rate limit exceeded`
- **日志记录**：`logger.error(f"LLM call failed: {e}", exc_info=True)`
- **是否重试**：是（tenacity 自动重试）
- **是否终止**：重试失败后终止

### 11.4 ChatAnthropic 错误传入 base_url

- **异常场景**：Anthropic Provider 错误传入了 `base_url` 参数
- **可能原因**：`_get_llm()` 中未区分 Provider
- **系统处理**：当前代码已正确处理（Anthropic 分支不传 `base_url`）
- **注意事项**：`ChatAnthropic` 不支持 `base_url`，只有 `ChatOpenAI` 支持

### 11.5 HuggingFace 模型下载失败

- **异常场景**：`find-agent download-model` 下载超时
- **可能原因**：国内网络无法访问 HuggingFace
- **系统处理**：提示使用 `--hf-endpoint https://hf-mirror.com`
- **用户提示**：`✗ 下载失败: Connection timeout. 尝试使用 --hf-endpoint https://hf-mirror.com`
- **是否终止**：是

### 11.6 Milvus 初始化失败

- **异常场景**：`MilvusClient` 连接失败
- **可能原因**：`./data/` 目录不存在、文件损坏、版本不兼容
- **系统处理**：`LongTermMemory.__init__()` 中 `Path.mkdir(parents=True, exist_ok=True)` 自动创建目录
- **用户提示**：`Error: Failed to initialize Milvus: <error message>`
- **是否终止**：是

### 11.7 向量维度不匹配

- **异常场景**：嵌入模型输出维度与 Milvus Collection 定义不一致
- **可能原因**：更换了嵌入模型但未更新 Collection
- **系统处理**：Milvus 插入时报错
- **用户提示**：`Error: Dimension mismatch: expected 768, got <actual>`
- **修复方式**：清除记忆后重建 Collection

### 11.8 Pydantic BaseModel 被当作 dict 访问

- **异常场景**：使用 `model['field']` 而非 `model.field` 访问 Pydantic 模型
- **可能原因**：开发者习惯 dict 访问方式
- **系统处理**：`TypeError: 'Model' object is not subscriptable`
- **正确做法**：始终使用 `model.field` 访问
- **开发规范**：遵循 `AGENTS.md` 常见陷阱表

### 11.9 BaseTool 错误使用 `Tool.Input`

- **异常场景**：使用 `Tool.Input(...)` 而非导入独立的 `InputClass`
- **可能原因**：误解 BaseTool 的输入类设计
- **系统处理**：`AttributeError: type object 'Tool' has no attribute 'Input'`
- **正确做法**：`from tools.search import SearchPapersInput; Tool.run(SearchPapersInput(...))`
- **开发规范**：遵循 `AGENTS.md` 常见陷阱表

### 11.10 论文数据源请求失败

- **异常场景**：OpenAlex / PubMed / Crossref 等 API 返回错误
- **可能原因**：网络超时、API 限流、服务不可用
- **系统处理**：`tenacity` 重试 3 次 → `logger.warning(f"Search error: {result}")` → 继续处理其他数据源
- **用户提示**：`⚠ Search error: OpenAlex timeout, continuing with other sources`
- **是否降级**：是（单个数据源失败不影响整体搜索）

### 11.11 搜索结果不足目标数量

- **异常场景**：搜索返回的论文数远少于 `max_papers`
- **可能原因**：查询词过于具体、数据源覆盖不足
- **系统处理**：接受实际结果，不强制达到目标数量
- **用户提示**：不额外提示（反射节点会自动调整）

### 11.12 LLM 返回格式错误

- **异常场景**：`reflection_node` 期望 LLM 返回 JSON，但返回了自由文本
- **可能原因**：LLM 理解指令偏差
- **系统处理**：先尝试 `json.loads()` → 再尝试正则提取 → 最后使用默认策略
- **日志记录**：`logger.warning("Failed to parse LLM response as JSON")`
- **是否终止**：不终止，使用降级策略

### 11.13 反思节点生成空查询词

- **异常场景**：`reflection_node` 的 `next_query` 为空
- **可能原因**：LLM 未按格式返回
- **系统处理**：使用预定义变体（`{query} survey`、`{query} review` 等）
- **是否终止**：不终止

### 11.14 报告写入失败

- **异常场景**：`-o report.md` 写入失败
- **可能原因**：路径不存在、权限不足
- **系统处理**：`Path(output).write_text()` 抛出 `OSError`
- **用户提示**：`Error: Cannot write to path: /readonly/report.md: Permission denied`
- **是否终止**：是（exit(1)）

### 11.15 测试失败

- **异常场景**：`pytest` 运行有失败用例
- **可能原因**：代码变更引入 Bug
- **系统处理**：`pytest` 返回非零退出码
- **用户提示**：显示失败用例详情
- **是否终止**：不终止（但 CI 应阻止合并）

### 11.16 Bug 修复后未更新 docs/bug_fix_log.md

- **异常场景**：修复 Bug 后忘记更新文档
- **可能原因**：开发者疏忽
- **系统处理**：无自动检测
- **开发规范**：遵循 `AGENTS.md` 要求，每次修复后必须追加记录

---

## 12. 验收标准

### 12.1 CLI 验收标准

| 编号 | 标准 | 验证方式 |
|------|------|---------|
| C1 | `find-agent research "query"` 可以正常启动研究任务 | 手动运行，确认输出 |
| C2 | `--stream` 可以输出节点进度 | 手动运行 `--stream`，确认每个阶段有输出 |
| C3 | `-o report.md` 可以保存报告 | 检查文件存在且内容为有效 Markdown |
| C4 | `find-agent stats` 可以查看记忆统计 | 确认输出包含短期/长期/情景记忆信息 |
| C5 | `find-agent clear` 可以清除记忆 | 确认 Milvus 和 episodic 目录被清空 |
| C6 | `find-agent download-model --show-path` 可以显示缓存路径 | 确认输出路径正确 |
| C7 | `find-agent version` 输出版本号 | 确认输出 `Find-Agent v0.1.0` |

### 12.2 LangGraph 工作流验收标准

| 编号 | 标准 | 验证方式 |
|------|------|---------|
| W1 | planner 节点能生成 ResearchPlan | 检查 `state["plan"]` 不为 None |
| W2 | search 节点能调用数据源 | 检查 `state["found_papers"]` 非空 |
| W3 | filter 节点能过滤论文并递增 iterations | 检查 `state["iterations"]` 递增 |
| W4 | read 节点能读取论文 | 检查 `state["processed_papers"]` 非空 |
| W5 | summarize 节点能生成摘要 | 检查 `PaperSummary.methodology` 非空 |
| W6 | compare 节点能生成对比结果 | 检查 `state["comparison_results"]` 非空 |
| W7 | reflect 节点能决定是否继续搜索 | 检查 `state["sufficient"]` 被设置 |
| W8 | report 节点能生成最终报告 | 检查 `state["final_report"]` 非空 |
| W9 | 最大搜索次数不超过 10 次 | 检查 `iterations <= MAX_SEARCH_ITERATIONS` |

### 12.3 工具系统验收标准

| 编号 | 标准 | 验证方式 |
|------|------|---------|
| T1 | BaseTool 子类必须定义 `args_schema` | 代码审查 |
| T2 | BaseTool 子类必须实现 `@classmethod async run` | 代码审查 |
| T3 | 工具输入必须使用独立 InputClass | 代码审查 |
| T4 | 不能使用 `Tool.Input` | ruff lint 检查 |

### 12.4 去重系统验收标准

| 编号 | 标准 | 验证方式 |
|------|------|---------|
| D1 | arxiv_id 相同的论文必须被去重 | `test_deduplication.py` |
| D2 | 签名相同的论文必须被去重 | `test_deduplication.py` |
| D3 | 标题相似度 > 0.9 的论文被视为重复 | `test_deduplication.py` |
| D4 | `seen_paper_signatures` 可避免会话内重复 | 集成测试 |

### 12.5 记忆系统验收标准

| 编号 | 标准 | 验证方式 |
|------|------|---------|
| M1 | 短期记忆能保存当前会话上下文 | 单元测试 |
| M2 | 长期记忆能写入 Milvus | 集成测试 |
| M3 | 情景记忆能保存任务历史 | 单元测试 |
| M4 | 嵌入维度必须为 768 | 配置检查 |
| M5 | 相似度检索使用 COSINE | 配置检查 |

### 12.6 报告生成验收标准

| 编号 | 标准 | 验证方式 |
|------|------|---------|
| R1 | 报告必须为 Markdown 格式 | 检查文件扩展名和内容 |
| R2 | 报告包含引言、论文列表、对比分析、结论、参考文献 | 内容检查 |
| R3 | 论文信息可追溯到搜索结果 | 检查 paper_id 一致性 |
| R4 | 输出路径不存在时给出明确错误 | 手动测试 |

### 12.7 配置验收标准

| 编号 | 标准 | 验证方式 |
|------|------|---------|
| F1 | 默认 Provider 为 deepseek | 检查 `config.llm.provider` |
| F2 | 支持 openai / anthropic / deepseek | 代码审查 |
| F3 | 缺少 Key 时给出明确提示 | 手动测试 |
| F4 | ChatAnthropic 不传 base_url | 代码审查 |
| F5 | 国内模型下载可通过 HF_ENDPOINT 使用镜像 | 手动测试 |

### 12.8 代码质量验收标准

| 编号 | 标准 | 验证方式 |
|------|------|---------|
| Q1 | `pytest` 全部通过 | CI 运行 |
| Q2 | `ruff check .` 无错误 | CI 运行 |
| Q3 | `black .` 格式化后无差异 | CI 运行 |
| Q4 | `mypy .` 通过或记录暂不通过原因 | CI 运行 |
| Q5 | Bug 修复后更新 `docs/bug_fix_log.md` | 代码审查 |

---

## 13. 后续扩展

### 13.1 Web 控制台

- 研究任务管理（创建、查看、删除）
- 实时进度展示（WebSocket 推送）
- 报告预览（Markdown 渲染）
- 论文对比表（结构化展示）
- 记忆管理（可视化向量空间）

### 13.2 RAG 增强研究助手

- 将历史论文调研结果作为知识库
- 支持用户追问（基于上下文的多轮对话）
- 支持引用溯源（从报告到论文原文的链接）

### 13.3 多模态论文解析

- 解析 PDF 中的图表（使用 vision 模型）
- 提取公式（LaTeX 格式）
- 理解表格数据
- 支持图表问答

### 13.4 更强的论文质量评估

- CCF 等级查询
- 中科院分区查询（已部分实现 `tools/rating.py`）
- CORE 等级
- 引用量趋势分析
- 代码开源情况检查

### 13.5 更多数据源接入

- DBLP（计算机科学）
- ACL Anthology（NLP）
- IEEE Xplore
- ACM Digital Library
- SpringerLink
- Elsevier ScienceDirect

### 13.6 Agent 规划能力增强

- 多轮研究计划（根据第一轮结果调整策略）
- 研究问题拆解（自动分解复杂问题）
- 自动生成 Survey 大纲
- 自动发现研究空白

### 13.7 研究报告增强

- 自动生成 LaTeX 格式
- 自动生成 PPT（使用 `nature-paper2ppt` skill）
- 自动生成 BibTeX 引用
- 自动生成论文阅读笔记

### 13.8 协作功能

- 多用户任务管理
- 团队共享知识库
- 评论与标注
- 研究任务版本管理

### 13.9 任务队列与异步执行

- Celery / Redis 后台任务
- 失败重试
- 任务恢复
- 并发控制

### 13.10 评测系统

- 检索准确率评测（precision@k、recall@k）
- 摘要质量评测（ROUGE、BERTScore）
- 报告质量评测（人工评估 + 自动评估）
- Agent 节点耗时统计

### 13.11 插件系统

- 自定义 Tool（继承 `BaseTool`）
- 自定义数据源（实现搜索接口）
- 自定义报告模板（Jinja2 模板）
- 自定义 LLM Provider

### 13.12 部署能力

- Docker 容器化
- FastAPI 服务化（已有基础 `api/main.py`）
- WebSocket 流式输出（已有基础 `api/websocket/handler.py`）
- 云端部署（AWS/GCP/Azure）

---

## 14. 开发优先级建议

### 第一阶段：MVP 核心（当前已完成）

| 任务 | 状态 | 说明 |
|------|------|------|
| LangGraph 工作流 | ✅ | `workflows/graph.py` |
| ResearchState 状态管理 | ✅ | `state/models.py` |
| CLI 命令 | ✅ | `main.py` |
| 基础搜索（Arxiv + Semantic Scholar） | ✅ | `tools/search.py` |
| 免费数据源（5 个） | ✅ | `tools/free_sources.py` |
| 三层去重 | ✅ | `utils/deduplication.py` |
| 记忆系统（短期/长期/情景） | ✅ | `memory/` |
| 配置管理 | ✅ | `utils/config.py` |
| 基础测试 | ✅ | `tests/` |
| Web API 基础 | ✅ | `api/` |

### 第二阶段：稳定性与体验

| 任务 | 优先级 | 说明 |
|------|--------|------|
| 完善错误处理和降级策略 | 高 | 异常处理章节中的所有场景 |
| 增加单元测试覆盖率 | 高 | 目标 > 80% |
| PDF 下载与解析 | 中 | `tools/pdf_download.py`、`tools/pdf_parse.py` |
| 期刊评级查询 | 中 | `tools/rating.py` |
| 查询扩展优化 | 中 | 基于反馈调整 Prompt |
| CLI 输出美化 | 低 | Rich 组件优化 |

### 第三阶段：Web 控制台

| 任务 | 优先级 | 说明 |
|------|--------|------|
| 前端框架选型与搭建 | 高 | React/Vue + WebSocket |
| 研究任务管理页 | 高 | 创建、查看、删除 |
| 实时进度展示 | 高 | WebSocket 推送 |
| 论文列表与详情页 | 中 | 结构化展示 |
| 报告预览页 | 中 | Markdown 渲染 |
| 记忆管理页 | 低 | 可视化 |

### 第四阶段：高级功能

| 任务 | 优先级 | 说明 |
|------|--------|------|
| RAG 增强对话 | 高 | 基于记忆系统的多轮对话 |
| 多模态论文解析 | 中 | PDF 图表提取 |
| 更多数据源 | 中 | DBLP、IEEE、ACM |
| 评测系统 | 中 | 检索和摘要质量评测 |
| 协作功能 | 低 | 多用户、共享知识库 |
| Docker 部署 | 低 | 容器化部署 |

---

## 15. 推荐项目目录结构

```
Find-Agent/
├── AGENTS.md                    # Codex 开发规范
├── CLAUDE.md                    # Claude 开发规范
├── README.md                    # 项目说明
├── pyproject.toml               # 项目配置（依赖、工具链）
├── main.py                      # CLI 入口（Typer 应用）
├── .env.example                 # 环境变量模板
├── .gitignore
│
├── agents/                      # 代理系统
│   ├── __init__.py
│   ├── base.py                  # BaseAgent 抽象基类
│   ├── researcher.py            # ResearchAgent 主代理
│   └── planner.py               # PlannerAgent 规划代理
│
├── workflows/                   # LangGraph 工作流
│   ├── __init__.py
│   ├── graph.py                 # StateGraph 定义
│   ├── nodes.py                 # 节点实现
│   └── edges.py                 # 条件路由
│
├── state/                       # 状态管理
│   ├── __init__.py
│   └── models.py                # ResearchState TypedDict
│
├── models/                      # 数据模型
│   ├── __init__.py
│   └── schemas.py               # Paper, PaperSummary, ResearchReport 等
│
├── tools/                       # 工具系统
│   ├── __init__.py
│   ├── base.py                  # BaseTool 抽象基类
│   ├── search.py                # 论文搜索（Arxiv, Semantic Scholar, Combined）
│   ├── free_sources.py          # 免费数据源（OpenAlex, PubMed, Crossref, CORE, DataCite）
│   ├── summarization.py         # 论文摘要
│   ├── comparison.py            # 论文对比
│   ├── reading.py               # 论文阅读
│   ├── query_expansion.py       # 查询扩展
│   ├── pdf_download.py          # PDF 下载
│   ├── pdf_parse.py             # PDF 解析
│   ├── memory_ops.py            # 记忆操作
│   ├── rating.py                # 期刊评级
│   └── citation.py              # 引用分析
│
├── prompts/                     # Prompt 模板
│   ├── __init__.py
│   ├── researcher.py            # RESEARCHER_PROMPT
│   ├── planner.py               # PLANNER_PROMPT
│   ├── reflection.py            # REFLECTION_PROMPT
│   └── query_expansion.py       # QUERY_EXPANSION_PROMPT
│
├── memory/                      # 记忆系统
│   ├── __init__.py
│   ├── base.py                  # BaseMemory 基类
│   ├── retrieval.py             # MemorySystem 整合
│   ├── short_term.py            # ShortTermMemory
│   ├── long_term.py             # LongTermMemory (Milvus)
│   └── episodic.py              # EpisodicMemory
│
├── utils/                       # 工具函数
│   ├── __init__.py
│   ├── config.py                # Config 单例（pydantic-settings）
│   ├── logger.py                # loguru 日志
│   ├── thinking.py              # 思考过程展示
│   ├── deduplication.py         # PaperDeduplicator 三层去重
│   ├── similarity.py            # 相似度计算
│   ├── display.py               # Rich 显示工具
│   └── async_helpers.py         # 异步辅助函数
│
├── api/                         # Web API
│   ├── __init__.py
│   ├── main.py                  # FastAPI 应用入口
│   ├── routes/
│   │   ├── __init__.py
│   │   └── research.py          # 研究任务 API 路由
│   ├── websocket/
│   │   ├── __init__.py
│   │   └── handler.py           # WebSocket 处理器
│   └── models/
│       ├── __init__.py
│       └── schemas.py           # API 请求/响应模型
│
├── find_agent/                  # 子包
│   ├── web/
│   │   └── __init__.py
│   └── db/
│       ├── __init__.py          # init_database()
│       └── models.py            # SQLite Database 类
│
├── tests/                       # 测试
│   ├── __init__.py
│   ├── test_imports.py          # 导入测试
│   ├── test_deduplication.py    # 去重测试
│   └── test_query_expansion.py  # 查询扩展测试
│
├── docs/                        # 文档
│   ├── specs.md                 # 本文档
│   ├── bug_fix_log.md           # Bug 修复记录
│   ├── free_sources_guide.md    # 免费数据源指南
│   ├── images/                  # 文档图片
│   └── CS599_第五部分_测试与评估.docx
│
├── data/                        # 数据目录（运行时生成）
│   ├── logs/                    # 日志文件
│   ├── pdfs/                    # PDF 下载
│   ├── episodic/                # 情景记忆
│   ├── milvus.db                # Milvus 向量数据库
│   └── sessions.db              # Web API 会话数据
│
├── cache/                       # 模型缓存（运行时生成）
│   └── BAAI_bge-base-en-v1.5/   # 嵌入模型缓存
│
└── static/                      # 静态文件（前端构建产物）
```

### 目录与文档关系

| 文档 | 位置 | 用途 |
|------|------|------|
| `AGENTS.md` | 项目根目录 | Codex 自动编码规范 |
| `CLAUDE.md` | 项目根目录 | Claude 开发规范 |
| `docs/specs.md` | docs/ | 本文档，完整规格说明 |
| `docs/bug_fix_log.md` | docs/ | Bug 修复记录 |
| `docs/free_sources_guide.md` | docs/ | 免费数据源使用指南 |
| `README.md` | 项目根目录 | 项目快速入门 |

### 代码与测试关系

| 模块 | 测试文件 | 覆盖内容 |
|------|---------|---------|
| `utils/deduplication.py` | `tests/test_deduplication.py` | 三层去重逻辑 |
| `tools/query_expansion.py` | `tests/test_query_expansion.py` | 查询扩展 |
| 所有模块 | `tests/test_imports.py` | 导入正确性 |

---

> **文档维护者**：Find-Agent 开发团队
> **文档规范**：每次重大功能变更后更新本文档对应章节
