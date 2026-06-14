# Bug 001

## Bug 原因
PyMilvus 2.4.20+ 版本中，`DataType` 不是 `MilvusClient` 类的属性，而是需要从 `pymilvus` 模块直接导入。

## 修复前代码
```python
from pymilvus import MilvusClient

# 错误用法
schema.add_field(
    field_name="id",
    datatype=MilvusClient.DataType.VARCHAR,
    max_length=100,
    is_primary=True,
)
schema.add_field(
    field_name="embeddings",
    datatype=MilvusClient.DataType.FLOAT_VECTOR,
    dim=self.embedding_dim,
)
schema.add_field(
    field_name="content",
    datatype=MilvusClient.DataType.VARCHAR,
    max_length=65535,
)
schema.add_field(
    field_name="timestamp",
    datatype=MilvusClient.DataType.DOUBLE,
)
```

## 修复后代码
```python
from pymilvus import DataType, MilvusClient

# 正确用法
schema.add_field(
    field_name="id",
    datatype=DataType.VARCHAR,
    max_length=100,
    is_primary=True,
)
schema.add_field(
    field_name="embeddings",
    datatype=DataType.FLOAT_VECTOR,
    dim=self.embedding_dim,
)
schema.add_field(
    field_name="content",
    datatype=DataType.VARCHAR,
    max_length=65535,
)
schema.add_field(
    field_name="timestamp",
    datatype=DataType.DOUBLE,
)
```

## 修复方式

* 添加 `DataType` 到 `pymilvus` 导入语句
* 将所有 `MilvusClient.DataType.XXX` 替换为 `DataType.XXX`

---

# Bug 002

## Bug 原因
`ResearchAgent` 继承抽象基类 `BaseAgent` 但未实现必需的抽象方法 `run`，导致实例化时抛出 `TypeError`。

## 修复前代码
```python
class ResearchAgent(BaseAgent):
    """研究代理 - 主代理，协调整个研究流程。"""

    def __init__(self, memory_system=None, enable_memory=True):
        super().__init__()
        self.memory = memory_system or MemorySystem() if enable_memory else None
        self.planner = PlannerAgent(llm=self.llm)
        self.graph = create_research_graph()

    async def research(self, query, domain=None, max_papers=20, date_range=None):
        # 研究逻辑...
        pass
```

## 修复后代码
```python
class ResearchAgent(BaseAgent):
    """研究代理 - 主代理，协调整个研究流程。"""

    def __init__(self, memory_system=None, enable_memory=True):
        super().__init__()
        self.memory = memory_system or MemorySystem() if enable_memory else None
        self.planner = PlannerAgent(llm=self.llm)
        self.graph = create_research_graph()

    async def run(self, query, domain=None, max_papers=20, date_range=None):
        """执行代理任务 - BaseAgent 抽象方法实现。"""
        return await self.research(query, domain, max_papers, date_range)

    async def astream(self, query, domain=None, max_papers=20):
        """流式执行代理任务 - 覆盖 BaseAgent 默认实现。"""
        async for update in self.astream_research(query, domain, max_papers):
            yield update

    async def research(self, query, domain=None, max_papers=20, date_range=None):
        # 研究逻辑...
        pass
```

## 修复方式

* 添加 `run()` 方法实现 `BaseAgent` 抽象接口，调用 `research()`
* 添加 `astream()` 方法覆盖基类默认实现，调用 `astream_research()`

---

# Bug 003

## Bug 原因
Milvus 集合在某些操作后会进入 "released" 状态，`retrieve` 方法直接调用 `search()` 而没有先加载集合。

## 修复前代码
```python
async def retrieve(
    self,
    query_embedding: list[float],
    n_results: int = 5,
) -> list[dict[str, Any]]:
    try:
        results = self.client.search(
            collection_name=self.collection_name,
            data=[query_embedding],
            limit=n_results,
            output_fields=["content", "timestamp", "*"],
        )
```

## 修复后代码
```python
async def retrieve(
    self,
    query_embedding: list[float],
    n_results: int = 5,
) -> list[dict[str, Any]]:
    try:
        # 确保集合已加载到内存
        self.client.load_collection(self.collection_name)
        results = self.client.search(
            collection_name=self.collection_name,
            data=[query_embedding],
            limit=n_results,
            output_fields=["content", "timestamp", "*"],
        )
```

## 修复方式

* 在 `retrieve` 方法的 `client.search()` 调用前添加 `self.client.load_collection(self.collection_name)`
* `load_collection()` 是幂等操作，多次调用不会造成问题

---

# Bug 004

## Bug 原因
`ResearchTask` 是 Pydantic `BaseModel`，不支持字典式下标访问（`task['key']`），需要用属性访问（`task.key`）。

