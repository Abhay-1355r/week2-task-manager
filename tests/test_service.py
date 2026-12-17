import unittest
import tempfile
from pathlib import Path

from taskapp.models import Task
from taskapp.service import TaskNotFoundError, TaskService
from taskapp.storage import TaskStorage


class MemoryStorage:
    """Small in-memory repository used to test service rules without files."""

    def __init__(self):
        self.records = []
        self.save_count = 0

    def load(self):
        return [Task.from_dict(task.to_dict()) for task in self.records]

    def save(self, tasks):
        self.records = [Task.from_dict(task.to_dict()) for task in tasks]
        self.save_count += 1


class TaskServiceTests(unittest.TestCase):
    def setUp(self):
        self.storage = MemoryStorage()
        self.service = TaskService(self.storage)

    def test_add_and_get_task(self):
        task = self.service.add_task("Learn Python", "Use dependency injection")
        self.assertEqual(self.service.get_task(task.id).title, "Learn Python")
        self.assertEqual(self.storage.save_count, 1)

    def test_update_fields_and_clear_deadline(self):
        task = self.service.add_task("Plan work", deadline="2026-12-31")
        updated = self.service.update_task(task.id, title="Plan the week", deadline="")
        self.assertEqual(updated.title, "Plan the week")
        self.assertIsNone(updated.deadline)

    def test_completion_and_percentage_are_consistent(self):
        task = self.service.add_task("Finish report")
        self.service.update_task(task.id, completion=40)
        self.assertFalse(self.service.get_task(task.id).completed)
        self.service.complete_task(task.id)
        self.assertEqual(self.service.get_task(task.id).completion, 100)
        self.service.uncomplete_task(task.id)
        self.assertEqual(self.service.get_task(task.id).completion, 0)

    def test_delete_and_missing_task(self):
        task = self.service.add_task("Remove me")
        self.service.delete_task(task.id)
        self.assertEqual(self.service.get_all_tasks(), [])
        with self.assertRaises(TaskNotFoundError):
            self.service.get_task(task.id)

    def test_invalid_update_is_not_saved(self):
        task = self.service.add_task("Keep title")
        save_count = self.storage.save_count
        with self.assertRaises(ValueError):
            self.service.update_task(task.id, title=" ")
        self.assertEqual(self.storage.save_count, save_count)
        self.assertEqual(self.service.get_task(task.id).title, "Keep title")

    def test_none_completed_value_does_not_reset_partial_progress(self):
        task = self.service.add_task("Partial task")
        self.service.update_task(task.id, completion=40)
        save_count = self.storage.save_count
        updated = self.service.update_task(task.id, completed=None)
        self.assertEqual(updated.completion, 40)
        self.assertFalse(updated.completed)
        self.assertEqual(self.storage.save_count, save_count)

    def test_two_services_keep_each_others_updates(self):
        with tempfile.TemporaryDirectory() as folder:
            storage = TaskStorage(Path(folder) / "tasks.json")
            first_service = TaskService(storage)
            second_service = TaskService(storage)
            first_service.add_task("First")
            second_service.add_task("Second")
            saved = TaskStorage(storage.filepath).load()
            self.assertEqual({task.title for task in saved}, {"First", "Second"})

    def test_returned_task_is_a_detached_copy(self):
        task = self.service.add_task("Protected task")
        task.completed = True
        stored = self.service.get_task(task.id)
        self.assertFalse(stored.completed)
        self.assertEqual(stored.completion, 0)


if __name__ == "__main__":
    unittest.main()
