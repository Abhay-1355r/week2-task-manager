import json
import tempfile
import unittest
from pathlib import Path

from taskapp.models import Task
from taskapp.storage import StorageError, TaskStorage


class TaskStorageTests(unittest.TestCase):
    def test_missing_file_means_empty_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            storage = TaskStorage(Path(folder) / "tasks.json")
            self.assertEqual(storage.load(), [])

    def test_save_and_load_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            storage = TaskStorage(Path(folder) / "nested" / "tasks.json")
            task = Task("Saved task")
            storage.save([task])
            loaded = storage.load()
            self.assertEqual(loaded, [task])
            self.assertEqual(json.loads(storage.filepath.read_text())[0]["id"], task.id)

    def test_malformed_json_has_readable_storage_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.json"
            path.write_text("{broken", encoding="utf-8")
            with self.assertRaisesRegex(StorageError, "line 1, column"):
                TaskStorage(path).load()

    def test_wrong_top_level_type_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.json"
            path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(StorageError, "JSON list"):
                TaskStorage(path).load()

    def test_duplicate_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tasks.json"
            duplicate = Task("One")
            path.write_text(json.dumps([duplicate.to_dict(), duplicate.to_dict()]), encoding="utf-8")
            with self.assertRaisesRegex(StorageError, "duplicate IDs"):
                TaskStorage(path).load()


if __name__ == "__main__":
    unittest.main()