## 修复前代码
```python
# workflows/nodes.py
logger.info(f"Planning research for: {state['task']['query']}")

content=f"""请为以下研究任务制定计划:
**研究查询**: {state['task']['query']}
**研究领域**: {state['task'].get('domain') or '未指定'}
**目标论文数**: {state['task'].get('max_papers', config.agent.target_papers)}

plan = ResearchPlan(
    query=state["task"]["query"],
    target_paper_count=state["task"].get("max_papers", config.agent.target_papers),
)
```

## 修复后代码
```python
# workflows/nodes.py
logger.info(f"Planning research for: {state['task'].query}")

content=f"""请为以下研究任务制定计划:
**研究查询**: {state['task'].query}
**研究领域**: {state['task'].domain or '未指定'}
**目标论文数**: {state['task'].max_papers or config.agent.target_papers}

plan = ResearchPlan(
    query=state["task"].query,
    target_paper_count=state["task"].max_papers or config.agent.target_papers,
)
```

## 修复方式

* 将所有 `state['task']['key']` 改为 `state['task'].key`
* 将所有 `state['task'].get('key', default)` 改为 `state['task'].key or default`
* 共修改 9 处：第 41、66、67、68、83、86、325、391、392 行

---

# Bug 005

## Bug 原因
`_get_llm()` 函数只显式处理 `anthropic` 和 `openai` 提供商，当使用 `deepseek` 时进入 `else` 分支创建 `ChatOpenAI` 但未设置 `base_url`，导致连接到错误的 API 端点。

## 修复前代码
```python
# workflows/nodes.py
def _get_llm():
    """获取 LLM 实例。"""
    if config.llm.provider == "anthropic":
        return ChatAnthropic(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
        )
    else:
        return ChatOpenAI(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
        )
```

## 修复后代码
```python
# workflows/nodes.py
def _get_llm():
    """获取 LLM 实例。"""
    if config.llm.provider == "anthropic":
        return ChatAnthropic(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
        )
    elif config.llm.provider == "deepseek":
        return ChatOpenAI(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
            base_url=config.llm.base_url or "https://api.deepseek.com",
        )
    else:
        return ChatOpenAI(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
        )
```

## 修复方式

* 添加 `elif config.llm.provider == "deepseek"` 分支
* 使用 `ChatOpenAI` 并设置 `base_url` 参数指向 DeepSeek API 端点
* 同时修复了 `agents/researcher.py` 中的错误格式化问题：`f"Research failed: {e}"` → `f"Research failed: {str(e)}"`

---

# Bug 006

## Bug 原因
`BaseTool` 抽象基类只定义了 `args_schema` 属性来指定输入类类型，**没有** `Input` 属性。代码中错误地使用了 `Tool.Input(...)` 模式。

## 修复前代码
```python
# workflows/nodes.py
search_tool = CombinedSearchTool()
papers = await search_tool.run(
    search_tool.Input(  # ❌ CombinedSearchTool 没有 Input 属性
        query=search_query,
        max_results=config.agent.papers_per_search,
    )
)

# tools/comparison.py
summary = await SummarizePaperTool.run(
    SummarizePaperTool.Input(  # ❌
        paper_id=paper_id,
        title=title,
        abstract=abstract,
        authors=authors,
    )
)
```

## 修复后代码
```python
# workflows/nodes.py - 添加导入
from tools.comparison import ComparePapersInput, ComparePapersTool
from tools.search import ArxivSearchTool, CombinedSearchTool, SearchPapersInput
from tools.summarization import SummarizePaperInput, SummarizePaperTool

# 直接使用输入类
papers = await CombinedSearchTool.run(
    SearchPapersInput(  # ✅
        query=search_query,
        max_results=config.agent.papers_per_search,
    )
)

# tools/comparison.py
from tools.summarization import SummarizePaperInput, SummarizePaperTool

summary = await SummarizePaperTool.run(
    SummarizePaperInput(  # ✅
        paper_id=paper_id,
        title=title,
        abstract=abstract,
        authors=authors,
    )
)
```

## 修复方式

* 在 `workflows/nodes.py` 中添加 `SearchPapersInput`, `SummarizePaperInput`, `ComparePapersInput` 导入
* 修复 4 处 `Tool.Input(...)` 调用：
  - `search_node`: `search_tool.Input` → `SearchPapersInput`
  - `summarize_node`: `SummarizePaperTool.Input` → `SummarizePaperInput`
  - `compare_node`: `ComparePapersTool.Input` → `ComparePapersInput`
* 在 `tools/comparison.py` 中添加 `SummarizePaperInput` 导入并修复调用

---

# Bug 007

## Bug 原因
`should_search_more` 路由函数检查 `found_papers` 数量判断是否继续搜索，但由于每次搜索返回相同查询结果且去重后无法达到目标数量，导致无限循环。同时 `iterations` 计数器只在 `reflection_node` 递增，但循环在进入 reflect 前就被拦截。

