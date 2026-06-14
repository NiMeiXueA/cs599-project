# 免费学术数据源集成指南

## 概述

本项目集成了以下完全免费的学术论文数据源，无需付费即可使用：

| 数据源 | 论文数量 | 请求限制 | 主要领域 | API Key |
|--------|----------|----------|----------|---------|
| **OpenAlex** | 2.5亿+ | 无限制 | 全学科 | 可选 |
| **PubMed** | 3500万+ | 3请求/秒 | 生物医学 | 可选 |
| **Crossref** | 1.4亿+ | 50请求/秒 | 全学科 | 可选 |
| **DataCite** | 2000万+ | 无限制 | 研究数据 | 无需 |
| **CORE** | 3000万+ | 200/天（无Key） | 开放获取 | 推荐 |
| **Unpaywall** | 3000万+ | 无限制 | OA定位器 | 无需 |

---

## 详细说明

### 1. OpenAlex ⭐ 推荐

**最全面的开源学术索引**

- **论文数量**: 2.5亿+
- **请求限制**: 无限制（无API Key时建议提供邮箱）
- **优势**:
  - 完全免费，无请求限制
  - 覆盖所有学科领域
  - 包含引用关系、概念标签
  - 提供作者、机构、期刊完整元数据
- **官网**: https://openalex.org/
- **文档**: https://docs.openalex.org/

**使用示例**:
```python
from tools.free_sources import OpenAlexSearchTool, SearchPapersInput

tool = OpenAlexSearchTool()
results = await tool.run(SearchPapersInput(
    query="federated learning",
    max_results=20,
    year_range=(2020, 2024)
))
```

---

### 2. PubMed 🏥 生物医学

**美国国家医学图书馆官方数据库**

- **论文数量**: 3500万+
- **请求限制**: 无注册时3请求/秒
- **优势**:
  - 生物医学领域权威
  - 包含 MEDLINE 全部内容
  - 结构化的元数据
- **官网**: https://pubmed.ncbi.nlm.nih.gov/
- **文档**: https://www.ncbi.nlm.nih.gov/books/NBK25501/

**使用示例**:
```python
from tools.free_sources import PubmedSearchTool, SearchPapersInput

tool = PubmedSearchTool()
results = await tool.run(SearchPapersInput(
    query="cancer immunotherapy",
    max_results=20
))
```

---

### 3. Crossref 🔗 DOI注册表

**全球最大的DOI注册表**

- **论文数量**: 1.4亿+ DOI
- **请求限制**: 50请求/秒（无Key），3000/秒（有Key）
- **优势**:
  - DOI 权威来源
  - 引用数据准确
  - 支持多种文献类型
- **官网**: https://www.crossref.org/
- **文档**: https://api.crossref.org/

**使用示例**:
```python
from tools.free_sources import CrossrefSearchTool, SearchPapersInput

tool = CrossrefSearchTool()
results = await tool.run(SearchPapersInput(
    query="machine learning",
    max_results=20
))
```

---

### 4. DataCite 💾 研究数据

**学术研究数据的DOI注册机构**

- **论文数量**: 2000万+
- **请求限制**: 无限制
- **优势**:
  - 专注研究数据、数据集
  - 包含软件、书籍等
- **官网**: https://datacite.org/
- **文档**: https://api.datacite.org/

**使用示例**:
```python
from tools.free_sources import DataCiteSearchTool, SearchPapersInput

tool = DataCiteSearchTool()
results = await tool.run(SearchPapersInput(
    query="climate data",
    max_results=20
))
```

---

### 5. CORE 📖 开放获取

**全球最大的开放获取聚合器**

- **论文数量**: 3000万+ OA论文
- **请求限制**: 200/天（无Key），5000/天（有Key）
- **优势**:
  - 专注开放获取论文
  - 提供全文下载链接
  - 擅长查找免费版本
- **官网**: https://core.ac.uk/
- **文档**: https://core.ac.uk/services/api

**获取免费API Key**:
1. 访问 https://core.ac.uk/services/api
2. 注册账号并申请免费API Key
3. 设置环境变量: `API_CORE_API_KEY=your-key`

**使用示例**:
```python
from tools.free_sources import CoreSearchTool, SearchPapersInput

tool = CoreSearchTool()
results = await tool.run(SearchPapersInput(
    query="deep learning",
    max_results=20
))
```

---

### 6. Unpaywall 🔓 OA定位器

**查找论文的合法免费版本**

- **覆盖**: 3000万+ 论文
- **请求限制**: 无限制
- **优势**:
  - 通过DOI查找OA版本
  - 指向合法的免费全文
  - 浏览器插件支持
- **官网**: https://unpaywall.org/
- **文档**: https://unpaywall.org/data/api

