"""
Focused tests for the User business-logic implementation.

Uses temporary storage directories so the actual project db/ files
are never unintentionally modified.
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
from implementations.user import User


class UserImplementationTests(unittest.TestCase):
    def setUp(self):
        self.original_db_dir = storage.DB_DIR
        self.temp_root = tempfile.mkdtemp()
        storage.DB_DIR = self.temp_root
        self.user_impl = User()

    def tearDown(self):
        storage.DB_DIR = self.original_db_dir
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def _req(self, payload):
        return json.dumps(payload)

    def test_successful_user_creation(self):
        resp = self.user_impl.create_user(self._req({"name": "alice", "display_name": "Alice"}))
        data = json.loads(resp)
        self.assertIn("id", data)
        users = storage.read_users()
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["name"], "alice")
        self.assertEqual(users[0]["id"], data["id"])
        self.assertIn("creation_time", users[0])

    def test_duplicate_username_raises(self):
        self.user_impl.create_user(self._req({"name": "bob", "display_name": "Bob"}))
        with self.assertRaises(ValueError):
            self.user_impl.create_user(self._req({"name": "bob", "display_name": "Bob2"}))

    def test_missing_required_fields(self):
        with self.assertRaises(ValueError):
            self.user_impl.create_user(self._req({"name": "x"}))
        with self.assertRaises(ValueError):
            self.user_impl.create_user(self._req({"display_name": "x"}))
        with self.assertRaises(ValueError):
            self.user_impl.create_user(self._req({}))

    def test_invalid_data_types(self):
        with self.assertRaises(TypeError):
            self.user_impl.create_user(self._req({"name": 123, "display_name": "x"}))
        with self.assertRaises(TypeError):
            self.user_impl.create_user(self._req({"name": "x", "display_name": 456}))

    def test_name_length_restriction(self):
        with self.assertRaises(ValueError):
            self.user_impl.create_user(self._req({"name": "a" * 65, "display_name": "ok"}))
        resp = self.user_impl.create_user(self._req({"name": "a" * 64, "display_name": "ok"}))
        self.assertIn("id", json.loads(resp))

    def test_display_name_length_restriction_create(self):
        with self.assertRaises(ValueError):
            self.user_impl.create_user(self._req({"name": "n", "display_name": "a" * 65}))
        resp = self.user_impl.create_user(self._req({"name": "n", "display_name": "a" * 64}))
        self.assertIn("id", json.loads(resp))

    def test_list_users(self):
        self.user_impl.create_user(self._req({"name": "u1", "display_name": "U1"}))
        self.user_impl.create_user(self._req({"name": "u2", "display_name": "U2"}))
        data = json.loads(self.user_impl.list_users())
        self.assertEqual(len(data), 2)
        names = [u["name"] for u in data]
        self.assertIn("u1", names)
        self.assertIn("u2", names)
        for u in data:
            self.assertIn("name", u)
            self.assertIn("display_name", u)
            self.assertIn("creation_time", u)
            self.assertNotIn("id", u)

    def test_describe_existing_user(self):
        create_resp = self.user_impl.create_user(self._req({"name": "dave", "display_name": "Dave"}))
        user_id = json.loads(create_resp)["id"]
        data = json.loads(self.user_impl.describe_user(self._req({"id": user_id})))
        self.assertEqual(data["name"], "dave")
        self.assertEqual(data["description"], "")
        self.assertIn("creation_time", data)

    def test_describe_nonexistent_user(self):
        with self.assertRaises(ValueError):
            self.user_impl.describe_user(self._req({"id": str(uuid.uuid4())}))

    def test_describe_missing_id(self):
        with self.assertRaises(ValueError):
            self.user_impl.describe_user(self._req({}))

    def test_update_display_name(self):
        create_resp = self.user_impl.create_user(self._req({"name": "eve", "display_name": "Eve"}))
        user_id = json.loads(create_resp)["id"]
        resp = self.user_impl.update_user(self._req({"id": user_id, "user": {"name": "eve", "display_name": "Evelyn"}}))
        self.assertEqual(json.loads(resp)["id"], user_id)
        updated = [u for u in storage.read_users() if u["id"] == user_id][0]
        self.assertEqual(updated["display_name"], "Evelyn")
        self.assertEqual(updated["name"], "eve")

    def test_update_attempting_to_change_username_raises(self):
        create_resp = self.user_impl.create_user(self._req({"name": "frank", "display_name": "Frank"}))
        user_id = json.loads(create_resp)["id"]
        with self.assertRaises(ValueError):
            self.user_impl.update_user(self._req({"id": user_id, "user": {"name": "changed", "display_name": "Frank"}}))

    def test_update_nonexistent_user(self):
        with self.assertRaises(ValueError):
            self.user_impl.update_user(self._req({"id": str(uuid.uuid4()), "user": {"name": "x", "display_name": "y"}}))

    def test_get_user_teams_no_teams(self):
        create_resp = self.user_impl.create_user(self._req({"name": "loner", "display_name": "Loner"}))
        user_id = json.loads(create_resp)["id"]
        data = json.loads(self.user_impl.get_user_teams(self._req({"id": user_id})))
        self.assertEqual(data, [])

    def test_persistence_after_reread(self):
        self.user_impl.create_user(self._req({"name": "persist", "display_name": "Persist"}))
        users = storage.read_users()
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["name"], "persist")


if __name__ == "__main__":
    unittest.main()