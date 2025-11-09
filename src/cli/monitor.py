import os
import sys
from datetime import datetime

from dotenv import load_dotenv
from textual.app import App, ComposeResult
from textual.reactive import reactive
from textual.widgets import DataTable, Footer, Header, Static

from query_schema.client import QuerySchemaClient

# Load environment variables from .env file into os.environ
load_dotenv()


def format_datetime(dt: datetime | None) -> str:
    """Format datetime as relative time string."""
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


def get_status_emoji(status: str) -> str:
    """Get emoji for status."""
    status_map = {
        "synced": "✓",
        "pending": "⏳",
        "error": "✗",
        "syncing": "⟳",
    }
    return status_map.get(status.lower(), "?")


class InfoPanel(Static):
    """Widget to display connection info and stats."""

    source_count = reactive(0)
    last_update = reactive(datetime.utcnow())
    api_url = reactive("")
    error_message = reactive("")

    def render(self) -> str:
        """Render the info panel."""
        if self.error_message:
            return f"[bold red]Error:[/bold red] {self.error_message}"

        return f"""[bold cyan]Query Schema Monitor[/bold cyan]
[dim]API:[/dim] {self.api_url}
[dim]Sources:[/dim] {self.source_count}
[dim]Last Update:[/dim] {self.last_update.strftime("%H:%M:%S")}"""


class QuerySchemaMonitor(App):
    """A Textual app to monitor Query Schema sources."""

    CSS = """
    Screen {
        background: $surface;
    }

    InfoPanel {
        height: 5;
        padding: 1;
        background: $panel;
        border: solid $primary;
        margin-bottom: 1;
    }

    DataTable {
        height: 1fr;
        border: solid $primary;
    }

    .status-synced {
        color: $success;
    }

    .status-pending {
        color: $warning;
    }

    .status-error {
        color: $error;
    }

    .status-syncing {
        color: $accent;
    }
    """

    BINDINGS = [
        ("r", "refresh", "Refresh"),
        ("q", "quit", "Quit"),
        ("s", "sync_selected", "Sync Selected"),
    ]

    def __init__(self, api_url: str):
        super().__init__()
        self.api_url = api_url
        self.client = QuerySchemaClient(base_url=api_url, timeout=5.0)
        self.info_panel = InfoPanel()

    def compose(self) -> ComposeResult:
        """Create child widgets for the app."""
        yield Header(show_clock=True)
        yield self.info_panel
        yield DataTable(cursor_type="row")
        yield Footer()

    def on_mount(self) -> None:
        """Set up the application on mount."""
        # Configure the data table
        table = self.query_one(DataTable)
        table.cursor_type = "row"
        table.zebra_stripes = True

        # Add columns
        table.add_columns(
            "Status",
            "Name",
            "Type",
            "Tables",
            "ID",
            "Created",
            "Last Synced",
        )

        # Set info panel
        self.info_panel.api_url = self.api_url

        # Initial data load
        self.load_sources()

        # Set up auto-refresh every 2 seconds
        self.set_interval(2.0, self.load_sources)

    def load_sources(self) -> None:
        """Load sources from API and update the table."""
        try:
            sources = self.client.get_sources()
            self.info_panel.source_count = len(sources)
            self.info_panel.last_update = datetime.utcnow()
            self.info_panel.error_message = ""

            # Update the data table
            table = self.query_one(DataTable)
            table.clear()

            for source in sources:
                # Format status with emoji
                status_emoji = get_status_emoji(source.status)
                status_text = f"{status_emoji} {source.status.upper()}"

                # Add row with metadata
                table.add_row(
                    status_text,
                    source.name,
                    source.type,
                    str(source.table_count),
                    source.id[:8] + "...",  # Truncated ID
                    format_datetime(source.created_at),
                    format_datetime(source.last_synced_at),
                    key=source.id,  # Store full ID as key
                )

        except Exception as e:
            self.info_panel.error_message = f"Failed to load sources: {e}"
            self.notify(f"Error: {e}", severity="error", timeout=5)

    def action_refresh(self) -> None:
        """Force refresh the data."""
        self.notify("Refreshing data...", timeout=2)
        self.load_sources()

    def action_sync_selected(self) -> None:
        """Sync the selected source."""
        table = self.query_one(DataTable)

        if table.cursor_row is None or table.cursor_row < 0:
            self.notify("No source selected", severity="warning", timeout=3)
            return

        try:
            # Get the row key (which is the full source ID)
            row_key = table.get_row_at(table.cursor_row)
            if row_key is None:
                return

            # The key is stored when we add the row
            source_id = table.get_row_key_at_index(table.cursor_row)

            self.notify(f"Syncing source {source_id[:8]}...", timeout=3)

            # Call sync endpoint
            self.client._http_client.patch(f"/sources/{source_id}/sync")

            self.notify("Sync initiated successfully", severity="information", timeout=3)

            # Refresh to show updated status
            self.load_sources()

        except Exception as e:
            self.notify(f"Sync failed: {e}", severity="error", timeout=5)

    def on_unmount(self) -> None:
        """Clean up when app closes."""
        self.client.close()


def main():
    """Entry point for the monitor CLI."""
    api_url = os.environ.get("API_URL", "http://localhost:8080")

    try:
        app = QuerySchemaMonitor(api_url)
        app.run()
    except KeyboardInterrupt:
        sys.exit(0)
    except Exception as e:
        print(f"\nFatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
