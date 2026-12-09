"""
Project board management implementation for the FactWise Team Project Planner.

Implements the ProjectBoardBase interface using local JSON file storage via storage.py.
Original base class: project_board_base.py (unchanged).
"""

import json
import os
import sys
import tempfile
import uuid
from datetime import datetime, timezone

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from project_board_base import ProjectBoardBase
import storage

MAX_BOARD_NAME_LENGTH = 64
MAX_BOARD_DESCRIPTION_LENGTH = 128
MAX_TASK_TITLE_LENGTH = 64
MAX_TASK_DESCRIPTION_LENGTH = 128
VALID_TASK_STATUSES = {"OPEN", "IN_PROGRESS", "COMPLETE"}


class ProjectBoard(ProjectBoardBase):
    """Concrete implementation of ProjectBoardBase backed by db/boards.json and db/tasks.json."""

    @staticmethod
    def _now():
        """Return the current UTC time as an ISO 8601 string."""
        return datetime.now(timezone.utc).isoformat()

    def _validate_create_board_input(self, data):
        """Validate create_board input fields."""
        if not isinstance(data, dict):
            raise TypeError("Request body must be a JSON object")
        if "name" not in data or "description" not in data or "team_id" not in data or "creation_time" not in data:
            raise ValueError("Missing required fields: name, description, team_id, creation_time")
        name = data["name"]
        description = data["description"]
        team_id = data["team_id"]
        creation_time = data["creation_time"]
        if not isinstance(name, str) or not isinstance(description, str):
            raise TypeError("name and description must be strings")
        if not isinstance(team_id, str):
            raise TypeError("team_id must be a string")
        if not isinstance(creation_time, str):
            raise TypeError("creation_time must be a string")
        if len(name) > MAX_BOARD_NAME_LENGTH:
            raise ValueError(f"name must be at most {MAX_BOARD_NAME_LENGTH} characters")
        if len(description) > MAX_BOARD_DESCRIPTION_LENGTH:
            raise ValueError(f"description must be at most {MAX_BOARD_DESCRIPTION_LENGTH} characters")
        return name, description, team_id, creation_time

    def _team_exists(self, team_id):
        teams = storage.read_teams()
        return any(t.get("id") == team_id for t in teams)

    def create_board(self, request: str):
        """Create a board. Input: {name, description, team_id, creation_time}. Output: {"id": "<board_id>"}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        name, description, team_id, creation_time = self._validate_create_board_input(payload)

        if not self._team_exists(team_id):
            raise ValueError(f"Team with id '{team_id}' does not exist")

        boards = storage.read_boards()
        if any(b.get("name") == name and b.get("team_id") == team_id for b in boards):
            raise ValueError(f"Board with name '{name}' already exists for team '{team_id}'")

        board_id = str(uuid.uuid4())
        board_record = {
            "id": board_id,
            "name": name,
            "description": description,
            "team_id": team_id,
            "creation_time": creation_time,
            "status": "OPEN",
            "end_time": None,
        }
        boards.append(board_record)
        storage.write_boards(boards)
        return json.dumps({"id": board_id})

    def close_board(self, request: str) -> str:
        """Close a board. Input: {"id": "<board_id>"}. Output: {"id": "<board_id>"}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload:
            raise ValueError("Missing required field: id")

        board_id = payload["id"]
        if not isinstance(board_id, str):
            raise TypeError("id must be a string")

        boards = storage.read_boards()
        target_board = None
        for b in boards:
            if b.get("id") == board_id:
                target_board = b
                break

        if target_board is None:
            raise ValueError(f"Board with id '{board_id}' not found")

        if target_board.get("status") == "CLOSED":
            raise ValueError(f"Board with id '{board_id}' is already closed")

        tasks = storage.read_tasks()
        board_tasks = [t for t in tasks if t.get("board_id") == board_id]
        incomplete_tasks = [t for t in board_tasks if t.get("status") != "COMPLETE"]
        if incomplete_tasks:
            raise ValueError(
                f"Cannot close board '{board_id}': not all tasks are COMPLETE"
            )

        target_board["status"] = "CLOSED"
        target_board["end_time"] = self._now()
        storage.write_boards(boards)
        return json.dumps({"id": board_id})

    def _resolve_board_for_user(self, user_id):
        """Resolve a user's board via user -> team -> board.

        Returns (team, board) if the user belongs to exactly one team and that
        team has exactly one board. Raises ValueError otherwise.
        """
        teams = storage.read_teams()
        user_teams = [
            t for t in teams if t.get("admin") == user_id or user_id in t.get("users", [])
        ]
        if len(user_teams) == 0:
            raise ValueError(f"User with id '{user_id}' is not a member of any team")
        if len(user_teams) > 1:
            raise ValueError(
                f"User with id '{user_id}' belongs to multiple teams; target board is ambiguous"
            )
        team = user_teams[0]
        boards = storage.read_boards()
        team_boards = [b for b in boards if b.get("team_id") == team.get("id")]
        if len(team_boards) == 0:
            raise ValueError(f"Team '{team.get('id')}' has no board")

        open_team_boards = [
            b for b in boards
            if b.get("team_id") == team.get("id") and b.get("status") == "OPEN"
        ]
        if len(open_team_boards) == 1:
            return team, open_team_boards[0]
        if len(open_team_boards) > 1:
            raise ValueError(f"Team '{team.get('id')}' has multiple open boards; target board is ambiguous")
        if len(team_boards) == 1:
            return team, team_boards[0]
        raise ValueError(f"Team '{team.get('id')}' has multiple boards; target board is ambiguous")

    def add_task(self, request: str) -> str:
        """Add a task to a board. Input: {title, description, user_id, creation_time}.
        Output: {"id": "<task_id>"}.
        """
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict):
            raise TypeError("Request body must be a JSON object")
        if "title" not in payload or "description" not in payload or "user_id" not in payload or "creation_time" not in payload:
            raise ValueError("Missing required fields: title, description, user_id, creation_time")

        title = payload["title"]
        description = payload["description"]
        user_id = payload["user_id"]
        creation_time = payload["creation_time"]

        if not isinstance(title, str) or not isinstance(description, str):
            raise TypeError("title and description must be strings")
        if not isinstance(user_id, str):
            raise TypeError("user_id must be a string")
        if not isinstance(creation_time, str):
            raise TypeError("creation_time must be a string")
        if len(title) > MAX_TASK_TITLE_LENGTH:
            raise ValueError(f"title must be at most {MAX_TASK_TITLE_LENGTH} characters")
        if len(description) > MAX_TASK_DESCRIPTION_LENGTH:
            raise ValueError(f"description must be at most {MAX_TASK_DESCRIPTION_LENGTH} characters")

        users = storage.read_users()
        if not any(u.get("id") == user_id for u in users):
            raise ValueError(f"User with id '{user_id}' does not exist")

        _team, board = self._resolve_board_for_user(user_id)
        if board.get("status") != "OPEN":
            raise ValueError(f"Cannot add task to board '{board['id']}': board is not OPEN")

        tasks = storage.read_tasks()
        if any(t.get("title") == title and t.get("board_id") == board.get("id") for t in tasks):
            raise ValueError(f"Task with title '{title}' already exists for board '{board['id']}'")

        task_id = str(uuid.uuid4())
        task_record = {
            "id": task_id,
            "board_id": board.get("id"),
            "title": title,
            "description": description,
            "user_id": user_id,
            "creation_time": creation_time,
            "status": "OPEN",
        }
        tasks.append(task_record)
        storage.write_tasks(tasks)
        return json.dumps({"id": task_id})

    def update_task_status(self, request: str):
        """Update the status of a task. Input: {id, status}. Output: {"id": "<task_id>"}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload or "status" not in payload:
            raise ValueError("Missing required fields: id, status")

        task_id = payload["id"]
        status = payload["status"]

        if not isinstance(task_id, str):
            raise TypeError("id must be a string")
        if status not in VALID_TASK_STATUSES:
            raise ValueError(f"status must be one of {sorted(VALID_TASK_STATUSES)}")

        tasks = storage.read_tasks()
        target_task = None
        for t in tasks:
            if t.get("id") == task_id:
                target_task = t
                break

        if target_task is None:
            raise ValueError(f"Task with id '{task_id}' not found")

        target_task["status"] = status
        storage.write_tasks(tasks)
        return json.dumps({"id": task_id})

    def list_boards(self, request: str) -> str:
        """List all open boards for a team. Input: {"id": "<team_id>"}.
        Output: list of {"id": "<board_id>", "name": "<board_name>"}.
        """
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload:
            raise ValueError("Missing required field: id")

        team_id = payload["id"]
        if not isinstance(team_id, str):
            raise TypeError("id must be a string")

        teams = storage.read_teams()
        if not any(t.get("id") == team_id for t in teams):
            raise ValueError(f"Team with id '{team_id}' not found")

        boards = storage.read_boards()
        result = [
            {"id": b.get("id", ""), "name": b.get("name", "")}
            for b in boards
            if b.get("team_id") == team_id and b.get("status") == "OPEN"
        ]
        return json.dumps(result)

    def export_board(self, request: str) -> str:
        """Export a board to the out folder as a txt file. Input: {"id": "<board_id>"}.
        Output: {"out_file": "<name of the file created>"}.
        """
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload:
            raise ValueError("Missing required field: id")

        board_id = payload["id"]
        if not isinstance(board_id, str):
            raise TypeError("id must be a string")

        boards = storage.read_boards()
        target_board = None
        for b in boards:
            if b.get("id") == board_id:
                target_board = b
                break

        if target_board is None:
            raise ValueError(f"Board with id '{board_id}' not found")

        tasks = storage.read_tasks()
        board_tasks = [t for t in tasks if t.get("board_id") == board_id]
        users = storage.read_users()
        user_map = {u.get("id"): u for u in users}

        out_dir = os.path.join(_PROJECT_ROOT, "out")
        os.makedirs(out_dir, exist_ok=True)
        out_file = f"board_{board_id}.txt"
        out_path = os.path.join(out_dir, out_file)

        lines = []
        lines.append(f"Project Board: {target_board.get('name', '')}")
        lines.append(f"Board ID: {target_board.get('id', '')}")
        lines.append(f"Team ID: {target_board.get('team_id', '')}")
        lines.append(f"Status: {target_board.get('status', '')}")
        lines.append(f"Created: {target_board.get('creation_time', '')}")
        if target_board.get("end_time"):
            lines.append(f"Closed: {target_board.get('end_time', '')}")
        lines.append(f"Description: {target_board.get('description', '')}")
        lines.append("")
        lines.append("Tasks:")
        if board_tasks:
            for t in board_tasks:
                user = user_map.get(t.get("user_id"), {})
                lines.append(
                    f"  - [{t.get('status', '')}] {t.get('title', '')} (ID: {t.get('id', '')})"
                )
                lines.append(f"      Assigned to: {user.get('name', '')} ({t.get('user_id', '')})")
                lines.append(f"      Description: {t.get('description', '')}")
                lines.append(f"      Created: {t.get('creation_time', '')}")
        else:
            lines.append("  No tasks.")
        lines.append("")
        lines.append("End of export.")

        content = "\n".join(lines)
        file_descriptor, tmp_path = tempfile.mkstemp(dir=out_dir, prefix=".tmp_", suffix=".txt")
        try:
            with os.fdopen(file_descriptor, "w", encoding="utf-8") as handle:
                handle.write(content)
            os.replace(tmp_path, out_path)
        except Exception:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise

        return json.dumps({"out_file": out_file})
