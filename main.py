"""Find-Agent - 生产级研究代理系统入口。"""

import asyncio
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import typer
from rich.console import Console
from rich.panel import Panel
from rich.filesize import decimal
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.syntax import Syntax
from rich.table import Table

from agents.researcher import ResearchAgent
from memory.retrieval import MemorySystem
from utils.config import config
from utils.logger import get_logger, setup_logger

# 初始化日志
setup_logger()
logger = get_logger(__name__)
console = Console()
load_dotenv()

app = typer.Typer(
    name="find-agent",
    help="Find-Agent - 生产级学术研究代理系统",
    add_completion=False,
)


@app.command()
def research(
    query: str = typer.Argument(..., help="研究查询"),
    max_papers: int = typer.Option(20, "--max-papers", "-n", help="最大论文数"),
    domain: str | None = typer.Option(None, "--domain", "-d", help="研究领域"),
    output: str | None = typer.Option(None, "--output", "-o", help="输出文件路径"),
    stream: bool = typer.Option(False, "--stream", "-s", help="流式输出"),
) -> None:
    """执行研究任务。

    示例:
        find-agent research "Personalized Federated Learning"
        find-agent research "LLM pruning" -n 30 -o report.md
    """
    asyncio.run(_research(query, max_papers, domain, output, stream))


async def _research(
    query: str,
    max_papers: int,
    domain: str | None,
    output: str | None,
    stream: bool,
) -> None:
    """执行研究任务的异步函数。"""
    console.print(
        Panel.fit(
            f"[bold cyan]Find-Agent[/bold cyan]\n研究查询: [yellow]{query}[/yellow]",
            title="研究代理",
        )
    )

    # 创建代理
    agent = ResearchAgent(memory_system=MemorySystem())

    if stream:
        # 流式输出
        async for update in agent.astream_research(query, domain, max_papers):
            stage = update.get("stage", "unknown")
            if stage == "complete":
                console.print("[green]✓[/green] 研究完成!")
                report = update.get("report", "")
                if report and output:
                    Path(output).write_text(report, encoding="utf-8")
                    console.print(f"报告已保存到: {output}")
                elif report:
                    console.print(Syntax(report, "markdown", theme="monokai"))
            else:
                console.print(f"[dim]→[/dim] {stage}...")
    else:
        # 带进度条的输出
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("研究进行中...", total=None)

            result = await agent.research(
                query=query,
                domain=domain,
                max_papers=max_papers,
            )

            progress.update(task, completed=True)

            if result.get("success"):
                console.print(f"[green]✓[/green] 研究完成!")
                console.print(f"  - 找到论文: {result['papers_found']} 篇")
                console.print(f"  - 处理论文: {result['papers_processed']} 篇")
                console.print(f"  - 迭代次数: {result['iterations']}")
                console.print(f"  - 耗时: {result['duration']:.1f}秒")

                report = result.get("report", "")
                if output and report:
                    Path(output).write_text(report, encoding="utf-8")
                    console.print(f"\n报告已保存到: [cyan]{output}[/cyan]")
                elif report:
                    console.print("\n" + "=" * 50)
                    console.print(Syntax(report[:2000], "markdown", theme="monokai"))
                    console.print("...")
                    console.print("=" * 50)
            else:
                console.print(f"[red]✗[/red] 研究失败: {result.get('error', 'Unknown error')}")
                sys.exit(1)


@app.command()
def stats() -> None:
    """显示统计信息。"""
    asyncio.run(_stats())


async def _stats() -> None:
    """显示统计信息的异步函数。"""
    console.print(Panel.fit("[bold cyan]Find-Agent 统计[/bold cyan]", title="统计"))

    memory = MemorySystem()
    stats = await memory.get_statistics()

    console.print("\n[bold]记忆系统:[/bold]")
    console.print(f"  短期消息: {stats['short_term']['message_count']}")
    console.print(f"  长期记忆: {stats['long_term_count']} 条")
    console.print(f"  情景记忆: {stats['episodic']['total_episodes']} 条")
    console.print(f"  总耗时: {stats['episodic']['total_duration_seconds']:.1f}秒")


@app.command()
def clear() -> None:
    """清除所有记忆。"""
    if typer.confirm("确定要清除所有记忆吗? 此操作不可撤销。"):
        asyncio.run(_clear())


async def _clear() -> None:
    """清除记忆的异步函数。"""
    memory = MemorySystem()
    await memory.clear_all()
    console.print("[green]✓[/green] 所有记忆已清除")