## 修复前代码
```python
# workflows/edges.py
def should_search_more(state: ResearchState) -> Literal["continue", "proceed"]:
    sufficient = state.get("sufficient", False)
    found_count = len(state.get("found_papers", []))  # 永远达不到目标
    target = state.get("plan", {}).target_paper_count if state.get("plan") else 15

    decision = "proceed" if sufficient or found_count >= target else "continue"
    return decision

# workflows/nodes.py - filter_node
return {
    "selected_papers": selected,
    "sufficient": sufficient,
    "messages": [AIMessage(content=f"已选择 {len(selected)} 篇论文")],
}  # 没有递增 iterations
```

## 修复后代码
```python
# workflows/edges.py
def should_search_more(state: ResearchState) -> Literal["continue", "proceed"]:
    sufficient = state.get("sufficient", False)

    # 使用 selected_papers 而不是 found_papers 判断
    selected_count = len(state.get("selected_papers", []))
    target = state.get("plan", {}).target_paper_count if state.get("plan") else 15

    # 添加搜索次数限制，避免无限循环
    iterations = state.get("iterations", 0)
    max_search_iterations = 3  # 最多搜索 3 次

    decision = "proceed" if sufficient or selected_count >= target or iterations >= max_search_iterations else "continue"
    return decision

# workflows/nodes.py - filter_node
# 递增迭代计数（每次过滤后）
iterations = state.get("iterations", 0) + 1

return {
    "selected_papers": selected,
    "sufficient": sufficient,
    "iterations": iterations,  # 递增迭代计数
    "messages": [AIMessage(content=f"已选择 {len(selected)} 篇论文")],
}
```

## 修复方式

* 修改 `should_search_more` 使用 `selected_papers` 数量而非 `found_papers`
* 添加 `max_search_iterations = 3` 次数上限，防止无限循环
* 在 `filter_node` 中递增 `iterations` 计数器
* 优化 `search_node` 支持查询变体（survey、review、tutorial）增加获取新论文的可能性

---

# Bug 008

## Bug 原因
搜索策略存在根本性问题：采用"必须达到目标数量"的逻辑，但每次搜索结果高度重叠，导致无限循环。同时每次搜索使用相同或相似的查询词，无法获取多样化的论文。

## 修复策略变更

**从"追求目标数量"改为"固定搜索次数"**

| 修复前 | 修复后 |
|-------|-------|
| 必须达到 15-20 篇才停止 | 最多搜索 5 次，接受实际结果 |
| 查询变体：简单加 survey/review | 用 LLM 生成多样化搜索词 |
| 每次检查 sufficient 标志 | 纯次数限制，5 次后强制停止 |

## 修复前代码
```python
# workflows/edges.py
def should_search_more(state: ResearchState) -> Literal["continue", "proceed"]:
    selected_count = len(state.get("selected_papers", []))
    target = state.get("plan", {}).target_paper_count if state.get("plan") else 15
    iterations = state.get("iterations", 0)
    max_search_iterations = 3

    # 必须达到目标或达到上限
    decision = "proceed" if sufficient or selected_count >= target or iterations >= max_search_iterations else "continue"
```

## 修复后代码
```python
# workflows/edges.py
def should_search_more(state: ResearchState) -> Literal["continue", "proceed"]:
    iterations = state.get("iterations", 0)
    max_search_iterations = 5  # 最多搜索 5 次

    # 纯次数限制：达到上限后停止，接受实际结果
    decision = "proceed" if iterations >= max_search_iterations else "continue"
```

## 修复方式

### 1. workflows/edges.py
- `should_search_more` 改为纯次数限制，移除论文数量判断

### 2. workflows/nodes.py - filter_node
- 移除 `sufficient` 判断，接受实际找到的所有论文
- 不再截断到 `target_count`

### 3. workflows/nodes.py - search_node
- 移除手动添加查询变体的逻辑
- 改为使用 `plan.search_queries` 中的查询词

### 4. workflows/nodes.py - reflection_node
- 用 LLM 生成新的搜索词
- 将新搜索词添加到 `plan.search_queries`
- 更新 prompts/reflection.py 强调生成多样化搜索词

### 5. prompts/reflection.py
- 重写提示词，强调固定搜索次数策略
- 添加搜索词生成策略指导（同义词、特定方向、综述类型等）

---

# Bug 009 - search_node 未指定数据源导致免费数据源不被调用

## Bug 原因
`workflows/nodes.py` 的 `search_node` 函数调用 `CombinedSearchTool.run()` 时未指定 `source` 参数，由于 `SearchPapersInput` 的默认值为 `"arxiv"`，导致只搜索 Arxiv 数据源，免费数据源（OpenAlex、PubMed、Crossref、CORE、DataCite）永远不会被调用。

## 修复前代码
```python
# workflows/nodes.py - search_node
papers = await CombinedSearchTool.run(
    SearchPapersInput(
        query=search_query,
        max_results=config.agent.papers_per_search,
        # 缺少 source 参数，默认为 "arxiv"
    )
)
```

