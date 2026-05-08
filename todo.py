#!/usr/bin/env python3
"""
Pop Launcher plugin for adding todo items.

This plugin integrates with Pop!_OS launcher to quickly add todo items
from the launcher interface. Items are logged to a file with timestamps
and stored in a JSON task list.

IPC Protocol:
    The plugin communicates with pop-launcher via JSON IPC over stdin/stdout.

    See the Pop Launcher documentation for more details:
    - Repository: https://github.com/pop-os/launcher
    - IPC Protocol: https://github.com/pop-os/launcher#json-ipc

    Requests received (stdin):
        - {"Search": "todo <text>"}  - Show option to add <text> as a todo item
        - {"Activate": <id>}         - Save the pending todo item or toggle task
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

            // Enable logging of incoming requests (for debugging)
            "enable_logging": false
        }

Installation:
    make install    # Symlinks plugin to ~/.local/share/pop-launcher/plugins/todo
    make uninstall  # Removes the symlink

Usage:
    Open Pop!_OS launcher and type: todo Buy groceries
    Press Enter to save and close.

    Type todo: to see recent tasks. Select a task to toggle its completion status.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

# Constants for fuzzy search
MAX_DISTANCE_RATIO = 0.5  # Maximum Levenshtein distance as ratio of query length
MIN_DISTANCE_THRESHOLD = 3  # Minimum threshold regardless of query length
MIN_SUBSTRING_LEN = 3  # Minimum query length for substring matching
SEARCH_RESULTS_LIMIT = 5  # Maximum number of tasks to show in search results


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
    new_task = {
        "id": next_id,
        "text": text,
        "created_at": datetime.now().isoformat(),
        "completed": False,
    }
    tasks.append(new_task)

    save_tasks(path, tasks)

    return new_task


def toggle_task(path, task_id):
    """Toggle the completed status of a task."""
    tasks = load_tasks(path)

    updated_task = None
    for updated_task in tasks:
        if updated_task["id"] == task_id:
            updated_task["completed"] = not updated_task["completed"]
            break

    save_tasks(path, tasks)

    return updated_task


def levenshtein_distance(s1, s2):
    """Calculate the Levenshtein distance between two strings."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]


def search_tasks(path, query, limit=SEARCH_RESULTS_LIMIT):
    """Search tasks matching query, incomplete first, then complete."""
    tasks = load_tasks(path)

    if query:
        query_lower = query.lower()
        scored = []

        for t in tasks:
            text_lower = t["text"].lower()

            # Substring match only for queries >= MIN_SUBSTRING_LEN chars
            if len(query_lower) >= MIN_SUBSTRING_LEN and query_lower in text_lower:
                scored.append((0, t))
            else:
                # Word-level fuzzy match
                words = text_lower.split()
                if words:
                    min_distance = min(levenshtein_distance(query_lower, w) for w in words)
                else:
                    min_distance = levenshtein_distance(query_lower, text_lower)

                threshold = max(MIN_DISTANCE_THRESHOLD, int(len(query_lower) * MAX_DISTANCE_RATIO))
                if min_distance <= threshold:
                    scored.append((min_distance, t))

        # Sort by: completion status, then distance score, then recency
        scored.sort(key=lambda x: (x[1]["completed"], x[0], -x[1]["id"]))
        matching = [t for _, t in scored]
    else:
        # Empty query: show recent tasks
        matching = tasks
        matching.sort(key=lambda t: (t["completed"], -t["id"]))

    return matching[:limit]


def log(path, text):
    with open(path, "a") as f:
        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {text}\n")


def format_created_time(created_at):
    """Format created_at as relative time or date."""
    created = datetime.fromisoformat(created_at)
    now = datetime.now()
    delta = now - created

    minutes = delta.total_seconds() / 60
    hours = delta.total_seconds() / 3600

    if minutes < 60:
        n = int(minutes)
        return f"Created {n} minute{'s' if n != 1 else ''} ago"
    elif hours < 24:
        n = int(hours)
        return f"Created {n} hour{'s' if n != 1 else ''} ago"
    else:
        return f"Created: {created_at[:10]}"


if __name__ == "__main__":
    config = load_config()
    plugin_dir = Path(__file__).parent
    log_file = plugin_dir / config.get("log_file", "todos.log")
    task_list = plugin_dir / config.get("task_list", "tasks.json")
    enable_logging = config.get("enable_logging", False)

    current_query = ""

    for line in sys.stdin:
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue

        if enable_logging:
            log(log_file, f"Received: {json.dumps(request)}")

        if isinstance(request, dict) and "Search" in request:
            query = request["Search"]
            current_query = re.sub(r"^todo(\s+|:)", "", query, flags=re.IGNORECASE).strip()

            # Show "Add" option first (only if there's text to add)
            if current_query:
                respond(
                    {
                        "Append": {
                            "id": 0,
                            "name": f"Add: {current_query}",
                            "description": "Press Enter to save",
                            "icon": {"Name": "list-add"},
                        }
                    }
                )

            # Show matching tasks (or recent tasks if empty query)
            matching_tasks = search_tasks(task_list, current_query)
            for task in matching_tasks:
                respond(
                    {
                        "Append": {
                            "id": task["id"],
                            "name": task["text"],
                            "description": format_created_time(task["created_at"]),
                            "icon": {
                                "Name": "checkbox-checked" if task["completed"] else "checkbox"
                            },
                        }
                    }
                )

            respond("Finished")

        elif isinstance(request, dict) and "Activate" in request:
            activated_id = request["Activate"]

            if activated_id == 0:
                if current_query:
                    task = add_task(task_list, current_query)
                    log(log_file, f"Task #{task['id']} added: {current_query}")
            else:
                # Toggle existing task completion status
                task = toggle_task(task_list, activated_id)
                if task:
                    new_status = "completed" if not task["completed"] else "uncompleted"
                    log(log_file, f"Task #{task['id']} {new_status}: {task['text']}")
                else:
                    log(log_file, f"Failed to update task #{task['id']}: not found")

            respond("Close")

        elif request in ("Exit", "Interrupt"):
            break
