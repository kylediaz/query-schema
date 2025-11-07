import os
import sys
import time
from datetime import datetime

from dotenv import load_dotenv
from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from query_schema.client import QuerySchemaClient

# Load environment variables from .env file into os.environ
load_dotenv()


def format_datetime(dt: datetime | None) -> str:
    if dt is None:
        return "Never"

    now = datetime.utcnow()
    diff = now - dt

    if diff.total_seconds() < 60:
        return "Just now"
    elif diff.total_seconds() < 3600:
        minutes = int(diff.total_seconds() / 60)
        return f"{minutes}m ago"
    elif diff.total_seconds() < 86400:
        hours = int(diff.total_seconds() / 3600)
        return f"{hours}h ago"
    else:
        days = int(diff.total_seconds() / 86400)
        return f"{days}d ago"


def get_status_style(status: str) -> str:
    status_map = {
        "synced": "green",
        "pending": "yellow",
        "error": "red",
        "syncing": "blue",
    }
    return status_map.get(status.lower(), "white")


def create_sources_table(sources: list) -> Table:
    table = Table(
        title="Query Schema - Data Sources",
        title_style="bold cyan",
        show_header=True,
        header_style="bold magenta",
        border_style="blue",
    )

    table.add_column("ID", style="cyan", no_wrap=True, width=36)
    table.add_column("Name", style="white", no_wrap=True)
    table.add_column("Type", style="blue", no_wrap=True)
    table.add_column("Status", style="white", no_wrap=True)
    table.add_column("Tables", justify="right", style="yellow")
    table.add_column("Created", style="white", no_wrap=True)
    table.add_column("Last Synced", style="white", no_wrap=True)

    for source in sources:
        status_style = get_status_style(source.status)
        status_text = Text(source.status.upper(), style=status_style)

        table.add_row(
            source.id[:8] + "...",  # Truncate ID for display
            source.name,
            source.type,
            status_text,
            str(source.table_count),
            format_datetime(source.created_at),
            format_datetime(source.last_synced_at),
        )

    return table


def create_info_panel(source_count: int, last_update: datetime) -> Panel:
    info_text = f"""
[bold]Total Sources:[/bold] {source_count}
[bold]Last Update:[/bold] {last_update.strftime("%Y-%m-%d %H:%M:%S")}
[bold]Auto-refresh:[/bold] Every 2 seconds

[dim]Press 'r' to force refresh | Press 'q' or Ctrl+C to quit[/dim]
"""
    return Panel(
        info_text.strip(),
        title="Info",
        border_style="green",
    )


def main():
    api_url = os.environ.get("API_URL", "http://localhost:8080")

    console = Console()

    try:
        client = QuerySchemaClient(base_url=api_url, timeout=5.0)

        console.print("\n[bold cyan]Query Schema Monitor[/bold cyan]")
        console.print(f"[dim]Connected to: {api_url}[/dim]\n")

        try:
            sources = client.get_sources()
        except Exception as e:
            console.print(f"[bold red]Error:[/bold red] Failed to connect to API: {e}")
            console.print(f"[yellow]Make sure the API is running at {api_url}[/yellow]")
            sys.exit(1)

        layout = Layout()
        layout.split_column(
            Layout(name="info", size=7),
            Layout(name="sources"),
        )

        def generate_display():
            try:
                sources = client.get_sources()
                last_update = datetime.utcnow()

                layout["info"].update(create_info_panel(len(sources), last_update))
                layout["sources"].update(create_sources_table(sources))

                return layout
            except Exception as e:
                error_text = Text(f"Error fetching data: {e!s}", style="bold red")
                return Panel(error_text, title="Error", border_style="red")

        with Live(
            generate_display(),
            console=console,
            refresh_per_second=0.5,
            screen=False,
        ) as live:
            try:
                while True:
                    time.sleep(2)
                    live.update(generate_display())
            except KeyboardInterrupt:
                console.print("\n[yellow]Exiting...[/yellow]")

        client.close()

    except KeyboardInterrupt:
        console.print("\n[yellow]Exiting...[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[bold red]Fatal error:[/bold red] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