## 修复后代码
```python
# workflows/nodes.py - search_node
papers = await CombinedSearchTool.run(
    SearchPapersInput(
        query=search_query,
        max_results=config.agent.papers_per_search,
        source="all_free",  # 使用所有免费数据源
    )
)
```

## 修复方式
* 在 `SearchPapersInput` 中添加 `source="all_free"` 参数
* `CombinedSearchTool.run()` 检查到 `source` 为 `"all_free"` 时会调用免费数据源工具
* 修改位置：`workflows/nodes.py` 第 244-249 行

---

# Feature 001 - AI 智能查询扩展与增强去重

## 功能说明

为解决论文搜索中的重复问题，实现了基于 AI 的查询扩展和严格去重机制。

## 新增文件

### 1. `tools/query_expansion.py`
- `QueryExpansionTool`: 使用 LLM 生成多样化搜索词
- 支持多种扩展策略：同义词、子方向、综述类、方法特定、应用场景

### 2. `prompts/query_expansion.py`
- `QUERY_EXPANSION_PROMPT`: 专门设计的查询扩展提示词
- 指导 LLM 生成 5-8 个不同策略的搜索词

### 3. `utils/deduplication.py`
- `PaperDeduplicator`: 多层级去重器
  - Level 1: 精确 ID 去重
  - Level 2: 签名去重（标题 + 作者 + 年份）
  - Level 3: 模糊标题去重（Levenshtein 相似度）

## 修改文件

### 1. `tools/search.py`
- 导入 `PaperDeduplicator`
- 替换 `CombinedSearchTool._deduplicate_papers()` 使用新去重逻辑

### 2. `workflows/nodes.py`
- 新增 `query_expansion_node`: 调用 QueryExpansionTool 生成扩展查询
- 修改 `planner_node`: 返回 `next_action: "query_expansion"`
- 修改 `search_node`: 使用 PaperDeduplicator 和会话内 seen_paper_signatures

### 3. `state/models.py`
- 添加 `seen_paper_signatures: set[str]` - 会话内已见论文签名
- 添加 `dedup_stats: dict[str, Any]` - 去重统计信息

### 4. `utils/config.py`
- 添加 `enable_query_expansion: bool = True`
- 添加 `max_expanded_queries: int = 6`
- 添加 `fuzzy_dedup_threshold: float = 0.9`
- 添加 `enable_cross_source_dedup: bool = True`

### 5. `workflows/graph.py`
- 添加 `query_expansion` 节点
- 更新边：planner → query_expansion → search

## 工作流变化

```
原流程: planner → search → filter → ...

新流程: planner → query_expansion → search → filter → ...
          ↓            ↓
      生成基础扩展   使用扩展词搜索
      (AI 扩展)     (严格去重+历史)
```

---

# Bug 010 - 论文相关性判断缺失导致返回不相关论文

## Bug 原因
`filter_node` 只按引用次数排序论文，完全缺少基于研究主题的语义相关性判断，导致高引用但不相关的论文被选中。

## 修复前代码
```python
# workflows/nodes.py - filter_node
async def filter_node(state: ResearchState) -> dict[str, Any]:
    """过滤节点 - 选择最相关的论文。"""
    found_papers = state.get("found_papers", [])

    # 只按引用次数排序，没有相关性判断
    selected = sorted(
        found_papers,
        key=lambda p: p.citation_count or 0,
        reverse=True,
    )

    return {
        "selected_papers": selected,
        "sufficient": False,
        "iterations": iterations,
        "messages": [AIMessage(content=f"已选择 {len(selected)} 篇论文进行深入分析")],
    }
```

## 修复后代码
```python
# utils/similarity.py (新建)
def rank_papers_by_relevance(
    query: str,
    papers: list[Paper],
    memory_system,
) -> list[tuple[Paper, float]]:
    """按语义相似度对论文排序。"""
    query_embedding = memory_system.embed(query)
    results = []

    for paper in papers:
        paper_text = compute_paper_text(paper)
        paper_embedding = memory_system.embed(paper_text)
        similarity = 1 - cosine(query_embedding, paper_embedding)
        results.append((paper, float(similarity)))

    results.sort(key=lambda x: x[1], reverse=True)
    return results

# workflows/nodes.py - filter_node (修改后)
async def filter_node(state: ResearchState) -> dict[str, Any]:
    """过滤节点 - 选择最相关的论文。"""
    found_papers = state.get("found_papers", [])
    memory_system = state.get("memory_system")
    config_obj = state.get("config") or config.agent

    # 获取语义过滤配置
    enable_semantic = getattr(config_obj, 'enable_semantic_filtering', True)
    sem_weight = getattr(config_obj, 'semantic_relevance_weight', 0.7)
    cit_weight = getattr(config_obj, 'citation_count_weight', 0.3)
    min_threshold = getattr(config_obj, 'min_relevance_threshold', 0.3)

    selected = found_papers

    # 使用语义相似度过滤 + 混合排序
    if enable_semantic and memory_system and found_papers:
        query = state["task"].query
        ranked = rank_papers_by_relevance(query, found_papers, memory_system)

        # 过滤低相关性论文
        filtered = [(p, s) for p, s in ranked if s >= min_threshold]

        if filtered:
            # 混合排序：70% 相似度 + 30% 引用数
            def combined_score(item):
                paper, similarity = item
                cit_norm = normalize_citation(paper.citation_count)
                return sem_weight * similarity + cit_weight * cit_norm

            filtered.sort(key=combined_score, reverse=True)
            selected = [p for p, _ in filtered]

    return {
        "selected_papers": selected,
        "sufficient": False,
        "iterations": iterations,
        "messages": [AIMessage(content=f"已选择 {len(selected)} 篇论文进行深入分析")],
    }
```