**使用示例**:
```python
from tools.free_sources import UnpaywallTool
from tools.search import ArxivSearchTool, SearchPapersInput

# 先搜索论文
search_tool = ArxivSearchTool()
papers = await search_tool.run(SearchPapersInput(
    query="neural networks",
    max_results=10
))

# 更新开放获取链接
papers_with_oa = await UnpaywallTool.update_oa_links(papers)
```

---

## 组合搜索

### 使用 CombinedSearchTool

```python
from tools.search import CombinedSearchTool, SearchPapersInput

# 搜索所有免费数据源
tool = CombinedSearchTool()
results = await tool.run(SearchPapersInput(
    query="transformer architecture",
    max_results=30,
    source="all_free"  # 搜索所有免费数据源
))
```

### 支持的数据源选项

| 选项 | 说明 |
|------|------|
| `arxiv` | 仅 ArXiv |
| `semantic_scholar` | 仅 Semantic Scholar |
| `openalex` | 仅 OpenAlex |
| `pubmed` | 仅 PubMed |
| `crossref` | 仅 Crossref |
| `core` | 仅 CORE（需API Key） |
| `datacite` | 仅 DataCite |
| `both` | ArXiv + Semantic Scholar |
| `all_free` | 所有免费数据源 |
| `all` | 所有数据源（包括 ArXiv/Semantic Scholar） |

### 使用 search_all_free_sources 函数

```python
from tools.free_sources import search_all_free_sources

results = await search_all_free_sources(
    query="quantum computing",
    max_results=20,
    year_range=(2020, 2024),
    sources=["openalex", "crossref", "pubmed"]  # 指定数据源
)
```

---

## 环境变量配置

创建 `.env` 文件添加以下配置：

```bash
# OpenAlex（可选，提高限流）
API_OPENALEX_API_KEY=your-openalex-key

# CORE（推荐，免费申请）
API_CORE_API_KEY=your-core-key

# Crossref（可选）
API_CROSSREF_API_KEY=your-crossref-key

# PubMed（可选）
API_PUBMED_API_KEY=your-pubmed-key
```

### 获取 API Key

| 数据源 | 申请链接 | 说明 |
|--------|----------|------|
| OpenAlex | https://openalex.org/register | 免费注册，可选 |
| CORE | https://core.ac.uk/services/api | 免费申请，推荐 |
| Crossref | https://www.crossref.org/services/metadata-delivery/rest-api/ | 可选 |
| PubMed | https://www.ncbi.nlm.nih.gov/account/ | 可选 |

---

## CLI 使用

```bash
# 使用 OpenAlex 搜索
find-agent research "federated learning" --source openalex -n 20

# 使用所有免费数据源
find-agent research "deep learning" --source all_free -n 30

# 使用 PubMed 搜索生物医学论文
find-agent research "cancer immunotherapy" --source pubmed -n 20

# 指定年份范围
find-agent research "transformer" --source openalex -n 20 --year-range 2020 2024
```

---

## 最佳实践

### 1. 默认使用 OpenAlex
OpenAlex 是最全面的免费数据源，推荐作为默认选择：
- 无请求限制
- 覆盖全面
- 元数据丰富

### 2. 生物医学使用 PubMed
对于医学、生物学相关查询，优先使用 PubMed。

### 3. 查找免费全文使用 CORE
需要获取论文全文时，使用 CORE 查找开放获取版本。

### 4. 多源搜索提高覆盖率
使用 `all_free` 或 `all` 选项组合多个数据源，提高论文覆盖率。

### 5. 使用 Unpaywall 定位 OA 版本
搜索到论文后，使用 Unpaywall 查找可能的开放获取版本。

---

## 配额限制汇总

| 数据源 | 无API Key | 有API Key |
|--------|-----------|-----------|
| OpenAlex | 无限制 | 无限制 |
| PubMed | 3 req/s | 10 req/s |
| Crossref | 50 req/s | 3000 req/s |
| DataCite | 无限制 | 无限制 |
| CORE | 200/day | 5000/day |
| Unpaywall | 无限制 | 无限制 |

---

## 故障排查

### CORE 搜索被跳过
- 检查是否配置了 `API_CORE_API_KEY`
- CORE 无 API Key 时每日只允许 200 个请求

### PubMed 结果无摘要
- PubMed 的 esummary API 不包含摘要
- 需要额外调用 efetch 获取完整摘要（暂未实现）

### OpenAlex 摘要不完整
- OpenAlex 存储倒排索引摘要
- 可能不如原始摘要完整

---

## 参考链接

- [OpenAlex 文档](https://docs.openalex.org/)
- [PubMed E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25501/)
- [Crossref REST API](https://api.crossref.org/)
- [DataCite REST API](https://api.datacite.org/)
- [CORE API](https://core.ac.uk/services/api)
- [Unpaywall API](https://unpaywall.org/data/api)
