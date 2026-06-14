"""配置管理模块。"""

from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMConfig(BaseSettings):
    """LLM 配置。"""

    model_config = SettingsConfigDict(env_prefix="LLM_")

    provider: Literal["openai", "anthropic", "deepseek"] = "deepseek"
    model: str = "deepseek-v4-flash"
    temperature: float = 0.0
    max_tokens: int = 4096
    api_key: Optional[str] = Field(default=None)
    base_url: Optional[str] = Field(default="https://api.deepseek.com")

    def get_api_key(self) -> str:
        """获取 API Key，支持多种来源。

        Returns:
            API Key 字符串

        Raises:
            ValueError: 当找不到 API Key 时
        """
        if self.api_key:
            return self.api_key

        import os

        key = os.getenv(
            "OPENAI_API_KEY" if self.provider == "openai"
            else "ANTHROPIC_API_KEY" if self.provider == "anthropic"
            else "DEEPSEEK_API_KEY"
        )
        if not key:
            key = os.getenv("LLM_API_KEY")

        if not key:
            raise ValueError(
                f"LLM API key not found. Set LLM_API_KEY or "
                f"{self.provider.upper()}_API_KEY environment variable."
            )
        return key


class MilvusConfig(BaseSettings):
    """Milvus 配置。"""

    model_config = SettingsConfigDict(env_prefix="MILVUS_")

    uri: str = "./data/milvus.db"
    token: Optional[str] = None
    collection_name: str = "research_papers"
    embedding_dim: int = 768
    index_type: str = "HNSW"
    metric_type: str = "COSINE"
    index_params: dict = Field(default_factory=lambda: {"M": 16, "efConstruction": 256})


class EmbeddingConfig(BaseSettings):
    """嵌入模型配置。"""

    model_config = SettingsConfigDict(env_prefix="EMBEDDING_")

    model: str = "BAAI/bge-base-en-v1.5"
    cache_folder: Optional[str] = None


class APIConfig(BaseSettings):
    """论文搜索 API 配置。"""

    model_config = SettingsConfigDict(env_prefix="API_")

    arxiv_max_results: int = 100
    semantic_scholar_max_results: int = 100
    request_timeout: int = 30
    rate_limit_delay: float = 1.0
    # 期刊分区和引用 API 配置
    fenqubiao_api_key: Optional[str] = Field(default=None, description="中科院分区表 API Key")
    openalex_api_key: Optional[str] = Field(default=None, description="OpenAlex API Key（可选，提高限流）")
    core_api_key: Optional[str] = Field(default=None, description="CORE API Key（免费申请）")
    crossref_api_key: Optional[str] = Field(default=None, description="Crossref API Key（可选，提高限流）")
    pubmed_api_key: Optional[str] = Field(default=None, description="PubMed API Key（可选，提高限流）")
    citation_cache_ttl: int = Field(default=86400, description="引用缓存时间(秒)")
    rating_cache_ttl: int = Field(default=2592000, description="评级缓存时间(秒)")


class AgentConfig(BaseSettings):
    """代理配置。"""

    model_config = SettingsConfigDict(env_prefix="AGENT_")

    max_iterations: int = 10
    target_papers: int = 15
    papers_per_search: int = 4
    reflection_threshold: float = 0.7
    enable_reflection: bool = True
    # PDF 下载配置
    enable_pdf_download: bool = Field(default=False, description="是否启用 PDF 下载")
    pdf_save_dir: str = Field(default="./data/pdfs", description="PDF 保存目录")
    # 期刊评级配置
    enable_journal_rating: bool = Field(default=True, description="是否查询期刊评级")
    # 查询扩展配置
    enable_query_expansion: bool = Field(default=True, description="是否启用 AI 查询扩展")
    max_expanded_queries: int = Field(default=6, description="最大扩展查询数量")
    expansion_strategy: Literal["comprehensive", "focused", "survey"] = Field(
        default="comprehensive", description="查询扩展策略"
    )
    # 去重配置
    fuzzy_dedup_threshold: float = Field(default=0.9, description="模糊标题匹配阈值 (0-1)")
    enable_cross_source_dedup: bool = Field(default=True, description="是否启用跨数据源去重")
    # 语义相关性过滤配置
    enable_semantic_filtering: bool = Field(default=True, description="是否启用语义相似度过滤")
    semantic_relevance_weight: float = Field(default=0.7, ge=0, le=1, description="语义相似度权重 (0-1)")
    citation_count_weight: float = Field(default=0.3, ge=0, le=1, description="引用次数权重 (0-1)")
    min_relevance_threshold: float = Field(default=0.3, ge=0, le=1, description="最低相似度阈值")


class LoggingConfig(BaseSettings):
    """日志配置。"""

    model_config = SettingsConfigDict(env_prefix="LOG_")

    level: str = "INFO"
    format: str = "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
    rotation: str = "100 MB"
    retention: str = "30 days"
    log_dir: Path = Field(default_factory=lambda: Path("./data/logs"))
    show_thinking: bool = Field(default=True, validation_alias="SHOW_THINKING")  # 显示模型思考过程，通过 SHOW_THINKING=1 开启


class Config:
    """全局配置。"""

    _instance: Optional["Config"] = None

    def __new__(cls) -> "Config":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, "_initialized"):
            self.llm = LLMConfig()
            self.milvus = MilvusConfig()
            self.embedding = EmbeddingConfig()
            self.api = APIConfig()
            self.agent = AgentConfig()
            self.logging = LoggingConfig()
            self._initialized = True

    @classmethod
    def reset(cls) -> None:
        """重置配置单例。"""
        cls._instance = None


# 全局配置实例
config = Config()