## 修复方式

### 新增文件
1. **`utils/similarity.py`**: 语义相似度计算工具模块
   - `rank_papers_by_relevance()`: 按语义相似度排序论文
   - `normalize_citation()`: 对数归一化引用次数
   - `compute_paper_text()`: 生成论文嵌入文本
   - `filter_by_relevance()`: 按阈值过滤论文

### 修改文件
1. **`workflows/nodes.py` - filter_node**:
   - 添加语义相似度计算和混合排序（70% 相似度 + 30% 引用数）
   - 过滤低于阈值（默认 0.3）的论文

2. **`state/models.py` - ResearchState**:
   - 添加 `memory_system: Any | None` 字段
   - 添加 `config: Any | None` 字段

3. **`utils/config.py` - AgentConfig**:
   - `enable_semantic_filtering: bool = True`
   - `semantic_relevance_weight: float = 0.7`
   - `citation_count_weight: float = 0.3`
   - `min_relevance_threshold: float = 0.3`

4. **`agents/researcher.py`**:
   - 在 `initial_state` 中添加 `memory_system` 和 `config`
   - 添加 `seen_paper_signatures` 和 `dedup_stats` 初始化

5. **`prompts/planner.py`**:
   - 添加"搜索词生成指南"强调精确关键词和避免歧义

6. **`prompts/reflection.py`**:
   - 添加"论文相关性分析"评估当前结果
   - 添加"基于相关性调整策略"指导新查询生成

---

# Bug 011 - 论文总结 LLM 调用失败导致只有标题无摘要内容

## Bug 原因
`SummarizePaperTool._get_llm()` 方法中，当使用 Anthropic provider 时错误地传递了 `base_url` 参数。`ChatAnthropic` 类不支持 `base_url` 参数（而 `ChatOpenAI` 支持），导致 LLM 初始化失败，异常处理返回空的总结内容。

## 修复前代码
```python
# tools/summarization.py
@classmethod
def _get_llm(cls):
    """获取 LLM 实例。"""
    if config.llm.provider == "anthropic":
        return ChatAnthropic(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
            base_url=config.llm.base_url,  # ❌ ChatAnthropic 不支持此参数
        )
    # ...
```

## 修复后代码
```python
# tools/summarization.py
@classmethod
def _get_llm(cls):
    """获取 LLM 实例。"""
    if config.llm.provider == "anthropic":
        # ChatAnthropic 不支持 base_url 参数
        return ChatAnthropic(
            model=config.llm.model,
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
            api_key=config.llm.get_api_key(),
            # 移除 base_url 参数
        )
    # ...
```

## 修复方式

1. **移除 Anthropic 的 base_url 参数**:
   - `ChatAnthropic` 不支持 `base_url` 参数
   - 只对 `ChatOpenAI` 使用 `base_url`（DeepSeek 等兼容 OpenAI API 的服务）

2. **改进异常处理日志**:
   - 添加 `exc_info=True` 记录完整堆栈跟踪
   - 统一异常处理返回的格式与正常情况一致

3. **改进空摘要处理**:
   - 在 `read_node` 和异常处理中，当 abstract 为空时显示"暂无摘要"

## 相关文件

- `tools/summarization.py` - 修复 `_get_llm()` 方法和异常处理
- `workflows/nodes.py` - 改进 `read_node` 空摘要处理

---

# Bug 012 - 免费数据源搜索不返回论文摘要

## Bug 原因

### 问题 1：PubMed esummary 不包含摘要
`PubmedSearchTool` 只使用了 `esummary.fcgi` 接口，该接口不返回摘要。代码注释提到需要用 `efetch` 但未实现。

### 问题 2：OpenAlex 倒排索引重建错误
`OpenAlexSearchTool` 对 `abstract_inverted_index` 的重建逻辑错误：
```python
# 错误：只收集单词，丢失位置信息
words = set()
for word, positions in abstract.items():
    words.add(word)
abstract_str = " ".join(sorted(words))  # 无意义的单词列表
```

