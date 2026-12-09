import json
import os
import shutil
import tempfile

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

import storage
from django.test import SimpleTestCase
from django.test import override_settings
from django.urls import reverse

from implementations.user import User
from implementations.team import Team
from implementations.project_board import ProjectBoard
import implementations.project_board as project_board_module


@override_settings(ALLOWED_HOSTS=["testserver", "127.0.0.1", "localhost"])
class UserApiTests(SimpleTestCase):
    def setUp(self):
        self.original_db_dir = storage.DB_DIR
        self.temp_root = tempfile.mkdtemp()
        storage.DB_DIR = self.temp_root

    def tearDown(self):
        storage.DB_DIR = self.original_db_dir
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def test_create_user_success(self):
        response = self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice", "display_name": "Alice"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertIn("id", body)

    def test_create_user_duplicate_name(self):
        self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice", "display_name": "Alice"}),
            content_type="application/json",
        )
        response = self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice", "display_name": "Alice 2"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)

    def test_create_user_invalid_json(self):
        response = self.client.post(
            reverse("user_collection"),
            data="{",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_create_user_missing_fields(self):
        response = self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_list_users_empty_and_created(self):
        empty_response = self.client.get(reverse("user_collection"))
        self.assertEqual(empty_response.status_code, 200)
        self.assertEqual(empty_response.json(), [])

        self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice", "display_name": "Alice"}),
            content_type="application/json",
        )
        response = self.client.get(reverse("user_collection"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

    def test_describe_user_success(self):
        created = self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice", "display_name": "Alice"}),
            content_type="application/json",
        )
        user_id = created.json()["id"]
        response = self.client.get(reverse("user_detail", args=[user_id]))
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["name"], "alice")
        self.assertIn("creation_time", body)

    def test_describe_user_not_found(self):
        response = self.client.get(reverse("user_detail", args=["missing-user"]))
        self.assertEqual(response.status_code, 404)

    def test_update_user_success(self):
        created = self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice", "display_name": "Alice"}),
            content_type="application/json",
        )
        user_id = created.json()["id"]
        response = self.client.put(
            reverse("user_detail", args=[user_id]),
            data=json.dumps({
                "user": {
                    "name": "alice",
                    "display_name": "Alicia",
                }
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], user_id)

    def test_update_user_name_change_is_conflict(self):
        created = self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice", "display_name": "Alice"}),
            content_type="application/json",
        )
        user_id = created.json()["id"]
        response = self.client.put(
            reverse("user_detail", args=[user_id]),
            data=json.dumps({
                "user": {
                    "name": "changed",
                    "display_name": "Alicia",
                }
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 409)

    def test_update_user_not_found(self):
        response = self.client.put(
            reverse("user_detail", args=["missing-user"]),
            data=json.dumps({
                "user": {
                    "name": "alice",
                    "display_name": "Alice",
                }
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 404)

    def test_get_user_teams_empty_and_not_found(self):
        created = self.client.post(
            reverse("user_collection"),
            data=json.dumps({"name": "alice", "display_name": "Alice"}),
            content_type="application/json",
        )
        user_id = created.json()["id"]
        response = self.client.get(reverse("get_user_teams", args=[user_id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

        missing = self.client.get(
            reverse("get_user_teams", args=["missing-user"])
        )
        self.assertEqual(missing.status_code, 404)


@override_settings(ALLOWED_HOSTS=["testserver", "127.0.0.1", "localhost"])
class TeamApiTests(SimpleTestCase):
    def setUp(self):
        self.original_db_dir = storage.DB_DIR
        self.temp_root = tempfile.mkdtemp()
        storage.DB_DIR = self.temp_root

    def tearDown(self):
        storage.DB_DIR = self.original_db_dir
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def _create_user(self, name="admin", display_name="Admin"):
        result = User().create_user(
            json.dumps({"name": name, "display_name": display_name})
        )
        return json.loads(result)["id"]

    def _create_team(self, name="Alpha", admin_id=None):
        if admin_id is None:
            admin_id = self._create_user()
        response = self.client.post(
            reverse("team_collection"),
            data=json.dumps({
                "name": name,
                "description": "First team",
                "admin": admin_id,
            }),
            content_type="application/json",
        )
        return response

    def test_create_team_success(self):
        admin_id = self._create_user()
        response = self._create_team(admin_id=admin_id)
        self.assertEqual(response.status_code, 201)
        self.assertIn("id", response.json())

    def test_create_team_missing_fields_and_invalid_json(self):
        missing = self.client.post(
            reverse("team_collection"),
            data=json.dumps({"name": "Alpha"}),
            content_type="application/json",
        )
        self.assertEqual(missing.status_code, 400)

        invalid = self.client.post(
            reverse("team_collection"),
            data="{",
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 400)

    def test_create_team_duplicate_name_and_nonexistent_admin(self):
        admin_id = self._create_user()
        first = self._create_team(name="Alpha", admin_id=admin_id)
        self.assertEqual(first.status_code, 201)

        duplicate = self._create_team(name="Alpha", admin_id=admin_id)
        self.assertEqual(duplicate.status_code, 409)

        nonexistent = self.client.post(
            reverse("team_collection"),
            data=json.dumps({
                "name": "Beta",
                "description": "Second team",
                "admin": "missing-user",
            }),
            content_type="application/json",
        )
        self.assertEqual(nonexistent.status_code, 404)

    def test_list_teams(self):
        admin_id = self._create_user()
        self._create_team(admin_id=admin_id)
        response = self.client.get(reverse("team_collection"))
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]["name"], "Alpha")

    def test_describe_team_success_and_not_found(self):
        admin_id = self._create_user()
        created = self._create_team(admin_id=admin_id)
        team_id = created.json()["id"]

        response = self.client.get(reverse("team_detail", args=[team_id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Alpha")

        missing = self.client.get(reverse("team_detail", args=["missing-team"]))
        self.assertEqual(missing.status_code, 404)

    def test_update_team_success(self):
        admin_id = self._create_user()
        created = self._create_team(admin_id=admin_id)
        team_id = created.json()["id"]

        response = self.client.put(
            reverse("team_detail", args=[team_id]),
            data=json.dumps({
                "team": {
                    "name": "Beta",
                    "description": "Updated team",
                    "admin": admin_id,
                }
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], team_id)

        described = self.client.get(reverse("team_detail", args=[team_id]))
        self.assertEqual(described.json()["name"], "Beta")

    def test_update_team_duplicate_name_and_not_found(self):
        admin_id = self._create_user()
        first = self._create_team(name="Alpha", admin_id=admin_id)
        second = self._create_team(name="Beta", admin_id=admin_id)

        duplicate = self.client.put(
            reverse("team_detail", args=[first.json()["id"]]),
            data=json.dumps({
                "team": {
                    "name": "Beta",
                    "description": "Duplicate",
                    "admin": admin_id,
                }
            }),
            content_type="application/json",
        )
        self.assertEqual(duplicate.status_code, 409)

        missing = self.client.put(
            reverse("team_detail", args=["missing-team"]),
            data=json.dumps({
                "team": {
                    "name": "Missing",
                    "description": "Missing",
                    "admin": admin_id,
                }
            }),
            content_type="application/json",
        )
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(second.status_code, 201)

    def test_add_users_to_team_success_duplicate_and_limit(self):
        admin_id = self._create_user("admin", "Admin")
        member_id = self._create_user("member", "Member")
        created = self._create_team(admin_id=admin_id)
        team_id = created.json()["id"]

        added = self.client.post(
            reverse("team_users", args=[team_id]),
            data=json.dumps({"users": [member_id]}),
            content_type="application/json",
        )
        self.assertEqual(added.status_code, 200)
        self.assertEqual(added.json(), {"status": "success"})

        duplicate = self.client.post(
            reverse("team_users", args=[team_id]),
            data=json.dumps({"users": [member_id]}),
            content_type="application/json",
        )
        self.assertEqual(duplicate.status_code, 409)

    def test_add_users_nonexistent_user_and_team(self):
        admin_id = self._create_user()
        created = self._create_team(admin_id=admin_id)
        team_id = created.json()["id"]

        missing_user = self.client.post(
            reverse("team_users", args=[team_id]),
            data=json.dumps({"users": ["missing-user"]}),
            content_type="application/json",
        )
        self.assertEqual(missing_user.status_code, 404)

        missing_team = self.client.post(
            reverse("team_users", args=["missing-team"]),
            data=json.dumps({"users": [admin_id]}),
            content_type="application/json",
        )
        self.assertEqual(missing_team.status_code, 404)

    def test_remove_users_from_team_and_list_team_users(self):
        admin_id = self._create_user("admin", "Admin")
        member_id = self._create_user("member", "Member")
        created = self._create_team(admin_id=admin_id)
        team_id = created.json()["id"]

        added = self.client.post(
            reverse("team_users", args=[team_id]),
            data=json.dumps({"users": [member_id]}),
            content_type="application/json",
        )
        self.assertEqual(added.status_code, 200)

        listed = self.client.get(reverse("team_users", args=[team_id]))
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json()), 1)
        self.assertEqual(listed.json()[0]["id"], member_id)

        removed = self.client.delete(
            reverse("team_users", args=[team_id]),
            data=json.dumps({"users": [member_id]}),
            content_type="application/json",
        )
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(removed.json(), {"status": "success"})

        listed_after = self.client.get(reverse("team_users", args=[team_id]))
        self.assertEqual(listed_after.status_code, 200)
        self.assertEqual(listed_after.json(), [])

    def test_remove_nonmember_and_invalid_json(self):
        admin_id = self._create_user()
        member_id = self._create_user("member", "Member")
        created = self._create_team(admin_id=admin_id)
        team_id = created.json()["id"]

        nonmember = self.client.delete(
            reverse("team_users", args=[team_id]),
            data=json.dumps({"users": [member_id]}),
            content_type="application/json",
        )
        self.assertEqual(nonmember.status_code, 409)

        invalid = self.client.post(
            reverse("team_users", args=[team_id]),
            data="{",
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 400)

    def test_team_membership_limit(self):
        admin_id = self._create_user("admin", "Admin")
        created = self._create_team(admin_id=admin_id)
        team_id = created.json()["id"]
        member_ids = []

        for index in range(50):
            member_ids.append(
                self._create_user(f"member{index}", f"Member {index}")
            )

        added = self.client.post(
            reverse("team_users", args=[team_id]),
            data=json.dumps({"users": member_ids}),
            content_type="application/json",
        )
        self.assertEqual(added.status_code, 200)

        extra_id = self._create_user("extra", "Extra")
        rejected = self.client.post(
            reverse("team_users", args=[team_id]),
            data=json.dumps({"users": [extra_id]}),
            content_type="application/json",
        )
        self.assertEqual(rejected.status_code, 422)


@override_settings(ALLOWED_HOSTS=["testserver", "127.0.0.1", "localhost"])
class ProjectBoardApiTests(SimpleTestCase):
    def setUp(self):
        self.original_db_dir = storage.DB_DIR
        self.original_project_root = project_board_module._PROJECT_ROOT
        self.temp_root = tempfile.mkdtemp()
        storage.DB_DIR = self.temp_root
        project_board_module._PROJECT_ROOT = self.temp_root

    def tearDown(self):
        storage.DB_DIR = self.original_db_dir
        project_board_module._PROJECT_ROOT = self.original_project_root
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def _create_user(self, name="admin", display_name="Admin"):
        result = User().create_user(
            json.dumps({"name": name, "display_name": display_name})
        )
        return json.loads(result)["id"]

    def _create_team(self, admin_id, name="Alpha"):
        result = Team().create_team(
            json.dumps({
                "name": name,
                "description": "Team description",
                "admin": admin_id,
            })
        )
        return json.loads(result)["id"]

    def _create_board(self, team_id, name="Board A"):
        response = self.client.post(
            reverse("board_collection"),
            data=json.dumps({
                "name": name,
                "description": "Board description",
                "team_id": team_id,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        return response

    def test_create_board_success_missing_invalid_duplicate_and_missing_team(self):
        admin_id = self._create_user()
        team_id = self._create_team(admin_id)

        created = self._create_board(team_id)
        self.assertEqual(created.status_code, 201)
        self.assertIn("id", created.json())

        missing = self.client.post(
            reverse("board_collection"),
            data=json.dumps({"name": "Board B"}),
            content_type="application/json",
        )
        self.assertEqual(missing.status_code, 400)

        invalid = self.client.post(
            reverse("board_collection"),
            data="{",
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 400)

        nonexistent = self.client.post(
            reverse("board_collection"),
            data=json.dumps({
                "name": "Board C",
                "description": "desc",
                "team_id": "missing-team",
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(nonexistent.status_code, 404)

        duplicate = self._create_board(team_id, "Board A")
        self.assertEqual(duplicate.status_code, 409)

    def test_close_board_success_incomplete_not_found_already_closed(self):
        admin_id = self._create_user()
        team_id = self._create_team(admin_id)
        created = self._create_board(team_id)
        board_id = created.json()["id"]

        task_result = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Task A",
                "description": "Task description",
                "user_id": admin_id,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(task_result.status_code, 201)
        task_id = task_result.json()["id"]

        incomplete = self.client.post(
            reverse("board_close", args=[board_id]),
            data="",
            content_type="application/json",
        )
        self.assertEqual(incomplete.status_code, 409)

        updated = self.client.put(
            reverse("task_status", args=[task_id]),
            data=json.dumps({"status": "COMPLETE"}),
            content_type="application/json",
        )
        self.assertEqual(updated.status_code, 200)

        closed = self.client.post(
            reverse("board_close", args=[board_id]),
            data="",
            content_type="application/json",
        )
        self.assertEqual(closed.status_code, 200)

        already_closed = self.client.post(
            reverse("board_close", args=[board_id]),
            data="",
            content_type="application/json",
        )
        self.assertEqual(already_closed.status_code, 409)

        missing = self.client.post(
            reverse("board_close", args=["missing-board"]),
            data="",
            content_type="application/json",
        )
        self.assertEqual(missing.status_code, 404)

    def test_add_task_success_missing_invalid_nonexistent_duplicate_and_no_team(self):
        admin_id = self._create_user("worker", "Worker")
        team_id = self._create_team(admin_id)
        created = self._create_board(team_id)
        self.assertEqual(created.status_code, 201)

        success = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Task A",
                "description": "Task description",
                "user_id": admin_id,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(success.status_code, 201)

        duplicate = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Task A",
                "description": "Another description",
                "user_id": admin_id,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(duplicate.status_code, 409)

        missing_fields = self.client.post(
            reverse("task_collection"),
            data=json.dumps({"title": "Task B"}),
            content_type="application/json",
        )
        self.assertEqual(missing_fields.status_code, 400)

        invalid = self.client.post(
            reverse("task_collection"),
            data="{",
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 400)

        nonexistent = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Task C",
                "description": "desc",
                "user_id": "missing-user",
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(nonexistent.status_code, 404)

        no_team_user = self._create_user("loner", "Loner")
        no_team = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Task D",
                "description": "desc",
                "user_id": no_team_user,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(no_team.status_code, 404)

    def test_add_task_multiple_teams_multiple_boards_closed_and_no_board(self):
        shared_id = self._create_user("shared", "Shared")
        team1_id = self._create_team(shared_id, "Team One")

        second_admin_id = self._create_user("second-admin", "Second Admin")
        team2_id = self._create_team(second_admin_id, "Team Two")
        Team().add_users_to_team(
            json.dumps({"id": team2_id, "users": [shared_id]})
        )

        multiple_teams = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Ambiguous",
                "description": "desc",
                "user_id": shared_id,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(multiple_teams.status_code, 409)

        another_user = self._create_user("multi", "Multi")
        another_team_id = self._create_team(another_user, "Multiple Boards")
        self._create_board(another_team_id, "Board One")
        self._create_board(another_team_id, "Board Two")
        multiple_boards = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Ambiguous Board",
                "description": "desc",
                "user_id": another_user,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(multiple_boards.status_code, 409)

        no_board_user = self._create_user("noboard", "No Board")
        self._create_team(no_board_user, "No Board Team")
        no_board = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "No Board Task",
                "description": "desc",
                "user_id": no_board_user,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(no_board.status_code, 404)

        closed_user = self._create_user("closed", "Closed")
        closed_team_id = self._create_team(closed_user, "Closed Team")
        closed_board = self._create_board(closed_team_id, "Closed Board")
        board_id = closed_board.json()["id"]
        close_result = self.client.post(
            reverse("board_close", args=[board_id]),
            data="",
            content_type="application/json",
        )
        self.assertEqual(close_result.status_code, 200)

        closed_task = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Closed Board Task",
                "description": "desc",
                "user_id": closed_user,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        self.assertEqual(closed_task.status_code, 409)

    def test_update_task_status_success_invalid_missing_and_nonexistent(self):
        admin_id = self._create_user()
        team_id = self._create_team(admin_id)
        self._create_board(team_id)
        task_result = self.client.post(
            reverse("task_collection"),
            data=json.dumps({
                "title": "Status Task",
                "description": "desc",
                "user_id": admin_id,
                "creation_time": "2026-12-09T20:00:00+05:30",
            }),
            content_type="application/json",
        )
        task_id = task_result.json()["id"]

        updated = self.client.put(
            reverse("task_status", args=[task_id]),
            data=json.dumps({"status": "IN_PROGRESS"}),
            content_type="application/json",
        )
        self.assertEqual(updated.status_code, 200)

        invalid = self.client.put(
            reverse("task_status", args=[task_id]),
            data=json.dumps({"status": "INVALID"}),
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 422)

        missing_status = self.client.put(
            reverse("task_status", args=[task_id]),
            data=json.dumps({}),
            content_type="application/json",
        )
        self.assertEqual(missing_status.status_code, 400)

        invalid_json = self.client.put(
            reverse("task_status", args=[task_id]),
            data="{",
            content_type="application/json",
        )
        self.assertEqual(invalid_json.status_code, 400)

        missing_task = self.client.put(
            reverse("task_status", args=["missing-task"]),
            data=json.dumps({"status": "OPEN"}),
            content_type="application/json",
        )
        self.assertEqual(missing_task.status_code, 404)

    def test_list_boards_success_empty_and_nonexistent_team(self):
        admin_id = self._create_user()
        team_id = self._create_team(admin_id)

        empty = self.client.get(reverse("team_boards", args=[team_id]))
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.json(), [])

        self._create_board(team_id, "Board A")
        listed = self.client.get(reverse("team_boards", args=[team_id]))
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json()), 1)

        missing = self.client.get(
            reverse("team_boards", args=["missing-team"])
        )
        self.assertEqual(missing.status_code, 404)

    def test_export_board_success_and_nonexistent(self):
        admin_id = self._create_user()
        team_id = self._create_team(admin_id)
        created = self._create_board(team_id)
        board_id = created.json()["id"]

        response = self.client.post(
            reverse("board_export", args=[board_id]),
            data="",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        out_file = response.json()["out_file"]
        self.assertEqual(out_file, f"board_{board_id}.txt")

        export_path = os.path.join(
            self.temp_root,
            "out",
            out_file,
        )
        self.assertTrue(os.path.isfile(export_path))

        missing = self.client.post(
            reverse("board_export", args=["missing-board"]),
            data="",
            content_type="application/json",
        )
        self.assertEqual(missing.status_code, 404)
