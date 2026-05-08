# Todo Plugin for Pop!_OS Launcher

![Demo](docs/todo_demo.gif)

A simple plugin to quickly add or update TODO items via the Pop!_OS launcher.

## Usage

Open the launcher (the command key by default) and type:

```
todo Buy groceries
# or
todo:Buy groceries
```

Press Enter to save the item and close the launcher.

## Installation

```bash
make install
```

This creates a symlink at `~/.local/share/pop-launcher/plugins/todo`.

## Uninstallation

```bash
make uninstall
```

## Requirements

- Python 3 (no dependencies)
- [Pop!_OS Launcher](https://github.com/pop-os/launcher) ~v1.26 (Pop!_OS 22.04+)

## Configuration

Edit `config.jsonc` to change the file paths:
```json
{
    // Path to the log file (relative to plugin directory)
    "log_file": "todos.log",

    // Path to the JSON task list file
    "task_list": "tasks.json",

    // Enable logging of incoming requests (for debugging)
    "enable_logging": false
}
```

Tasks are stored as JSON records with the following structure:

```json
[
  {
    "id": 1,
    "text": "Buy groceries",
    "created_at": "2026-05-08T14:30:00",
    "completed": false
  }
]
```

## Files

- `plugin.ron` - Plugin metadata for pop-launcher
- `todo.py` - Main plugin script
- `config.jsonc` - Configuration file
- `Makefile` - Install/uninstall commands
