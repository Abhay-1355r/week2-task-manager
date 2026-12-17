"""Business operations shared by the CLI and website."""

from threading import RLock

from .models import Task, TaskManagerError, ValidationError
from .storage import TaskRepository


class TaskNotFoundError(TaskManagerError, LookupError):
    """Raised when a requested task ID does not exist."""


class TaskService:
    """Coordinate task rules and persistence.

    Storage is required and injected so business logic does not construct or
    know about a particular file/database implementation.
    """

    _operation_lock = RLock()

    def __init__(self, storage: TaskRepository) -> None:
        self.storage = storage
        with self._operation_lock:
            self.tasks = self.storage.load()

    @staticmethod
    def _copy(task: Task) -> Task:
        return Task.from_dict(task.to_dict())

    def get_all_tasks(self) -> list[Task]:
        with self._operation_lock:
            self.tasks = self.storage.load()
            return [self._copy(task) for task in self.tasks]

    def list_tasks(self) -> list[Task]:
        """Alias used by the website."""
        return self.get_all_tasks()

    def get_task(self, task_id: str) -> Task:
        with self._operation_lock:
            self.tasks = self.storage.load()
            return self._copy(self._find(self.tasks, task_id))

    def add_task(
        self,
        title: str,
        description: str = "",
        difficulty: str = "medium",
        urgency: str = "medium",
        deadline: str | None = None,
    ) -> Task:
        with self._operation_lock:
            self.tasks = self.storage.load()
            task = Task(
                title=title,
                description=description,
                difficulty=difficulty,
                urgency=urgency,
                deadline=deadline or None,
            )
            updated_tasks = [*self.tasks, task]
            self.storage.save(updated_tasks)
            self.tasks = updated_tasks
            return self._copy(task)

    def update_task(self, task_id: str, **changes) -> Task:
        with self._operation_lock:
            self.tasks = self.storage.load()
            return self._update_task_locked(task_id, changes)

    def _update_task_locked(self, task_id: str, changes: dict) -> Task:
        task = self._find(self.tasks, task_id)
        allowed = {"title", "description", "difficulty", "urgency", "completion", "completed", "deadline"}
        unknown = set(changes) - allowed
        if unknown:
            raise ValidationError(f"Unknown task field(s): {', '.join(sorted(unknown))}.")

        effective_changes = {key: value for key, value in changes.items() if value is not None}
        if not effective_changes:
            return self._copy(task)

        values = task.to_dict()
        values.update(effective_changes)
        # Keep the original status and percentage in sync when either is edited.
        if "completed" in effective_changes:
            values["completion"] = 100 if effective_changes["completed"] else 0
        elif "completion" in effective_changes:
            values["completed"] = effective_changes["completion"] == 100
        replacement = Task.from_dict(values)
        updated_tasks = list(self.tasks)
        updated_tasks[updated_tasks.index(task)] = replacement
        self.storage.save(updated_tasks)
        self.tasks = updated_tasks
        return self._copy(replacement)

    def complete_task(self, task_id: str) -> Task:
        return self.update_task(task_id, completed=True)

    def uncomplete_task(self, task_id: str) -> Task:
        return self.update_task(task_id, completed=False)

    def set_completed(self, task_id: str, completed: bool) -> Task:
        if not isinstance(completed, bool):
            raise ValidationError("Completed state must be true or false.")
        return self.update_task(task_id, completed=completed)

    def toggle_completed(self, task_id: str) -> Task:
        """Atomically flip status using the latest saved task state."""
        with self._operation_lock:
            self.tasks = self.storage.load()
            task = self._find(self.tasks, task_id)
            return self._update_task_locked(task_id, {"completed": not task.completed})

    def delete_task(self, task_id: str) -> None:
        with self._operation_lock:
            self.tasks = self.storage.load()
            task = self._find(self.tasks, task_id)
            updated_tasks = [existing for existing in self.tasks if existing.id != task.id]
            self.storage.save(updated_tasks)
            self.tasks = updated_tasks

    @staticmethod
    def _find(tasks: list[Task], task_id: str) -> Task:
        normalized_id = str(task_id)
        for task in tasks:
            if task.id == normalized_id:
                return task
        raise TaskNotFoundError(f"Task {normalized_id} was not found.")
