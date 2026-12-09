"""
Team management implementation for the FactWise Team Project Planner.

Implements the TeamBase interface using local JSON file storage via storage.py.
Original base class: team_base.py (unchanged).
"""

import json
import os
import sys
import uuid
from datetime import datetime, timezone

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from team_base import TeamBase
import storage

MAX_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 128
MAX_TEAM_MEMBERS = 50


class Team(TeamBase):
    """Concrete implementation of TeamBase backed by db/teams.json."""

    @staticmethod
    def _now():
        """Return the current UTC time as an ISO 8601 string."""
        return datetime.now(timezone.utc).isoformat()

    def _validate_team_input(self, data):
        """Validate create/update team input fields."""
        if not isinstance(data, dict):
            raise TypeError("Request body must be a JSON object")
        if "name" not in data or "description" not in data or "admin" not in data:
            raise ValueError("Missing required fields: name, description, admin")
        name = data["name"]
        description = data["description"]
        admin = data["admin"]
        if not isinstance(name, str) or not isinstance(description, str):
            raise TypeError("name and description must be strings")
        if not isinstance(admin, str):
            raise TypeError("admin must be a string")
        if len(name) > MAX_NAME_LENGTH:
            raise ValueError(f"name must be at most {MAX_NAME_LENGTH} characters")
        if len(description) > MAX_DESCRIPTION_LENGTH:
            raise ValueError(f"description must be at most {MAX_DESCRIPTION_LENGTH} characters")
        return name, description, admin

    def _admin_exists(self, admin_id):
        users = storage.read_users()
        return any(u.get("id") == admin_id for u in users)

    def create_team(self, request: str) -> str:
        """Create a team. Input: {name, description, admin}. Output: {"id": "<team_id>"}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        name, description, admin = self._validate_team_input(payload)

        if not self._admin_exists(admin):
            raise ValueError(f"Admin user with id '{admin}' does not exist")

        teams = storage.read_teams()
        if any(t.get("name") == name for t in teams):
            raise ValueError(f"Team with name '{name}' already exists")

        team_id = str(uuid.uuid4())
        team_record = {
            "id": team_id,
            "name": name,
            "description": description,
            "admin": admin,
            "creation_time": self._now(),
            "users": [],
        }
        teams.append(team_record)
        storage.write_teams(teams)
        return json.dumps({"id": team_id})

    def describe_team(self, request: str) -> str:
        """Describe a team. Input: {"id": "<team_id>"}. Output: {name, description, creation_time, admin}."""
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
        for t in teams:
            if t.get("id") == team_id:
                return json.dumps(
                    {
                        "name": t.get("name", ""),
                        "description": t.get("description", ""),
                        "creation_time": t.get("creation_time", ""),
                        "admin": t.get("admin", ""),
                    }
                )

        raise ValueError(f"Team with id '{team_id}' not found")

    def update_team(self, request: str) -> str:
        """Update a team. Input: {id, team: {name, description, admin}}. Output: {"id": "<team_id>"}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload or "team" not in payload:
            raise ValueError("Missing required fields: id, team")

        team_id = payload["id"]
        update_data = payload["team"]

        if not isinstance(team_id, str):
            raise TypeError("id must be a string")
        if not isinstance(update_data, dict):
            raise TypeError("team must be an object")

        name = update_data.get("name")
        description = update_data.get("description")
        admin = update_data.get("admin")

        if name is not None:
            if not isinstance(name, str):
                raise TypeError("name must be a string")
            if len(name) > MAX_NAME_LENGTH:
                raise ValueError(f"name must be at most {MAX_NAME_LENGTH} characters")

        if description is not None:
            if not isinstance(description, str):
                raise TypeError("description must be a string")
            if len(description) > MAX_DESCRIPTION_LENGTH:
                raise ValueError(f"description must be at most {MAX_DESCRIPTION_LENGTH} characters")

        if admin is not None:
            if not isinstance(admin, str):
                raise TypeError("admin must be a string")
            if not self._admin_exists(admin):
                raise ValueError(f"Admin user with id '{admin}' does not exist")

        teams = storage.read_teams()
        for t in teams:
            if t.get("id") == team_id:
                if name is not None:
                    if name != t.get("name"):
                        if any(other.get("name") == name for other in teams if other.get("id") != team_id):
                            raise ValueError(f"Team with name '{name}' already exists")
                        t["name"] = name
                if description is not None:
                    t["description"] = description
                if admin is not None:
                    t["admin"] = admin
                storage.write_teams(teams)
                return json.dumps({"id": team_id})

        raise ValueError(f"Team with id '{team_id}' not found")

    def _validate_member_ids(self, user_ids):
        """Validate that all user_ids exist in users.json."""
        users = storage.read_users()
        existing_ids = {u.get("id") for u in users}
        for uid in user_ids:
            if not isinstance(uid, str):
                raise TypeError("Each user id must be a string")
            if uid not in existing_ids:
                raise ValueError(f"User with id '{uid}' does not exist")

    def add_users_to_team(self, request: str):
        """Add users to a team. Input: {id, users: [user_id, ...]}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload or "users" not in payload:
            raise ValueError("Missing required fields: id, users")

        team_id = payload["id"]
        user_ids = payload["users"]

        if not isinstance(team_id, str):
            raise TypeError("id must be a string")
        if not isinstance(user_ids, list):
            raise TypeError("users must be a list")

        teams = storage.read_teams()
        target_team = None
        for t in teams:
            if t.get("id") == team_id:
                target_team = t
                break

        if target_team is None:
            raise ValueError(f"Team with id '{team_id}' not found")

        self._validate_member_ids(user_ids)

        current_members = target_team.get("users", [])
        if not isinstance(current_members, list):
            raise ValueError(f"Team '{team_id}' has invalid membership data")

        current_member_set = set(current_members)
        unique_new_members = []
        for uid in user_ids:
            if uid in current_member_set:
                raise ValueError(f"User with id '{uid}' is already a member of team '{team_id}'")
            if uid not in unique_new_members:
                unique_new_members.append(uid)

        new_count = len(current_member_set) + len(unique_new_members)
        if new_count > MAX_TEAM_MEMBERS:
            raise ValueError(f"Team membership limit of {MAX_TEAM_MEMBERS} would be exceeded")

        target_team["users"] = current_members + unique_new_members
        storage.write_teams(teams)

    def remove_users_from_team(self, request: str):
        """Remove users from a team. Input: {id, users: [user_id, ...]}."""
        try:
            payload = json.loads(request)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON in request") from exc

        if not isinstance(payload, dict) or "id" not in payload or "users" not in payload:
            raise ValueError("Missing required fields: id, users")

        team_id = payload["id"]
        user_ids = payload["users"]

        if not isinstance(team_id, str):
            raise TypeError("id must be a string")
        if not isinstance(user_ids, list):
            raise TypeError("users must be a list")

        teams = storage.read_teams()
        target_team = None
        for t in teams:
            if t.get("id") == team_id:
                target_team = t
                break

        if target_team is None:
            raise ValueError(f"Team with id '{team_id}' not found")

        current_members = set(target_team.get("users", []))
        for uid in user_ids:
            if not isinstance(uid, str):
                raise TypeError("Each user id must be a string")
            if uid not in current_members:
                raise ValueError(f"User with id '{uid}' is not a member of team '{team_id}'")

        target_team["users"] = list(current_members - set(user_ids))
        storage.write_teams(teams)

    def list_team_users(self, request: str):
        """List users of a team. Input: {"id": "<team_id>"}. Output: list of {id, name, display_name}."""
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
        target_team = None
        for t in teams:
            if t.get("id") == team_id:
                target_team = t
                break

        if target_team is None:
            raise ValueError(f"Team with id '{team_id}' not found")

        users = storage.read_users()
        user_map = {u.get("id"): u for u in users}
        member_ids = target_team.get("users", [])
        if not isinstance(member_ids, list):
            raise ValueError(f"Team '{team_id}' has invalid membership data")
        result = []
        for uid in member_ids:
            user = user_map.get(uid)
            if user is None:
                raise ValueError(
                    f"Membership references nonexistent user id '{uid}' in team '{team_id}'"
                )
            result.append(
                {
                    "id": user.get("id", ""),
                    "name": user.get("name", ""),
                    "display_name": user.get("display_name", ""),
                }
            )

        return json.dumps(result)

    def list_teams(self) -> str:
        """List all teams. Output: list of {name, description, creation_time, admin}."""
        teams = storage.read_teams()
        result = [
            {
                "name": t.get("name", ""),
                "description": t.get("description", ""),
                "creation_time": t.get("creation_time", ""),
                "admin": t.get("admin", ""),
            }
            for t in teams
        ]
        return json.dumps(result)