"""
Shared JSON persistence layer for the FactWise Team Project Planner.

Provides atomic read/write helpers for four JSON data files stored in the
project's db/ directory. All paths are resolved relative to this module,
not the terminal's current working directory.
"""

import json
import os
import tempfile

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.join(PROJECT_ROOT, "db")

ENTITY_FILES = {
    "users": "users.json",
    "teams": "teams.json",
    "boards": "boards.json",
    "tasks": "tasks.json",
}


def _ensure_storage():
    """Create the db/ directory and initialize missing JSON files with []."""
    os.makedirs(DB_DIR, exist_ok=True)
    for filename in ENTITY_FILES.values():
        path = os.path.join(DB_DIR, filename)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("[]")


def _validate_list(data, entity_name):
    """Ensure the supplied data is a list before serializing."""
    if not isinstance(data, list):
        raise TypeError(
            f"{entity_name} data must be a list, got {type(data).__name__}"
        )


def _read(entity_name):
    """Read and deserialize a JSON file into a list of dictionaries."""
    filename = ENTITY_FILES[entity_name]
    path = os.path.join(DB_DIR, filename)
    _ensure_storage()
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError(f"{filename} does not contain a JSON array")
    return data


def _write(entity_name, data):
    """Atomically serialize data to the entity's JSON file."""
    _validate_list(data, entity_name)
    filename = ENTITY_FILES[entity_name]
    path = os.path.join(DB_DIR, filename)
    directory = os.path.dirname(path)
    file_descriptor, tmp_path = tempfile.mkstemp(
        dir=directory, prefix=".tmp_", suffix=".json"
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def read_users():
    """Return all user records from db/users.json."""
    return _read("users")


def write_users(data):
    """Atomically write user records to db/users.json."""
    return _write("users", data)


def read_teams():
    """Return all team records from db/teams.json."""
    return _read("teams")


def write_teams(data):
    """Atomically write team records to db/teams.json."""
    return _write("teams", data)


def read_boards():
    """Return all board records from db/boards.json."""
    return _read("boards")


def write_boards(data):
    """Atomically write board records to db/boards.json."""
    return _write("boards", data)


def read_tasks():
    """Return all task records from db/tasks.json."""
    return _read("tasks")


def write_tasks(data):
    """Atomically write task records to db/tasks.json."""
    return _write("tasks", data)