"""JSON repository implementation for task persistence."""

import json
import os
from pathlib import Path
import tempfile
from typing import Protocol

from .models import Task, TaskManagerError, ValidationError


class StorageError(TaskManagerError):
    """Raised when task data cannot be loaded or saved."""


class TaskRepository(Protocol):
    """Storage contract consumed by the service (duck-typed by implementations)."""

    def load(self) -> list[Task]: ...

    def save(self, tasks: list[Task]) -> None: ...


class TaskStorage:
    """Persist tasks in JSON without making service code depend on file details."""

    def __init__(self, filename: str | Path = "tasks.json") -> None:
        self.filepath = Path(filename)

    def load(self) -> list[Task]:
        if not self.filepath.exists():
            return []
        try:
            raw = json.loads(self.filepath.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise StorageError(
                f"Invalid JSON in {self.filepath} at line {exc.lineno}, column {exc.colno}: {exc.msg}"
            ) from exc
        except (OSError, UnicodeError) as exc:
            raise StorageError(f"Could not read {self.filepath}: {exc}") from exc

        if not isinstance(raw, list):
            raise StorageError("Task storage must contain a JSON list.")
        tasks: list[Task] = []
        for number, item in enumerate(raw, start=1):
            try:
                task = Task.from_dict(item)
            except (ValidationError, TypeError, KeyError) as exc:
                raise StorageError(f"Invalid task record {number}: {exc}") from exc
            tasks.append(task)
        ids = [task.id for task in tasks]
        if len(ids) != len(set(ids)):
            raise StorageError("Task storage contains duplicate IDs.")
        return tasks

    def save(self, tasks: list[Task]) -> None:
        temporary: Path | None = None
        try:
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.filepath.parent,
                prefix=f".{self.filepath.name}.",
                suffix=".tmp",
                delete=False,
            ) as file:
                temporary = Path(file.name)
                json.dump([task.to_dict() for task in tasks], file, indent=2)
                file.write("\n")
            os.replace(temporary, self.filepath)
        except (OSError, TypeError, ValueError) as exc:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
            raise StorageError(f"Could not save {self.filepath}: {exc}") from exc


# Compatibility name for the earlier version of this project.
JsonTaskStorage = TaskStorage
