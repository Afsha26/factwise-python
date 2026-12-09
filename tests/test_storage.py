"""
Focused tests for the storage.py persistence layer.

Tests use temporary directories so the actual project db/ files are
never unintentionally modified.
"""

import json
import os
import shutil
import tempfile
import unittest

import storage


class StorageModuleTests(unittest.TestCase):
    def setUp(self):
        self.original_db_dir = storage.DB_DIR
        self.temp_root = tempfile.mkdtemp()
        storage.DB_DIR = self.temp_root

    def tearDown(self):
        storage.DB_DIR = self.original_db_dir
        shutil.rmtree(self.temp_root, ignore_errors=True)

    def test_missing_db_directory_is_created(self):
        db_path = os.path.join(self.temp_root, "nonexistent_db")
        storage.DB_DIR = db_path
        self.assertFalse(os.path.exists(db_path))
        storage.read_users()
        self.assertTrue(os.path.isdir(db_path))

    def test_missing_json_files_initialized_with_empty_array(self):
        db_path = os.path.join(self.temp_root, "db")
        storage.DB_DIR = db_path
        storage.read_users()
        for name in ["users", "teams", "boards", "tasks"]:
            path = os.path.join(db_path, f"{name}.json")
            self.assertTrue(os.path.exists(path), f"{path} should exist")
            with open(path, "r", encoding="utf-8") as handle:
                self.assertEqual(json.load(handle), [])

    def test_reading_empty_file_returns_empty_list(self):
        storage.DB_DIR = self.temp_root
        self.assertEqual(storage.read_users(), [])
        self.assertEqual(storage.read_teams(), [])
        self.assertEqual(storage.read_boards(), [])
        self.assertEqual(storage.read_tasks(), [])

    def test_writing_records_persists_correct_json(self):
        storage.DB_DIR = self.temp_root
        data = [{"id": "u1", "name": "Alice", "display_name": "Al"}]
        storage.write_users(data)
        path = os.path.join(self.temp_root, "users.json")
        with open(path, "r", encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), data)

    def test_reading_returns_previously_written_records(self):
        storage.DB_DIR = self.temp_root
        data = [
            {"id": "t1", "name": "Team A", "description": "desc", "admin": "u1"},
        ]
        storage.write_teams(data)
        self.assertEqual(storage.read_teams(), data)

    def test_all_four_storage_helpers_operate_on_respective_files(self):
        storage.DB_DIR = self.temp_root
        records = {
            "users": [{"id": "u1"}],
            "teams": [{"id": "t1"}],
            "boards": [{"id": "b1"}],
            "tasks": [{"id": "task1"}],
        }
        for entity, data in records.items():
            getattr(storage, f"write_{entity}")(data)
        for entity, expected in records.items():
            self.assertEqual(getattr(storage, f"read_{entity}")(), expected)

    def test_invalid_top_level_data_is_rejected(self):
        storage.DB_DIR = self.temp_root
        with self.assertRaises(TypeError):
            storage.write_users({"not": "a list"})
        with self.assertRaises(TypeError):
            storage.write_teams("not a list")
        with self.assertRaises(TypeError):
            storage.write_boards(42)
        with self.assertRaises(TypeError):
            storage.write_tasks(None)

    def test_atomic_replacement_works(self):
        storage.DB_DIR = self.temp_root
        storage.write_users([{"id": "1"}])
        storage.write_users([{"id": "1"}, {"id": "2"}])
        self.assertEqual(len(storage.read_users()), 2)

    def test_failed_write_does_not_leave_temporary_files_behind(self):
        storage.DB_DIR = self.temp_root
        import json as json_module

        original_dump = json_module.dump

        def failing_dump(*args, **kwargs):
            raise OSError("simulated disk full")

        json_module.dump = failing_dump
        try:
            with self.assertRaises(OSError):
                storage.write_users([{"id": "1"}])
        finally:
            json_module.dump = original_dump

        temp_files = [
            name for name in os.listdir(self.temp_root) if name.startswith(".tmp_")
        ]
        self.assertEqual(temp_files, [], f"temp files left behind: {temp_files}")


if __name__ == "__main__":
    unittest.main()