## 修复前代码

```python
# tools/free_sources.py - PubmedSearchTool
paper = Paper(
    id=pmid,
    title=article.get("title", ""),
    authors=authors,
    abstract="",  # ❌ esummary 不包含摘要
    ...
)

# tools/free_sources.py - OpenAlexSearchTool
if abstract and isinstance(abstract, dict):
    words = set()
    for word, positions in abstract.items():
        words.add(word)
    abstract_str = " ".join(sorted(words))  # ❌ 错误的重建逻辑
```

## 修复后代码

```python
# tools/free_sources.py - PubmedSearchTool
# 第二步：使用 efetch 获取完整记录（包含摘要）
fetch_url = f"{cls.PUBMED_API}/efetch.fcgi"
fetch_params = {
    "db": "pubmed",
    "id": ",".join(pmids),
    "retmode": "xml",
}
# 解析 XML 提取摘要
import xml.etree.ElementTree as ET
for article in root.findall(".//PubmedArticle"):
    abstract_elem = article.find(".//Abstract/AbstractText")
    # 提取多段落摘要...
    abstracts[pmid] = abstract

paper = Paper(
    ...
    abstract=abstracts.get(pmid, ""),  # ✅ 使用 efetch 获取的摘要
)

# tools/free_sources.py - OpenAlexSearchTool
if abstract and isinstance(abstract, dict):
    word_positions = {}
    for word, positions in abstract.items():
        for pos in positions:
            word_positions[pos] = word  # ✅ 正确重建位置索引
    if word_positions:
        sorted_positions = sorted(word_positions.keys())
        abstract_str = " ".join(word_positions[pos] for pos in sorted_positions)
```

## 修复方式

1. **PubMed 添加 efetch 调用**:
   - 在 `esummary` 之前调用 `efetch.fcgi` 获取完整 XML 记录
   - 使用 `xml.etree.ElementTree` 解析 XML 提取 `Abstract/AbstractText`
   - 处理多段落摘要和带标签的摘要结构

2. **OpenAlex 修复倒排索引重建**:
   - 正确处理 `{word: [pos1, pos2, ...]}` 结构
   - 建立 `{position: word}` 映射
   - 按位置排序重建原始文本

## 相关文件

- `tools/free_sources.py` - 修复 `PubmedSearchTool` 和 `OpenAlexSearchTool`

---

# Bug 013 - ComparePapersTool 重复调用 LLM 浪费结果

## Bug 原因
`ComparePapersTool.run()` 方法获取 LLM 返回的 `comparison_text` 后，调用 `_parse_comparison(input)` 时没有传入该文本，导致 `_parse_comparison()` 内部重新调用 LLM 获取相同内容，第一次调用结果被浪费。

## 修复前代码
```python
# tools/comparison.py
try:
    response = await llm.ainvoke(messages)
    comparison_text = response.content  # 获取了结果

    return cls._parse_comparison(input)  # ❌ 没有传入 comparison_text

# _parse_comparison 方法内部
def _parse_comparison(cls, input: ComparePapersInput) -> PaperComparison:
    # ...
    if input.summaries or input.papers:
        llm = cls._get_llm()
        response = llm.invoke(messages)  # 重新调用 LLM
        comparison_text = response.content
```

## 修复后代码
```python
# tools/comparison.py
try:
    response = await llm.ainvoke(messages)
    comparison_text = response.content

    return cls._parse_comparison(input, comparison_text)  # ✅ 传入结果

# _parse_comparison 方法
def _parse_comparison(cls, input: ComparePapersInput, comparison_text: str = "") -> PaperComparison:
    # 如果没有提供对比文本，则调用 LLM 生成
    if not comparison_text and (input.summaries or input.papers):
        # 只在必要时调用 LLM
        response = llm.invoke(messages)
        comparison_text = response.content
```

## 修复方式

* 修改 `_parse_comparison` 方法签名，添加可选的 `comparison_text` 参数
* `run` 方法调用时传入已获取的 `comparison_text`
* `comparison_text` 参数保留默认值 `""`，确保单独调用时仍可工作

---

# Bug 014 - should_compare 路由逻辑导致 summarize 节点被跳过

## Bug 原因

`should_compare` 路由函数只检查 `processed_papers` 数量，当数量 >= 2 时直接返回 "compare"，导致 `read_node` 创建的基础总结（只有标题和摘要）没有经过 `summarize_node` 的 LLM 详细总结，直接进入对比阶段。

## 修复前代码

```python
# workflows/edges.py
def should_compare(state: ResearchState) -> Literal["summarize", "compare"]:
    processed_count = len(state.get("processed_papers", {}))

    # 如果已有足够的总结，可以进行对比
    decision = "compare" if processed_count >= 2 else "summarize"
    # ❌ 只检查数量，read_node 创建的基础总结也会被视为"已处理"
    return decision
```

