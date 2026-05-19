from __future__ import annotations
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()


def print_header(text: str) -> None:
    console.print(Panel(f"[bold cyan]{text}[/bold cyan]"))


def print_success(text: str) -> None:
    console.print(f"[bold green]✓[/bold green] {text}")


def print_error(text: str) -> None:
    console.print(f"[bold red]✗[/bold red] {text}")


def print_info(text: str) -> None:
    console.print(f"[dim]→[/dim] {text}")


def print_visit_table(visits: list[dict], limit: int = 20) -> None:
    table = Table(title="Recent Visits", show_header=True, header_style="bold magenta")
    table.add_column("ID", style="dim", width=6)
    table.add_column("Title", no_wrap=False, max_width=50)
    table.add_column("URL", no_wrap=False, max_width=60)
    table.add_column("Visited", width=20)
    for v in visits[:limit]:
        table.add_row(
            str(v.get("id", "")),
            v.get("title", "")[:50],
            v.get("url", "")[:60],
            str(v.get("visited_at", ""))[:19],
        )
    console.print(table)
