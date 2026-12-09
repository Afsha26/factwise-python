"""
Tests for the ProjectBoard business-logic implementation using temporary storage.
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
from implementations.project_board import ProjectBoard
from implementations.user import User
from implementations.team import Team
import implementations.project_board as project_board_module


class BoardTestProxy:
    """Adapts JSON-returning board methods for concise test setup."""

    def __init__(self, implementation):
        self._implementation = implementation

    def create_board(self, request):
        return json.loads(self._implementation.create_board(request))

    def add_task(self, request):
        return json.loads(self._implementation.add_task(request))

    def close_board(self, request):
        return self._implementation.close_board(request)

    def update_task_status(self, request):
        return self._implementation.update_task_status(request)

    def list_boards(self, request):
        return self._implementation.list_boards(request)

    def export_board(self, request):
        return self._implementation.export_board(request)


class ProjectBoardImplementationTests(unittest.TestCase):
    def setUp(self):
        self.original_db_dir = storage.DB_DIR
        self.original_project_root = project_board_module._PROJECT_ROOT
        self.temp_root = tempfile.mkdtemp()
        storage.DB_DIR = self.temp_root
        project_board_module._PROJECT_ROOT = self.temp_root
        self.board_impl = ProjectBoard()
        self.user_impl = User()
        self.team_impl = Team()
        self.b = BoardTestProxy(self.board_impl)
        self.cu = self._create_user
        self.ct = self._create_team
        self.r = self._req

    def tearDown(self):
        storage.DB_DIR = self.original_db_dir
        project_board_module._PROJECT_ROOT = self.original_project_root
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def _req(self, payload):
        normalized = dict(payload)
        aliases = {
            "desc": "description",
            "ct": "creation_time",
            "uid": "user_id",
            "st": "status",
        }
        for alias, canonical in aliases.items():
            if alias in normalized:
                normalized.setdefault(canonical, normalized.pop(alias))
        return json.dumps(normalized)

    def _create_user(self, name="user1", display_name="User One"):
        resp = self.user_impl.create_user(self._req({"name": name, "display_name": display_name}))
        return json.loads(resp)["id"]

    def _create_team(self, admin_id, name="Team One", description="desc", n=None):
        if n is not None:
            name = n
        resp = self.team_impl.create_team(self._req({
            "name": name, "description": description, "admin": admin_id,
        }))
        return json.loads(resp)["id"]

    def test_successful_create_board(self):
        admin_id = self._create_user("admin1", "Admin One")
        team_id = self._create_team(admin_id, "Alpha Team", "First team")
        resp = self.board_impl.create_board(self._req({
            "name": "Board A",
            "description": "First board",
            "team_id": team_id,
            "creation_time": "2024-01-01T00:00:00+00:00",
        }))
        data = json.loads(resp)
        self.assertIn("id", data)
        boards = storage.read_boards()
        self.assertEqual(len(boards), 1)
        self.assertEqual(boards[0]["name"], "Board A")
        self.assertEqual(boards[0]["team_id"], team_id)
        self.assertEqual(boards[0]["status"], "OPEN")
        self.assertIsNone(boards[0]["end_time"])

    def test_duplicate_board_name_for_team_raises(self):
        admin_id = self._create_user("admin1", "Admin One")
        team_id = self._create_team(admin_id, "Alpha Team", "First team")
        self.board_impl.create_board(self._req({
            "name": "Board A", "description": "First board",
            "team_id": team_id, "creation_time": "2024-01-01T00:00:00+00:00",
        }))
        with self.assertRaises(ValueError):
            self.board_impl.create_board(self._req({
                "name": "Board A", "description": "Second board",
                "team_id": team_id, "creation_time": "2024-01-02T00:00:00+00:00",
            }))

    def test_minimal(self):
        self.assertTrue(True)

    def test_cb(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        b = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))
        d = b
        self.assertIn("id", d)
        bo = storage.read_boards()
        self.assertEqual(len(bo), 1)
        self.assertEqual(bo[0]["name"], "B1")
        self.assertEqual(bo[0]["team_id"], ti)
        self.assertEqual(bo[0]["status"], "OPEN")
        self.assertIsNone(bo[0]["end_time"])

    def test_cbnr(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))
        with self.assertRaises(ValueError):
            self.b.create_board(self.r({"name": "B1", "desc": "d2", "team_id": ti, "ct": "2024-01-02T00:00:00+00:00"}))

    def test_cbdtl(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        ln = "a" * 65
        with self.assertRaises(ValueError):
            self.b.create_board(self.r({"name": ln, "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))

    def test_cbddtl(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        ld = "a" * 129
        with self.assertRaises(ValueError):
            self.b.create_board(self.r({"name": "B1", "description": ld, "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))

    def test_cbiij(self):
        with self.assertRaises(ValueError):
            self.b.create_board(self.r({"name": "B1", "desc": "d"}))
        with self.assertRaises(ValueError):
            self.b.create_board(self.r({"desc": "d", "team_id": "t1", "ct": "2024-01-01T00:00:00+00:00"}))
        with self.assertRaises(ValueError):
            self.b.create_board(self.r({"name": "B1", "team_id": "t1", "ct": "2024-01-01T00:00:00+00:00"}))
        with self.assertRaises(ValueError):
            self.b.create_board(self.r({}))
        with self.assertRaises(ValueError):
            self.b.create_board(self.r({"name": "B1"}))

    def test_cbijn(self):
        with self.assertRaises(ValueError):
            self.b.create_board("bad json")

    def test_ccb(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        dt = self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        dt = json.loads(self.b.update_task_status(self.r({"id": dt, "st": "IN_PROGRESS"})))["id"]
        tasks2 = storage.read_tasks()
        t = [t for t in tasks2 if t["id"] == dt][0]
        self.assertEqual(t["status"], "IN_PROGRESS")

    def test_ccb_ac(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))
        with self.assertRaises(ValueError):
            self.b.close_board(self.r({"id": board_id}))
        task_response = self.b.add_task(self.r({"title": "T2", "desc": "d", "uid": ai, "ct": "2024-01-03T00:00:00+00:00"}))
        self.assertIn("id", task_response)

    def test_ccb_nc(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        task_id = self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        self.b.update_task_status(self.r({"id": task_id, "status": "COMPLETE"}))
        self.b.close_board(self.r({"id": board_id}))
        with self.assertRaises(ValueError) as ctx:
            self.b.close_board(self.r({"id": board_id}))
        self.assertIn("already closed", str(ctx.exception).lower())

    def test_ccb_nact(self):
        with self.assertRaises(ValueError):
            self.b.close_board(self.r({"id": str(uuid.uuid4())}))

    def test_add_task_successful(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        r = self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))
        d = r
        self.assertIn("id", d)
        tasks = storage.read_tasks()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["title"], "T1")
        self.assertEqual(tasks[0]["status"], "OPEN")
        self.assertEqual(tasks[0]["board_id"], board_id)

    def test_add_duplicate_title_raises(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        self.b.add_task(self.r({"title": "T1", "desc": "d1", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))
        with self.assertRaises(ValueError):
            self.b.add_task(self.r({"title": "T1", "desc": "d2", "uid": ai, "ct": "2024-01-02T00:00:00+00:00"}))

    def test_add_task_closed_board(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        task_id = self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        self.b.update_task_status(self.r({"id": task_id, "status": "COMPLETE"}))
        self.b.close_board(self.r({"id": board_id}))
        with self.assertRaises(ValueError) as ctx:
            self.b.add_task(self.r({"title": "T2", "desc": "d", "uid": ai, "ct": "2024-01-03T00:00:00+00:00"}))
        self.assertIn("not OPEN", str(ctx.exception))

    def test_add_task_nonexistent_user(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai, n="T")
        self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))
        with self.assertRaises(ValueError):
            self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": str(uuid.uuid4()), "ct": "2024-01-01T00:00:00+00:00"}))

    def test_update_task_status_successful(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        tid = self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        r = self.b.update_task_status(self.r({"id": tid, "st": "IN_PROGRESS"}))
        d = json.loads(r)
        self.assertIn("id", d)
        tasks = storage.read_tasks()
        t = [t for t in tasks if t["id"] == tid][0]
        self.assertEqual(t["status"], "IN_PROGRESS")

    def test_update_task_status_to_open(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        tid = self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        r = self.b.update_task_status(self.r({"id": tid, "st": "OPEN"}))
        d = json.loads(r)
        self.assertIn("id", d)
        tasks = storage.read_tasks()
        t = [t for t in tasks if t["id"] == tid][0]
        self.assertEqual(t["status"], "OPEN")

    def test_update_task_status_invalid(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        board_id = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        tid = self.b.add_task(self.r({"title": "T1", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        with self.assertRaises(ValueError) as ctx:
            self.b.update_task_status(self.r({"id": tid, "st": "INVALID"}))
        self.assertIn("must be one of", str(ctx.exception))

    def test_update_task_status_nonexistent(self):
        with self.assertRaises(ValueError):
            self.b.update_task_status(self.r({"id": str(uuid.uuid4()), "st": "OPEN"}))

    def test_list_boards_open_only(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        bid1 = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        bid2 = self.b.create_board(self.r({"name": "B2", "desc": "d2", "team_id": ti, "ct": "2024-01-02T00:00:00+00:00"}))["id"]
        self.b.close_board(self.r({"id": bid2}))
        self.b.add_task(self.r({"title": "TX", "desc": "d", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))
        r = self.b.list_boards(self.r({"id": ti}))
        boards = json.loads(r)
        self.assertEqual(len(boards), 1)
        self.assertEqual(boards[0]["name"], "B1")

    def test_list_boards_nonexistent_team(self):
        with self.assertRaises(ValueError):
            self.b.list_boards(self.r({"id": str(uuid.uuid4())}))

    def test_list_boards_missing_id(self):
        with self.assertRaises(ValueError):
            self.b.list_boards(self.r({}))

    def test_list_boards_empty_team(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai, n="TEmpty")
        r = self.b.list_boards(self.r({"id": ti}))
        boards = json.loads(r)
        self.assertEqual(boards, [])

    def test_export_board_success(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        bid = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        self.b.add_task(self.r({"title": "T1", "desc": "desc", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))
        r = self.b.export_board(self.r({"id": bid}))
        d = json.loads(r)
        self.assertIn("out_file", d)
        p = os.path.join(self.temp_root, "out", d["out_file"])
        self.assertTrue(os.path.exists(p))

    def test_export_board_nonexistent(self):
        with self.assertRaises(ValueError):
            self.b.export_board(self.r({"id": str(uuid.uuid4())}))

    def test_export_board_missing_id(self):
        with self.assertRaises(ValueError):
            self.b.export_board(self.r({}))

    def test_export_board_no_tasks(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        bid = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        r = self.b.export_board(self.r({"id": bid}))
        d = json.loads(r)
        self.assertIn("out_file", d)
        p = os.path.join(self.temp_root, "out", d["out_file"])
        with open(p, "r", encoding="utf-8") as f:
            c = f.read()
        self.assertIn("No tasks.", c)

    def test_persistence_after_reread(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        bid = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        bs = storage.read_boards()
        self.assertEqual(len(bs), 1)
        self.assertEqual(bs[0]["name"], "B1")
        self.assertEqual(bs[0]["id"], bid)

    def test_board_task_persistence(self):
        ai = self.cu("a1", "A1")
        ti = self.ct(ai)
        bid = self.b.create_board(self.r({"name": "B1", "desc": "d", "team_id": ti, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        tid1 = self.b.add_task(self.r({"title": "TA", "desc": "d1", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        tid2 = self.b.add_task(self.r({"title": "TB", "desc": "d2", "uid": ai, "ct": "2024-01-01T00:00:00+00:00"}))["id"]
        ts = storage.read_tasks()
        bts = [t for t in ts if t.get("board_id") == bid]
        self.assertEqual(len(bts), 2)
        self.assertEqual({t["title"] for t in bts}, {"TA", "TB"})