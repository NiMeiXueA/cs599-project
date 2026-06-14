"""工具模块。"""

from tools.base import BaseTool, BaseToolInput
from tools.citation import BatchCitationTool, CitationQueryTool, get_citation_tools
from tools.comparison import ComparePapersTool, get_comparison_tools
from tools.memory_ops import (
    ClearMemoryTool,
    RetrieveMemoryTool,
    SaveMemoryTool,
    get_memory_tools,
)
from tools.reading import BatchGetPaperDetailsTool, GetPaperDetailsTool, get_reading_tools
from tools.rating import BatchJournalRatingTool, JournalRatingTool, get_rating_tools
from tools.free_sources import (
    CoreSearchTool,
    CrossrefSearchTool,
    DataCiteSearchTool,
    OpenAlexSearchTool,
    PubmedSearchTool,
    UnpaywallTool,
    get_free_source_tools,
    search_all_free_sources,
)
from tools.search import (
    ArxivSearchTool,
    CombinedSearchTool,
    SemanticScholarSearchTool,
    get_search_tools,
)
from tools.summarization import BatchSummarizeTool, SummarizePaperTool, get_summarization_tools

# 所有工具类
ALL_TOOLS = [
    *get_search_tools(),
    *get_reading_tools(),
    *get_summarization_tools(),
    *get_comparison_tools(),
    *get_memory_tools(),
    *get_rating_tools(),
    *get_citation_tools(),
]

__all__ = [
    "BaseTool",
    "BaseToolInput",
    "ALL_TOOLS",
    "get_search_tools",
    "get_reading_tools",
    "get_summarization_tools",
    "get_comparison_tools",
    "get_memory_tools",
    "get_rating_tools",
    "get_citation_tools",
    "get_free_source_tools",
    "search_all_free_sources",
    "ArxivSearchTool",
    "SemanticScholarSearchTool",
    "CombinedSearchTool",
    "OpenAlexSearchTool",
    "PubmedSearchTool",
    "CrossrefSearchTool",
    "CoreSearchTool",
    "DataCiteSearchTool",
    "UnpaywallTool",
    "GetPaperDetailsTool",
    "BatchGetPaperDetailsTool",
    "SummarizePaperTool",
    "BatchSummarizeTool",
    "ComparePapersTool",
    "JournalRatingTool",
    "BatchJournalRatingTool",
    "CitationQueryTool",
    "BatchCitationTool",
    "SaveMemoryTool",
    "RetrieveMemoryTool",
    "ClearMemoryTool",
]
