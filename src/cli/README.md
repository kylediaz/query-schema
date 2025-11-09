# Query Schema CLI Monitor

A modern TUI (Text User Interface) for monitoring Query Schema sources, built with [Textual](https://textual.textualize.io/).

## Features

- **Real-time monitoring**: Auto-refreshes every 2 seconds
- **Interactive table**: Navigate through sources using arrow keys
- **Color-coded status**: Visual indicators for source sync status
- **Keyboard shortcuts**: Quick actions via keybindings
- **Modern UI**: Built with Textual for a responsive experience

## Usage

```bash
# Run from project root
make monitor

# Or directly
uv run python src/cli/monitor.py

# Or using the installed script
query-schema-monitor
```

## Keyboard Shortcuts

| Key | Action | Description |
|-----|--------|-------------|
| `r` | Refresh | Force refresh data from API |
| `s` | Sync Selected | Sync the currently selected source |
| `q` | Quit | Exit the monitor |
| `↑`/`↓` | Navigate | Move cursor up/down through sources |

## Status Indicators

- ✓ **SYNCED** (green) - Source is synchronized
- ⏳ **PENDING** (yellow) - Sync is pending
- ⟳ **SYNCING** (blue) - Currently syncing
- ✗ **ERROR** (red) - Sync failed

## Configuration

The monitor connects to the API server using the `API_URL` environment variable:

```bash
# Default: http://localhost:8080
export API_URL=http://localhost:8080

# Or in .env file
API_URL=http://localhost:8080
```

## Requirements

- Textual >= 0.47.0
- Running Query Schema API server
- Python 3.11+

## Features vs Previous (Rich-based) Monitor

The new Textual-based monitor provides:

- Better keyboard navigation
- Interactive row selection
- Direct sync triggering from TUI
- More responsive UI
- Modern terminal application framework
- Better error handling and notifications

## Troubleshooting

**Monitor shows connection error:**
- Ensure the API server is running at the configured URL
- Check `API_URL` environment variable
- Verify network connectivity

**No sources displayed:**
- Check if sources have been created via API
- Try refreshing with `r` key
- Check API server logs

**Sync action fails:**
- Ensure you have selected a source (use arrow keys)
- Check API server connectivity
- Verify source configuration is valid