## 修复后代码

```python
# workflows/edges.py
def should_compare(state: ResearchState) -> Literal["summarize", "compare"]:
    processed_papers = state.get("processed_papers", {})

    # 检查是否所有论文都已详细总结
    # 如果有任何论文的 methodology 为空，说明还需要总结
    needs_summary = any(
        not s.methodology for s in processed_papers.values()
    )

    decision = "summarize" if needs_summary else "compare"
    # ✅ 检查总结内容的完整性，而非只检查数量
    return decision
```

## 修复方式

* 修改 `should_compare` 路由函数，检查论文总结的 `methodology` 字段是否为空
* `read_node` 创建的基础总结 `methodology=""`，会触发 `summarize_node`
* `summarize_node` 执行后 `methodology` 有内容，才会进入 `compare` 节点

## 相关文件

- `workflows/edges.py` - 修复 `should_compare` 路由函数

---

# Bug 015 - 前端输入后端无响应（WebSocket 连接时序问题）

## Bug 原因

前端 App.tsx 中 `handleSend` 函数的执行顺序导致 WebSocket 消息发送时连接尚未建立：
1. 创建任务获取 `task_id`
2. 设置 `currentSessionId`（触发 WebSocket 连接）
3. 立即调用 `send()` 发送消息（此时连接可能还在建立中）

此外，`useWebSocket` hook 没有返回连接状态，导致无法判断连接是否就绪。

## 修复前代码

```typescript
// find_agent/web/frontend/src/App.tsx
const handleSend = async (query: string) => {
  addMessage({ id: generateId(), type: "user", content: query, ... });

  try {
    setProcessing(true);
    const response = await createResearchTask({ query });
    setCurrentSessionId(response.task_id);  // 触发 WebSocket 连接

    // 立即发送，但连接可能未就绪
    send({ action: "start", query: query, max_papers: 20 });  // ❌
  } catch (error) {
    // ...
  }
};

// find_agent/web/frontend/src/hooks/useWebSocket.ts
export function useWebSocket(url: string, options: UseWebSocketOptions = {}) {
  // ... 无 isConnected 状态

  return { send, disconnect, isConnected: wsRef.current?.readyState === WebSocket.OPEN };
  // ❌ isConnected 只在调用时计算，不会响应状态变化
}
```

## 修复后代码

```typescript
// find_agent/web/frontend/src/hooks/useWebSocket.ts
export function useWebSocket(url: string, options: UseWebSocketOptions = {}) {
  const [isConnected, setIsConnected] = useState(false);  // ✅ 添加状态

  const connect = useCallback(() => {
    // ...
    ws.onopen = () => {
      console.log("WebSocket connected");
      setIsConnected(true);  // ✅ 连接时更新状态
      onOpen?.();
    };

    ws.onclose = () => {
      console.log("WebSocket closed");
      setIsConnected(false);  // ✅ 断开时更新状态
      // ...
    };
  }, [url, onMessage, onError, onClose, onOpen]);

  return { send, disconnect, isConnected };  // ✅ 返回响应式状态
}

// find_agent/web/frontend/src/App.tsx
function App() {
  const [pendingResearch, setPendingResearch] = useState<{
    query: string;
    domain?: string;
    max_papers?: number;
  } | null>(null);  // ✅ 添加待发送参数

  const { send, isConnected } = useWebSocket(
    currentSessionId ? getWebSocketUrl(currentSessionId) : "",
    { onMessage: handleWSMessage },
  );

  // ✅ 监听连接状态，连接建立后自动发送
  useEffect(() => {
    if (isConnected && pendingResearch && currentSessionId) {
      send({
        action: "start",
        query: pendingResearch.query,
        domain: pendingResearch.domain,
        max_papers: pendingResearch.max_papers || 20,
      });
      setPendingResearch(null);  // 清空待发送参数
    }
  }, [isConnected, currentSessionId, pendingResearch, send]);

  const handleSend = async (query: string) => {
    addMessage({ id: generateId(), type: "user", content: query, ... });

    try {
      setProcessing(true);
      const response = await createResearchTask({ query });
      setCurrentSessionId(response.task_id);

      // ✅ 设置待发送参数，等待连接建立后自动发送
      setPendingResearch({ query, max_papers: 20 });
    } catch (error) {
      // ...
    }
  };
}
```

## 修复方式

1. **useWebSocket Hook**:
   - 添加 `isConnected` state 响应式跟踪连接状态
   - 在 `onopen` 时设置为 `true`
   - 在 `onclose` 时设置为 `false`

2. **App.tsx**:
   - 添加 `pendingResearch` state 存储待发送的研究参数
   - 使用 `useEffect` 监听 `isConnected` 状态
   - 连接建立后自动发送待处理的研究请求

