"""长期记忆模块 (Milvus)。"""

from pathlib import Path
from typing import Any

from pymilvus import DataType, MilvusClient
from pymilvus.exceptions import MilvusException

from memory.base import BaseMemory
from utils.config import config
from utils.logger import get_logger

logger = get_logger(__name__)


class LongTermMemory(BaseMemory):
    """长期记忆 - 使用 Milvus 向量数据库。"""

    def __init__(
        self,
        collection_name: str | None = None,
        embedding_dim: int | None = None,
    ):
        """初始化长期记忆。

        Args:
            collection_name: 集合名称
            embedding_dim: 嵌入维度
        """
        self.collection_name = collection_name or config.milvus.collection_name
        self.embedding_dim = embedding_dim or config.milvus.embedding_dim

        # 确保 data 目录存在
        Path(config.milvus.uri).parent.mkdir(parents=True, exist_ok=True)

        # 初始化 Milvus 客户端
        self.client = MilvusClient(
            uri=config.milvus.uri,
            token=config.milvus.token,
        )

        # 确保集合存在
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """确保集合存在，不存在则创建。"""
        if self.client.has_collection(self.collection_name):
            logger.debug(f"Collection '{self.collection_name}' already exists")
            return

        logger.info(f"Creating collection '{self.collection_name}'")

        schema = MilvusClient.create_schema(
            auto_id=False,
            enable_dynamic_field=True,
        )

        # 添加字段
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

        # 创建索引
        index_params = self.client.prepare_index_params()
        index_params.add_index(
            field_name="embeddings",
            index_type=config.milvus.index_type,
            metric_type=config.milvus.metric_type,
            params=config.milvus.index_params,
        )

        # 创建集合
        self.client.create_collection(
            collection_name=self.collection_name,
            schema=schema,
            index_params=index_params,
        )

        logger.info(f"Collection '{self.collection_name}' created successfully")

    async def store(
        self,
        id: str,
        content: str,
        embedding: list[float],
        metadata: dict[str, Any],
    ) -> None:
        """存储记忆到 Milvus。

        Args:
            id: 唯一标识
            content: 内容
            embedding: 向量嵌入
            metadata: 元数据
        """
        import time

        try:
            data = {
                "id": id,
                "embeddings": embedding,
                "content": content[:65535],  # 限制长度
                "timestamp": time.time(),
                **metadata,
            }

            # 检查是否已存在
            if self.client.get(self.collection_name, ids=[id]):
                # 更新现有记录
                self.client.delete(self.collection_name, ids=[id])

            self.client.insert(self.collection_name, [data])
            logger.debug(f"Stored memory: {id}")

        except MilvusException as e:
            logger.error(f"Error storing memory {id}: {e}")
            raise

    async def retrieve(
        self,
        query_embedding: list[float],
        n_results: int = 5,
    ) -> list[dict[str, Any]]:
        """从 Milvus 检索记忆。

        Args:
            query_embedding: 查询向量
            n_results: 返回结果数

        Returns:
            检索结果列表
        """
        try:
            # 确保集合已加载到内存
            self.client.load_collection(self.collection_name)
            results = self.client.search(
                collection_name=self.collection_name,
                data=[query_embedding],
                limit=n_results,
                output_fields=["content", "timestamp", "*"],
            )

            if not results or not results[0]:
                return []

            # 格式化结果
            formatted_results = []
            for result in results[0]:
                formatted_results.append({
                    "id": result.get("id"),
                    "content": result.get("entity", {}).get("content", ""),
                    "distance": result.get("distance", 0),
                    "metadata": {k: v for k, v in result.get("entity", {}).items() if k != "content"},
                })

            logger.debug(f"Retrieved {len(formatted_results)} memories")
            return formatted_results

        except MilvusException as e:
            logger.error(f"Error retrieving memories: {e}")
            return []

    async def get(self, id: str) -> dict[str, Any] | None:
        """获取特定记忆。

        Args:
            id: 唯一标识

        Returns:
            记忆内容或 None
        """
        try:
            results = self.client.get(
                collection_name=self.collection_name,
                ids=[id],
                output_fields=["*"],
            )

            if not results:
                return None

            return results[0]

        except MilvusException as e:
            logger.error(f"Error getting memory {id}: {e}")
            return None

    async def delete(self, id: str) -> bool:
        """删除记忆。

        Args:
            id: 唯一标识

        Returns:
            是否成功删除
        """
        try:
            self.client.delete(self.collection_name, ids=[id])
            logger.debug(f"Deleted memory: {id}")
            return True

        except MilvusException as e:
            logger.error(f"Error deleting memory {id}: {e}")
            return False

    async def clear(self) -> None:
        """清除所有记忆。"""
        try:
            # 删除并重新创建集合
            if self.client.has_collection(self.collection_name):
                self.client.drop_collection(self.collection_name)

            self._ensure_collection()
            logger.info(f"Cleared all memories in '{self.collection_name}'")

        except MilvusException as e:
            logger.error(f"Error clearing memories: {e}")
            raise

    async def count(self) -> int:
        """获取记忆数量。

        Returns:
            记忆条目数
        """
        try:
            stats = self.client.get_collection_stats(self.collection_name)
            return stats.get("row_count", 0)

        except MilvusException as e:
            logger.error(f"Error getting memory count: {e}")
            return 0
