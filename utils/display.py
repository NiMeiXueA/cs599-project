"""论文信息显示工具。"""

from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from models.schemas import Paper
from utils.logger import get_logger

logger = get_logger(__name__)
console = Console()


def create_paper_table(papers: list[Paper], title: str = "论文列表") -> Table:
    """创建论文信息表格。

    Args:
        papers: 论文列表
        title: 表格标题

    Returns:
        Rich Table 对象
    """
    table = Table(title=title, title_style="bold cyan", show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim", width=3)
    table.add_column("标题", style="cyan", no_wrap=False, overflow="fold")
    table.add_column("期刊/会议", style="green", width=15)
    table.add_column("年份", style="yellow", width=6)
    table.add_column("引用", style="blue", width=6)
    table.add_column("评级", style="red", width=6)
    table.add_column("来源", style="dim", width=10)

    for idx, paper in enumerate(papers, 1):
        # 获取期刊评级（从 metadata 中）
        rating = paper.metadata.get("journal_rating", "-")
        if not rating or rating == "-":
            # 尝试获取其他评级信息
            rating = paper.metadata.get("rating", "-")

        # 来源图标
        source_icon = "🔬" if paper.source == "arxiv" else "📚" if paper.source == "semantic_scholar" else "❓"

        table.add_row(
            str(idx),
            paper.title[:60] + "..." if len(paper.title) > 60 else paper.title,
            paper.venue or "-",
            str(paper.year) if paper.year else "-",
            str(paper.citation_count) if paper.citation_count else "-",
            rating,
            f"{source_icon} {paper.source}",
        )

    return table


def create_paper_detail_panel(paper: Paper) -> Panel:
    """创建单篇论文详细信息面板。

    Args:
        paper: 论文对象

    Returns:
        Rich Panel 对象
    """
    rating = paper.metadata.get("journal_rating", "未知")
    full_text_status = "✓" if paper.metadata.get("has_full_text") else "✗"

    content = f"""[bold cyan]标题:[/bold cyan] {paper.title}

[bold green]期刊/会议:[/bold green] {paper.venue or '未知'}
[bold yellow]年份:[/bold yellow] {paper.year or '未知'}
[bold red]中科院分区:[/bold red] {rating}
[bold blue]引用次数:[/bold blue] {paper.citation_count or '未知'}

[bold]作者:[/bold] {', '.join(paper.authors[:3])}{' et al.' if len(paper.authors) > 3 else ''}

[bold dim]链接:[/bold dim] {paper.url}
[bold dim]来源:[/bold dim] {paper.source}
[bold dim]全文:[/bold dim] {full_text_status}"""

    if paper.abstract:
        abstract_preview = paper.abstract[:150] + "..." if len(paper.abstract) > 150 else paper.abstract
        content += f"\n\n[bold]摘要:[/bold] {abstract_preview}"

    return Panel(
        content,
        title=f"[bold]论文详情[/bold]",
        title_align="left",
        border_style="cyan",
    )


def log_paper_details(paper: Paper, stage: str = "reading") -> None:
    """记录论文详细信息到日志文件。

    Args:
        paper: 论文对象
        stage: 处理阶段 (reading/summarizing/comparing)
    """
    rating = paper.metadata.get("journal_rating", "未知")

    logger.info(
        f"[{stage.upper()}] {paper.title[:50]}... | "
        f"期刊: {paper.venue or 'N/A'} | "
        f"年份: {paper.year or 'N/A'} | "
        f"评级: {rating} | "
        f"引用: {paper.citation_count or 'N/A'} | "
        f"URL: {paper.url}"
    )


def display_paper_list(papers: list[Paper], title: str = "论文列表") -> None:
    """在控制台显示论文列表表格。

    Args:
        papers: 论文列表
        title: 表格标题
    """
    if not papers:
        console.print("[dim]没有论文可显示[/dim]")
        return

    table = create_paper_table(papers, title)
    console.print(table)


def display_paper_detail(paper: Paper) -> None:
    """在控制台显示单篇论文详细信息。

    Args:
        paper: 论文对象
    """
    panel = create_paper_detail_panel(paper)
    console.print(panel)


def display_processing_progress(
    current: int,
    total: int,
    paper_title: str,
    stage: str = "处理中"
) -> None:
    """显示处理进度。

    Args:
        current: 当前索引
        total: 总数
        paper_title: 论文标题
        stage: 处理阶段
    """
    progress_text = f"[{stage}] [{current}/{total}] {paper_title[:50]}..."
    console.print(f"[dim]→[/dim] {progress_text}")


def display_summary_stage(papers_count: int, with_full_text: bool = False) -> None:
    """显示总结阶段信息。

    Args:
        papers_count: 论文数量
        with_full_text: 是否使用全文
    """
    text = f"准备总结 {papers_count} 篇论文"
    if with_full_text:
        text += " [green](使用全文内容)[/green]"
    else:
        text += " [dim](使用摘要)[/dim]"

    console.print(f"[cyan]📖[/cyan] {text}")


def get_rating_style(rating: str) -> str:
    """根据评级返回样式。

    Args:
        rating: 评级字符串 (Q1/Q2/Q3/Q4/未知)

    Returns:
        样式字符串
    """
    rating_styles = {
        "Q1": "bold green",
        "Q2": "bold blue",
        "Q3": "bold yellow",
        "Q4": "bold red",
        "未知": "dim",
        "-": "dim",
    }
    return rating_styles.get(rating, "dim")


def format_rating(rating: Optional[str]) -> str:
    """格式化评级显示。

    Args:
        rating: 评级字符串

    Returns:
        格式化后的评级
    """
    if not rating:
        return "[dim]-[/dim]"
    style = get_rating_style(rating)
    return f"[{style}]{rating}[/{style}]"
