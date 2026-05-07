#!/usr/bin/env python3
"""
Pop Launcher plugin for adding todo items.

This plugin integrates with Pop!_OS launcher to quickly add todo items
from the launcher interface. Items are logged to a file with timestamps
and stored in a JSON task list.

IPC Protocol:
    The plugin communicates with pop-launcher via JSON IPC over stdin/stdout.

    Requests received (stdin):
        - {"Search": "todo <text>"}  - Show option to add <text> as a todo item
        - {"Activate": <id>}         - Save the pending todo item, close launcher
        - "Exit"                     - Shutdown the plugin

    Responses sent (stdout):
        - {"Append": {...}}  - Add a result to the launcher
        - "Finished"         - Done processing search
        - "Close"            - Close the launcher

Configuration:
    Edit config.jsonc in the plugin directory:
        {
            // Path to the log file (relative to plugin directory)
            "log_file": "todos.log",

            // Path to the JSON task list file
            "task_list": "tasks.json",

            // Path to file storing the current query (for pending activation)
            "current_query": "current_query"
        }

Installation:
    make install    # Symlinks plugin to ~/.local/share/pop-launcher/plugins/todo
    make uninstall  # Removes the symlink

Usage:
    Open Pop!_OS launcher and type: todo Buy groceries
    Press Enter to save and close.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path


def load_config():
    config_path = Path(__file__).with_name("config.jsonc")
    content = config_path.read_text()
    content = re.sub(r"//.*$", "", content, flags=re.MULTILINE)
    return json.loads(content)


def respond(msg):
    print(json.dumps(msg), flush=True)


def load_tasks(path):
    if path.exists():
        return json.loads(path.read_text())
    return []


def save_tasks(path, tasks):
    path.write_text(json.dumps(tasks, indent=2))


def add_task(path, text):
    tasks = load_tasks(path)
    next_id = max((t["id"] for t in tasks), default=0) + 1
    tasks.append({
        "id": next_id,
        "text": text,
        "created_at": datetime.now().isoformat(),
        "completed": False
    })
    save_tasks(path, tasks)


def log(path, text):
    with open(path, "a") as f:
        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {text}\n")


def cleanup(path):
    if path.exists():
        path.unlink()


if __name__ == "__main__":
    config = load_config()
    plugin_dir = Path(__file__).parent
    log_file = plugin_dir / config.get("log_file", "todos.log")
    task_list = plugin_dir / config.get("task_list", "tasks.json")
    current_query_file = plugin_dir / config.get("current_query", "current_query")

    for line in sys.stdin:
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue

        log(log_file, f"Received: {json.dumps(request)}")

        if isinstance(request, dict) and "Search" in request:
            query = request["Search"]
            text = re.sub(r"^todo(\s+|:)", "", query, flags=re.IGNORECASE).strip()

            # Save current query to file for later activation
            current_query_file.write_text(text)

            if text:
                respond({
                    "Append": {
                        "id": 0,
                        "name": f"Add: {text}",
                        "description": "Press Enter to save",
                        "icon": {"Name": "checkbox-checked"},
                    }
                })

            respond("Finished")

        elif isinstance(request, dict) and "Activate" in request:
            if current_query_file.exists():
                text = current_query_file.read_text().strip()
                if text:
                    log(log_file, text)
                    add_task(task_list, text)
            cleanup(current_query_file)
            respond("Close")

        elif request in ("Exit", "Interrupt"):
            cleanup(current_query_file)
            break