3. **URL 空值处理**:
   - 当 `url` 为空时主动断开连接
   - 防止无效的 WebSocket 连接尝试

## 相关文件

- `find_agent/web/frontend/src/hooks/useWebSocket.ts` - 添加 isConnected 状态
- `find_agent/web/frontend/src/App.tsx` - 修复 handleSend 连接时序

---

# Bug 016 - WebSocket 连接建立后立即断开

## Bug 原因

`useWebSocket` hook 的 `useEffect` 依赖数组包含了 `connect` 和 `disconnect` 函数，而这些函数通过 `useCallback` 的依赖包含了 `onMessage` 等回调。

由于 `handleWSMessage` 在 App.tsx 中每次渲染都会创建新的函数引用，导致：
1. `onMessage` 引用变化 → `connect` 函数引用变化
2. `useEffect` 检测到依赖变化，重新执行
3. cleanup 函数 `disconnect()` 被调用，断开连接
4. 然后立即调用 `connect()` 重新连接
5. 循环重复...

## 修复前代码

```typescript
// useWebSocket.ts
const connect = useCallback(() => {
  // ...
}, [url, onMessage, onError, onClose, onOpen]);  // ❌ 回调变化导致 connect 变化

const disconnect = useCallback(() => {
  // ...
}, []);

useEffect(() => {
  if (!url) {
    disconnect();
    return;
  }
  connect();
  return () => disconnect();  // ❌ 每次 cleanup 都执行
}, [connect, disconnect, url]);  // ❌ connect/disconnect 在依赖中
```

## 修复后代码

```typescript
// useWebSocket.ts
// 使用 ref 存储回调，避免 connect 函数变化
const optionsRef = useRef(options);
optionsRef.current = options;

const connect = useCallback(() => {
  // ...
  ws.onopen = () => {
    // ...
    optionsRef.current.onOpen?.();  // ✅ 使用 ref 中的回调
  };
  ws.onmessage = (event) => {
    // ...
    optionsRef.current.onMessage?.(message);  // ✅
  };
  // ...
}, [url]);  // ✅ 只依赖 url，connect 函数稳定

useEffect(() => {
  if (!url) {
    disconnect();
    return;
  }
  connect();
  return () => disconnect();
}, [url, connect, disconnect]);  // ✅ connect/disconnect 现在稳定
```

## 修复方式

1. 添加 `optionsRef` 使用 `useRef` 存储回调函数
2. `connect` 函数内部使用 `optionsRef.current` 访问最新回调
3. `connect` 的 `useCallback` 依赖数组只保留 `url`
4. 确保 `connect` 和 `disconnect` 函数引用稳定

## 相关文件

- `find_agent/web/frontend/src/hooks/useWebSocket.ts` - 使用 useRef 稳定回调引用

---

# Bug 017

## Bug 原因
`summarize_node` 函数中变量名拼写不一致：第 429 行定义 `needs_summarization`，但第 442 行错误地使用 `needs_summarize`。

## 修复前代码
```python
# workflows/nodes.py
needs_summarization = [
    (pid, next((p for p in selected_papers if p.id == pid), None))
    for pid, summary in processed_papers.items()
    if not summary.key_contributions
]

# ...

to_summarize = [(pid, paper) for pid, paper in needs_summarize[:3] if paper]  # ❌
```

## 修复后代码
```python
# workflows/nodes.py
needs_summarization = [
    (pid, next((p for p in selected_papers if p.id == pid), None))
    for pid, summary in processed_papers.items()
    if not summary.key_contributions
]

# ...

to_summarize = [(pid, paper) for pid, paper in needs_summarization[:3] if paper]  # ✅
```

## 修复方式
* 将第 442 行的 `needs_summarize` 改为 `needs_summarization`

---

# Bug 018

## Bug 原因
`WebSocketHandler.send_message()` 方法签名需要两个参数 `(task_id, message)`，但 `start_research()` 方法中所有调用都只传了一个参数，导致 `TypeError` 且消息无法发送到前端。

## 修复前代码
```python
# api/websocket/handler.py
async def send_message(self, task_id: str, message: dict[str, Any]) -> None:
    # ...

async def start_research(self, task_id: str, query: str, ...):
    await self.send_message({  # ❌ 缺少 task_id 参数
        "type": "start",
        "data": {...},
    })
```

## 修复后代码
```python
# api/websocket/handler.py
async def send_message(self, task_id: str, message: dict[str, Any]) -> None:
    # ...

async def start_research(self, task_id: str, query: str, ...):
    await self.send_message(task_id, {  # ✅ 添加 task_id 参数
        "type": "start",
        "data": {...},
    })
```

## 修复方式
* 所有 `self.send_message({...})` 调用添加 `task_id` 作为第一个参数
* 共修改 5 处：start, complete, papers, progress, cancelled, error 消息

---
