"""
Tests for the Team business-logic implementation using temporary storage.
"""

import json
import os
import shutil
import sys
import tempfile
import uuid
import unittest

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import storage
from implementations.team import Team
from implementations.user import User


class TeamImplementationTests(unittest.TestCase):
    def setUp(self):
        self.original_db_dir = storage.DB_DIR
        self.temp_root = tempfile.mkdtemp()
        storage.DB_DIR = self.temp_root
        self.team_impl = Team()
        self.user_impl = User()

    def tearDown(self):
        storage.DB_DIR = self.original_db_dir
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def _req(self, payload):
        return json.dumps(payload)

    def _create_user(self, name="user1", display_name="User One"):
        resp = self.user_impl.create_user(self._req({"name": name, "display_name": display_name}))
        return json.loads(resp)["id"]

    def test_successful_team_creation(self):
        admin_id = self._create_user("admin1", "Admin One")
        resp = self.team_impl.create_team(self._req({
            "name": "Alpha Team",
            "description": "First team",
            "admin": admin_id,
        }))
        data = json.loads(resp)
        self.assertIn("id", data)
        teams = storage.read_teams()
        self.assertEqual(len(teams), 1)
        self.assertEqual(teams[0]["name"], "Alpha Team")
        self.assertEqual(teams[0]["admin"], admin_id)
        self.assertEqual(teams[0]["users"], [])
        self.assertIn("creation_time", teams[0])

    def test_duplicate_team_name_raises(self):
        admin_id = self._create_user("admin1", "Admin One")
        self.team_impl.create_team(self._req({
            "name": "Alpha Team", "description": "First", "admin": admin_id,
        }))
        with self.assertRaises(ValueError):
            self.team_impl.create_team(self._req({
                "name": "Alpha Team", "description": "Second", "admin": admin_id,
            }))

    def test_invalid_administrator_raises(self):
        with self.assertRaises(ValueError):
            self.team_impl.create_team(self._req({
                "name": "Alpha Team", "description": "First",
                "admin": str(uuid.uuid4()),
            }))

    def test_missing_required_fields(self):
        with self.assertRaises(ValueError):
            self.team_impl.create_team(self._req({"name": "x", "description": "y"}))
        with self.assertRaises(ValueError):
            self.team_impl.create_team(self._req({"name": "x", "admin": "abc"}))
        with self.assertRaises(ValueError):
            self.team_impl.create_team(self._req({}))

    def test_invalid_data_types(self):
        with self.assertRaises(TypeError):
            self.team_impl.create_team(self._req({"name": 123, "description": "x", "admin": "a"}))
        with self.assertRaises(TypeError):
            self.team_impl.create_team(self._req({"name": "x", "description": 456, "admin": "a"}))
        with self.assertRaises(TypeError):
            self.team_impl.create_team(self._req({"name": "x", "description": "y", "admin": 789}))

    def test_name_length_restriction(self):
        admin_id = self._create_user()
        with self.assertRaises(ValueError):
            self.team_impl.create_team(self._req({
                "name": "a" * 65, "description": "ok", "admin": admin_id,
            }))
        resp = self.team_impl.create_team(self._req({
            "name": "a" * 64, "description": "ok", "admin": admin_id,
        }))
        self.assertIn("id", json.loads(resp))

    def test_description_length_restriction(self):
        admin_id = self._create_user()
        with self.assertRaises(ValueError):
            self.team_impl.create_team(self._req({
                "name": "ok", "description": "a" * 129, "admin": admin_id,
            }))
        resp = self.team_impl.create_team(self._req({
            "name": "ok", "description": "a" * 128, "admin": admin_id,
        }))
        self.assertIn("id", json.loads(resp))

    def test_update_team_details(self):
        admin_id = self._create_user()
        create_resp = self.team_impl.create_team(self._req({
            "name": "Gamma", "description": "old", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        resp = self.team_impl.update_team(self._req({
            "id": team_id,
            "team": {"name": "Gamma Updated", "description": "new desc", "admin": admin_id},
        }))
        self.assertEqual(json.loads(resp)["id"], team_id)
        data = json.loads(self.team_impl.describe_team(self._req({"id": team_id})))
        self.assertEqual(data["name"], "Gamma Updated")
        self.assertEqual(data["description"], "new desc")

    def test_update_team_new_admin(self):
        admin_id = self._create_user("admin1", "Admin One")
        new_admin_id = self._create_user("admin2", "Admin Two")
        create_resp = self.team_impl.create_team(self._req({
            "name": "Delta", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        self.team_impl.update_team(self._req({
            "id": team_id,
            "team": {"name": "Delta", "description": "d", "admin": new_admin_id},
        }))
        data = json.loads(self.team_impl.describe_team(self._req({"id": team_id})))
        self.assertEqual(data["admin"], new_admin_id)

    def test_update_team_invalid_admin(self):
        admin_id = self._create_user()
        create_resp = self.team_impl.create_team(self._req({
            "name": "Epsilon", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        with self.assertRaises(ValueError):
            self.team_impl.update_team(self._req({
                "id": team_id,
                "team": {"name": "Epsilon", "description": "d", "admin": str(uuid.uuid4())},
            }))

    def test_update_nonexistent_team(self):
        with self.assertRaises(ValueError):
            self.team_impl.update_team(self._req({
                "id": str(uuid.uuid4()),
                "team": {"name": "x", "description": "y", "admin": "a"},
            }))

    def test_list_teams(self):
        admin_id = self._create_user()
        self.team_impl.create_team(self._req({"name": "T1", "description": "d1", "admin": admin_id}))
        self.team_impl.create_team(self._req({"name": "T2", "description": "d2", "admin": admin_id}))
        data = json.loads(self.team_impl.list_teams())
        self.assertEqual(len(data), 2)
        names = [t["name"] for t in data]
        self.assertIn("T1", names)
        self.assertIn("T2", names)
        for t in data:
            self.assertIn("name", t)
            self.assertIn("description", t)
            self.assertIn("creation_time", t)
            self.assertIn("admin", t)

    def test_describe_existing_team(self):
        admin_id = self._create_user()
        create_resp = self.team_impl.create_team(self._req({
            "name": "Beta", "description": "desc", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        data = json.loads(self.team_impl.describe_team(self._req({"id": team_id})))
        self.assertEqual(data["name"], "Beta")
        self.assertEqual(data["description"], "desc")
        self.assertEqual(data["admin"], admin_id)

    def test_add_users_to_team(self):
        admin_id = self._create_user("admin1", "Admin One")
        member_id = self._create_user("member1", "Member One")
        create_resp = self.team_impl.create_team(self._req({
            "name": "Zeta", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        self.team_impl.add_users_to_team(self._req({
            "id": team_id, "users": [member_id],
        }))
        teams = storage.read_teams()
        updated = [t for t in teams if t["id"] == team_id][0]
        self.assertIn(member_id, updated["users"])

    def test_add_nonexistent_user_to_team(self):
        admin_id = self._create_user()
        create_resp = self.team_impl.create_team(self._req({
            "name": "Eta", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        with self.assertRaises(ValueError):
            self.team_impl.add_users_to_team(self._req({
                "id": team_id, "users": [str(uuid.uuid4())],
            }))

    def test_add_duplicate_membership_raises(self):
        admin_id = self._create_user("admin1", "Admin One")
        member_id = self._create_user("member1", "Member One")
        create_resp = self.team_impl.create_team(self._req({
            "name": "Theta", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        self.team_impl.add_users_to_team(self._req({"id": team_id, "users": [member_id]}))
        with self.assertRaises(ValueError):
            self.team_impl.add_users_to_team(self._req({"id": team_id, "users": [member_id]}))

    def test_add_duplicate_ids_in_request(self):
        admin_id = self._create_user("admin1", "Admin One")
        member_id = self._create_user("member1", "Member One")
        create_resp = self.team_impl.create_team(self._req({
            "name": "Duplicate Request", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        self.team_impl.add_users_to_team(self._req({
            "id": team_id, "users": [member_id, member_id],
        }))
        teams = storage.read_teams()
        team = [t for t in teams if t["id"] == team_id][0]
        self.assertEqual(team["users"], [member_id])

    def test_add_users_exceeds_max_members(self):
        admin_id = self._create_user("admin1", "Admin One")
        create_resp = self.team_impl.create_team(self._req({
            "name": "Limit Team", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        user_ids = []
        for i in range(50):
            uid = self._create_user(f"member{i}", f"Member {i}")
            user_ids.append(uid)
        self.team_impl.add_users_to_team(self._req({"id": team_id, "users": user_ids}))
        extra_uid = self._create_user("extra", "Extra")
        with self.assertRaises(ValueError):
            self.team_impl.add_users_to_team(self._req({"id": team_id, "users": [extra_uid]}))

    def test_remove_users_from_team(self):
        admin_id = self._create_user("admin1", "Admin One")
        member_id = self._create_user("member1", "Member One")
        create_resp = self.team_impl.create_team(self._req({
            "name": "Kappa", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        self.team_impl.add_users_to_team(self._req({"id": team_id, "users": [member_id]}))
        self.team_impl.remove_users_from_team(self._req({"id": team_id, "users": [member_id]}))
        teams = storage.read_teams()
        updated = [t for t in teams if t["id"] == team_id][0]
        self.assertNotIn(member_id, updated["users"])

    def test_remove_non_member_raises(self):
        admin_id = self._create_user("admin1", "Admin One")
        member_id = self._create_user("member1", "Member One")
        create_resp = self.team_impl.create_team(self._req({
            "name": "Lambda", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        with self.assertRaises(ValueError):
            self.team_impl.remove_users_from_team(self._req({"id": team_id, "users": [member_id]}))

    def test_remove_invalid_user_id(self):
        admin_id = self._create_user()
        create_resp = self.team_impl.create_team(self._req({
            "name": "Mu", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        with self.assertRaises(ValueError):
            self.team_impl.remove_users_from_team(self._req({
                "id": team_id, "users": [str(uuid.uuid4())],
            }))

    def test_list_team_users(self):
        admin_id = self._create_user("admin1", "Admin One")
        member_id = self._create_user("member1", "Member One")
        create_resp = self.team_impl.create_team(self._req({
            "name": "Nu", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        self.team_impl.add_users_to_team(self._req({"id": team_id, "users": [member_id]}))
        data = json.loads(self.team_impl.list_team_users(self._req({"id": team_id})))
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["id"], member_id)
        self.assertEqual(data[0]["name"], "member1")
        self.assertEqual(data[0]["display_name"], "Member One")

    def test_list_team_users_empty_membership(self):
        admin_id = self._create_user()
        create_resp = self.team_impl.create_team(self._req({
            "name": "Xi", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        data = json.loads(self.team_impl.list_team_users(self._req({"id": team_id})))
        self.assertEqual(data, [])

    def test_list_team_users_rejects_stale_membership_reference(self):
        admin_id = self._create_user()
        create_resp = self.team_impl.create_team(self._req({
            "name": "Stale", "description": "d", "admin": admin_id,
        }))
        team_id = json.loads(create_resp)["id"]
        teams = storage.read_teams()
        teams[0]["users"] = [str(uuid.uuid4())]
        storage.write_teams(teams)
        with self.assertRaises(ValueError):
            self.team_impl.list_team_users(self._req({"id": team_id}))

    def test_list_team_users_nonexistent_team(self):
        with self.assertRaises(ValueError):
            self.team_impl.list_team_users(self._req({"id": str(uuid.uuid4())}))

    def test_persistence_after_reread(self):
        admin_id = self._create_user()
        self.team_impl.create_team(self._req({"name": "Persist Team", "description": "d", "admin": admin_id}))
        teams = storage.read_teams()
        self.assertEqual(len(teams), 1)
        self.assertEqual(teams[0]["name"], "Persist Team")


if __name__ == "__main__":
    unittest.main()