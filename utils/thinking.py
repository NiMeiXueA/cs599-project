"""思考过程日志模块。"""

from loguru import logger

from utils.config import config


def log_thinking(stage: str, content: str) -> None:
    """输出思考过程日志（仅控制台，仅当开关开启时）。

    Args:
        stage: 思考阶段名称（如 "Planner", "Search"）
        content: 思考内容
    """
    if not config.logging.show_thinking:
        return

    # 使用简洁格式，缩进显示
    logger.opt(colors=True).info(f"  <dim>💭 {stage}:</dim> {content}")


def log_decision(stage: str, decision: str, reason: str = "") -> None:
    """输出决策过程日志。

    Args:
        stage: 当前节点/阶段名称
        decision: 决策结果
        reason: 决策原因（可选）
    """
    if not config.logging.show_thinking:
        return

    if reason:
        logger.opt(colors=True).info(f"  <dim>🔀 {stage} → {decision}</dim> <dim>({reason})</dim>")
    else:
        logger.opt(colors=True).info(f"  <dim>🔀 {stage} → {decision}</dim>")
