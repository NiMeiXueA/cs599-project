"""异步辅助函数模块。"""

import asyncio
from collections.abc import AsyncIterator, Coroutine
from contextlib import asynccontextmanager
from typing import Any, Callable, TypeVar

T = TypeVar("T")


async def gather_with_concurrency(
    *coroutines: Coroutine[Any, None, T],
    max_concurrency: int = 10,
) -> list[T]:
    """并发执行协程，限制最大并发数。

    Args:
        *coroutines: 要执行的协程
        max_concurrency: 最大并发数

    Returns:
        协程执行结果列表
    """
    semaphore = asyncio.Semaphore(max_concurrency)

    async def run_with_semaphore(coro: Coroutine[Any, None, T]) -> T:
        async with semaphore:
            return await coro

    return await asyncio.gather(*(run_with_semaphore(c) for c in coroutines))


async def batch_process(
    items: list[T],
    process_fn: Callable,
    batch_size: int = 10,
) -> list[Any]:
    """分批处理列表项。

    Args:
        items: 要处理的项目列表
        process_fn: 异步处理函数
        batch_size: 每批处理数量

    Returns:
        处理结果列表
    """
    results = []
    for i in range(0, len(items), batch_size):
        batch = items[i : i + batch_size]
        batch_results = await gather_with_concurrency(*[process_fn(item) for item in batch])
        results.extend(batch_results)
    return results


@asynccontextmanager
async def timeout_context(seconds: float):
    """超时上下文管理器。

    Args:
        seconds: 超时秒数
    """
    try:
        async with asyncio.timeout(seconds):
            yield
    except TimeoutError:
        raise


async def retry_with_backoff(
    fn: Callable[[], Coroutine[Any, None, T]],
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
) -> T:
    """带退避的重试机制。

    Args:
        fn: 要重试的异步函数
        max_retries: 最大重试次数
        base_delay: 基础延迟秒数
        max_delay: 最大延迟秒数

    Returns:
        函数执行结果

    Raises:
        Exception: 重试耗尽后抛出最后一次异常
    """
    last_exception = None
    for attempt in range(max_retries + 1):
        try:
            return await fn()
        except Exception as e:
            last_exception = e
            if attempt < max_retries:
                delay = min(base_delay * (2**attempt), max_delay)
                await asyncio.sleep(delay)

    raise last_exception


async def async_generator_to_list(async_gen: AsyncIterator[T]) -> list[T]:
    """将异步生成器转换为列表。

    Args:
        async_gen: 异步生成器

    Returns:
        元素列表
    """
    return [item async for item in async_gen]
