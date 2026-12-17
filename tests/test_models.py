import unittest
from datetime import datetime, timezone

from taskapp.models import Task, ValidationError


class TaskModelTests(unittest.TestCase):
    def test_title_only_construction_generates_uuid_and_utc_timestamp(self):
        task = Task("  Learn Python  ")
        self.assertEqual(task.title, "Learn Python")
        self.assertEqual(len(task.id), 36)
        self.assertEqual(datetime.fromisoformat(task.created_at).utcoffset(), timezone.utc.utcoffset(None))

    def test_dictionary_round_trip_creates_equivalent_separate_object(self):
        task = Task("Learn Python", "Practice dataclasses")
        restored = Task.from_dict(task.to_dict())
        self.assertEqual(restored, task)
        self.assertIsNot(restored, task)

    def test_legacy_integer_id_is_migrated_deterministically(self):
        old_data = {
            "id": 17,
            "title": "Old task",
            "description": "from previous version",
            "completion": 100,
            "created_at": "2026-12-17T23:00:04+05:30",
        }
        first = Task.from_dict(old_data)
        second = Task.from_dict(old_data)
        self.assertEqual(first.id, second.id)
        self.assertEqual(first.completion, 100)
        self.assertTrue(first.completed)
        self.assertEqual(first.created_at, "2026-12-17T17:30:04+00:00")

    def test_completed_status_and_percentage_stay_in_sync_on_construction(self):
        task = Task("Done", completed=True)
        self.assertEqual(task.completion, 100)
        self.assertTrue(Task("Also done", completion=100).completed)

    def test_mutating_status_keeps_completion_percentage_in_sync(self):
        task = Task("Mutable task")
        task.completed = True
        self.assertEqual(task.completion, 100)
        task.completion = 45
        self.assertFalse(task.completed)

    def test_invalid_task_inputs_raise_validation_error(self):
        invalid_tasks = [
            {"title": "   "},
            {"title": "x", "difficulty": "extreme"},
            {"title": "x", "urgency": "urgent"},
            {"title": "x", "completion": 101},
            {"title": "x", "completion": 100.0},
            {"title": "x", "completion": True},
            {"title": "x", "deadline": "2026-02-30"},
            {"title": "x", "created_at": "2026-12-17"},
            {"title": "x", "completed": "yes"},
            {"title": "x", "id": "not-a-uuid"},
        ]
        for values in invalid_tasks:
            with self.subTest(values=values), self.assertRaises(ValidationError):
                Task(**values)


if __name__ == "__main__":
    unittest.main()
