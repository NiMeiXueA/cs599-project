"""日志系统模块。"""

import sys
from pathlib import Path
from typing import Optional

from loguru import logger as _logger

from utils.config import config


def setup_logger(
    log_level: Optional[str] = None,
    log_file: Optional[Path] = None,
    rotation: Optional[str] = None,
    retention: Optional[str] = None,
) -> None:
    """配置日志系统。

    Args:
        log_level: 日志级别
        log_file: 日志文件路径
        rotation: 日志轮转设置
        retention: 日志保留时间
    """
    # 移除默认处理器
    _logger.remove()

    # 控制台输出
    _logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level=log_level or config.logging.level,
        colorize=True,
    )

    # 文件输出
    log_dir = config.logging.log_dir
    log_dir.mkdir(parents=True, exist_ok=True)

    log_path = log_file or (log_dir / "find-agent.log")
    _logger.add(
        log_path,
        format=config.logging.format,
        level=log_level or config.logging.level,
        rotation=rotation or config.logging.rotation,
        retention=retention or config.logging.retention,
        compression="zip",
        enqueue=True,
        backtrace=True,
        diagnose=True,
    )


def get_logger(name: str):
    """获取指定名称的 logger。

    Args:
        name: logger 名称，通常使用 __name__

    Returns:
        logger 实例
    """
    return _logger.bind(name=name)


# 初始化日志系统
_logger.configure(
    handlers=[
        {
            "sink": sys.stderr,
            "format": "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
            "level": config.logging.level,
            "colorize": True,
        },
        {
            "sink": config.logging.log_dir / "find-agent.log",
            "format": config.logging.format,
            "level": config.logging.level,
            "rotation": config.logging.rotation,
            "retention": config.logging.retention,
            "compression": "zip",
            "enqueue": True,
        },
    ]
)

# 导出 logger
logger = _logger
