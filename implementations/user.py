"""
User management implementation for the FactWise Team Project Planner.

Implements the UserBase interface using local JSON file storage via storage.py.
Original base class: user_base.py (unchanged).
"""

import json
import os
import sys
import uuid
from datetime import datetime, timezone

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from user_base import UserBase
import storage

MAX_NAME_LENGTH = 64
MAX_DISPLAY_NAME_LENGTH_CREATE = 64
MAX_DISPLAY_NAME_LENGTH_UPDATE = 128


class User(UserBase):
    """Concrete implementation of UserBase backed by db/users.json."""

    @staticmethod
    def _now():
        """Return the current UTC time as an ISO 8601 string."""
        return datetime.now(timezone.utc).isoformat()

    def _validate_create_input(self, data):
        """Validate and return (name, display_name) from create_user input."""
        if not isinstance(data, dict):
            raise TypeError("Request body must be a JSON object")
        if "name" not in data or "display_name" not in data:
            raise ValueError("Missing required fields: name, display_name")
        name = data["name"]
        display_name = data["display_name"]
        if not isinstance(name, str) or not isinstance(display_name, str):
            raise TypeError("name and display_name must be strings")
        if len(name) > MAX_NAME_LENGTH:
            raise ValueError(f"name must be at most {MAX_NAME_LENGTH} characters")
        if len(display_name) > MAX_DISPLAY_NAME_LENGTH_CREATE:
            raise ValueError(
                f"display_name must be at most {MAX_DISPLAY_NAME_LENGTH_CREATE} characters"
            )
        return name, display_name

    def create_user(self, request: str) -> str:
        """Create a user. Input: {"name", "display_name"}. Output: {"id": "<user_id>"}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        name, display_name = self._validate_create_input(payload)

        users = storage.read_users()
        if any(u.get("name") == name for u in users):
            raise ValueError(f"User with name '{name}' already exists")

        user_id = str(uuid.uuid4())
        user_record = {
            "id": user_id,
            "name": name,
            "display_name": display_name,
            "creation_time": self._now(),
        }
        users.append(user_record)
        storage.write_users(users)
        return json.dumps({"id": user_id})

    def list_users(self) -> str:
        """List all users. Output: list of {name, display_name, creation_time}."""
        users = storage.read_users()
        result = [
            {
                "name": u.get("name", ""),
                "display_name": u.get("display_name", ""),
                "creation_time": u.get("creation_time", ""),
            }
            for u in users
        ]
        return json.dumps(result)

    def describe_user(self, request: str) -> str:
        """Describe a user. Input: {"id": "<user_id>"}. Output: {name, description, creation_time}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload:
            raise ValueError("Missing required field: id")

        user_id = payload["id"]
        if not isinstance(user_id, str):
            raise TypeError("id must be a string")

        users = storage.read_users()
        for u in users:
            if u.get("id") == user_id:
                return json.dumps(
                    {
                        "name": u.get("name", ""),
                        "description": u.get("description", ""),
                        "creation_time": u.get("creation_time", ""),
                    }
                )

        raise ValueError(f"User with id '{user_id}' not found")

    def update_user(self, request: str) -> str:
        """Update a user. Input: {id, user: {name, display_name}}. Output: {"id": "<user_id>"}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload or "user" not in payload:
            raise ValueError("Missing required fields: id, user")

        user_id = payload["id"]
        update_data = payload["user"]

        if not isinstance(user_id, str):
            raise TypeError("id must be a string")
        if not isinstance(update_data, dict):
            raise TypeError("user must be an object")

        name = update_data.get("name")
        display_name = update_data.get("display_name")

        if name is not None:
            if not isinstance(name, str):
                raise TypeError("name must be a string")
            if len(name) > MAX_NAME_LENGTH:
                raise ValueError(f"name must be at most {MAX_NAME_LENGTH} characters")

        if display_name is not None:
            if not isinstance(display_name, str):
                raise TypeError("display_name must be a string")
            if len(display_name) > MAX_DISPLAY_NAME_LENGTH_UPDATE:
                raise ValueError(
                    f"display_name must be at most {MAX_DISPLAY_NAME_LENGTH_UPDATE} characters"
                )

        users = storage.read_users()
        for u in users:
            if u.get("id") == user_id:
                if name is not None and name != u.get("name"):
                    raise ValueError("user name cannot be updated")
                if display_name is not None:
                    u["display_name"] = display_name
                storage.write_users(users)
                return json.dumps({"id": user_id})

        raise ValueError(f"User with id '{user_id}' not found")

    def get_user_teams(self, request: str) -> str:
        """List teams a user belongs to. Input: {"id": "<user_id>"}. Output: list of team summaries."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload:
            raise ValueError("Missing required field: id")

        user_id = payload["id"]
        if not isinstance(user_id, str):
            raise TypeError("id must be a string")

        users = storage.read_users()
        if not any(u.get("id") == user_id for u in users):
            raise ValueError(f"User with id '{user_id}' not found")

        teams = storage.read_teams()
        result = []
        for t in teams:
            is_admin = t.get("admin") == user_id
            is_member = user_id in t.get("users", [])
            if is_admin or is_member:
                result.append(
                    {
                        "name": t.get("name", ""),
                        "description": t.get("description", ""),
                        "creation_time": t.get("creation_time", ""),
                    }
                )

        return json.dumps(result)