@app.command()
def web(
    host: str = typer.Option("0.0.0.0", "--host", "-H", help="监听地址"),
    port: int = typer.Option(8000, "--port", "-p", help="监听端口"),
    reload: bool = typer.Option(False, "--reload", "-r", help="自动重载（开发模式）"),
) -> None:
    """启动 Web 服务器。

    示例:
        find-agent web
        find-agent web --port 3000 --reload
    """
    import uvicorn

    console.print(
        Panel.fit(
            f"[bold cyan]Find-Agent Web[/bold cyan]\n"
            f"地址: [yellow]http://{host}:{port}[/yellow]",
            title="Web 服务",
        )
    )

    uvicorn.run(
        "api.main:app",
        host=host,
        port=port,
        reload=reload,
    )


@app.command()
def version() -> None:
    """显示版本信息。"""
    console.print("[bold cyan]Find-Agent[/bold cyan] v0.1.0")
    console.print("生产级学术研究代理系统")


@app.command()
def download_model(
    model: str = typer.Option(
        "all-MiniLM-L6-v2",
        "--model",
        "-m",
        help="模型名称"
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="强制重新下载"
    ),
    show_path: bool = typer.Option(
        False,
        "--show-path",
        "-p",
        help="仅显示缓存路径"
    ),
    hf_endpoint: str | None = typer.Option(
        None,
        "--hf-endpoint",
        "-e",
        help="HuggingFace 镜像源 (如: https://hf-mirror.com)"
    ),
) -> None:
    """下载嵌入模型到本地缓存。

    示例:
        find-agent download-model
        find-agent download-model -m BAAI/bge-base-en-v1.5
        find-agent download-model -m BAAI/bge-base-en-v1.5 --hf-endpoint https://hf-mirror.com
        find-agent download-model --show-path
    """
    asyncio.run(_download_model(model, force, show_path, hf_endpoint))


async def _download_model(model: str, force: bool, show_path: bool, hf_endpoint: str | None) -> None:
    """下载模型的异步函数。"""
    from sentence_transformers import SentenceTransformer

    # 设置镜像源
    if hf_endpoint:
        os.environ["HF_ENDPOINT"] = hf_endpoint
        console.print(f"[dim]使用镜像源: {hf_endpoint}[/dim]\n")

    cache_dir = _get_model_cache_dir(model)

    if show_path:
        _display_model_info(model, cache_dir)
        return

    console.print(
        Panel.fit(
            f"[bold cyan]Find-Agent[/bold cyan]\n模型: [yellow]{model}[/yellow]",
            title="模型下载",
        )
    )

    # 检查是否已存在
    if cache_dir.exists() and not force:
        size = _get_dir_size(cache_dir)
        console.print(f"[green]✓[/green] 模型已存在 ({decimal(size)})")
        if not typer.confirm("是否重新下载?"):
            return

    # 下载模型
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("正在下载模型...", total=None)
        try:
            SentenceTransformer(model, cache_folder=os.getenv("SENTENCE_TRANSFORMERS_HOME"))
            progress.update(task, completed=True)
        except Exception as e:
            console.print(f"[red]✗[/red] 下载失败: {e}")
            logger.error(f"Model download failed: {e}")
            sys.exit(1)

    # 验证
    console.print("[green]✓[/green] 下载完成!")


def _get_model_cache_dir(model_name: str) -> Path:
    """获取模型缓存目录路径。"""
    cache_home = os.getenv(
        "SENTENCE_TRANSFORMERS_HOME",
        os.path.join(os.path.expanduser("~"), ".cache", "sentence_transformers")
    )
    cache_path = Path(cache_home)
    model_id = model_name.replace("/", "_")
    return cache_path / model_id


def _get_dir_size(path: Path) -> int:
    """计算目录大小（字节）。"""
    total = 0
    for item in path.rglob("*"):
        if item.is_file():
            total += item.stat().st_size
    return total


def _display_model_info(model_name: str, cache_dir: Path) -> None:
    """显示模型信息。"""
    console.print(f"\n[bold]模型:[/bold] {model_name}")
    if cache_dir.exists():
        size = _get_dir_size(cache_dir)
        console.print(f"[bold]状态:[/bold] [green]已下载[/green]")
        console.print(f"[bold]路径:[/bold] {cache_dir}")
        console.print(f"[bold]大小:[/bold] {decimal(size)}")
    else:
        console.print(f"[bold]状态:[/bold] [yellow]未下载[/yellow]")
        console.print(f"[bold]预期路径:[/bold] {cache_dir}")


def cli() -> None:
    """CLI 入口点。"""
    app()


if __name__ == "__main__":
    cli()
