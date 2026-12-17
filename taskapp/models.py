"""Domain model for tasks and their runtime validation."""

from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
import re
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL


class TaskManagerError(Exception):
    """Base class for expected application errors."""


class ValidationError(TaskManagerError, ValueError):
    """Raised when a task has invalid values."""


@dataclass
class Task:
    """A task. The title is first so ``Task("Learn Python")`` is natural."""

    title: str
    description: str = ""
    completed: bool = False
    id: str = ""
    created_at: str = ""
    # These extra fields retain the features from the original project sketch.
    difficulty: str = "medium"
    urgency: str = "medium"
    completion: int = 0
    deadline: str | None = None

    def __setattr__(self, name: str, value) -> None:
        """Keep the status flag and percentage aligned after initialization."""
        initialized = getattr(self, "_initialized", False)
        if initialized and name == "completed":
            if not isinstance(value, bool):
                raise ValidationError("Completed must be true or false.")
            object.__setattr__(self, "completed", value)
            object.__setattr__(self, "completion", 100 if value else 0)
            return
        if initialized and name == "completion":
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 100:
                raise ValidationError("Completion must be a whole number from 0 to 100.")
            object.__setattr__(self, "completion", value)
            object.__setattr__(self, "completed", value == 100)
            return
        object.__setattr__(self, name, value)

    def __post_init__(self) -> None:
        if not isinstance(self.title, str):
            raise ValidationError("Title must be text.")
        if not isinstance(self.description, str):
            raise ValidationError("Description must be text.")
        self.title = self.title.strip()
        self.description = self.description.strip()
        if not self.title:
            raise ValidationError("Title cannot be empty.")

        if not self.id:
            self.id = str(uuid4())
        try:
            self.id = str(UUID(self.id))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ValidationError("Task ID must be a UUID.") from exc

        if not isinstance(self.created_at, str):
            raise ValidationError("Creation time must be a UTC ISO timestamp.")
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        else:
            try:
                created = datetime.fromisoformat(self.created_at)
            except ValueError as exc:
                raise ValidationError("Creation time must be a UTC ISO timestamp.") from exc
            if created.tzinfo is None or created.utcoffset() is None:
                raise ValidationError("Creation time must include a UTC timezone.")
            created = created.astimezone(timezone.utc)
            self.created_at = created.isoformat(timespec="seconds")

        if not isinstance(self.completed, bool):
            raise ValidationError("Completed must be true or false.")
        if not isinstance(self.completion, int) or isinstance(self.completion, bool):
            raise ValidationError("Completion must be a whole number from 0 to 100.")
        if not 0 <= self.completion <= 100:
            raise ValidationError("Completion must be between 0 and 100.")
        if self.completed:
            if self.completion not in (0, 100):
                raise ValidationError("A completed task must have 100% completion.")
            self.completion = 100
        elif self.completion == 100:
            self.completed = True

        if not isinstance(self.difficulty, str) or self.difficulty.lower() not in {"low", "medium", "high"}:
            raise ValidationError("Difficulty must be low, medium, or high.")
        if not isinstance(self.urgency, str) or self.urgency.lower() not in {"low", "medium", "high"}:
            raise ValidationError("Urgency must be low, medium, or high.")
        self.difficulty = self.difficulty.lower()
        self.urgency = self.urgency.lower()

        if self.deadline == "":
            self.deadline = None
        if self.deadline is not None:
            if not isinstance(self.deadline, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.deadline):
                raise ValidationError("Deadline must use YYYY-MM-DD format.")
            try:
                date.fromisoformat(self.deadline)
            except ValueError as exc:
                raise ValidationError("Deadline must use YYYY-MM-DD format.") from exc
        object.__setattr__(self, "_initialized", True)

    def to_dict(self) -> dict:
        """Return JSON-compatible field data."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        """Rebuild a Task, upgrading records from the earlier integer-ID format."""
        if not isinstance(data, dict):
            raise ValidationError("Each saved task must be a JSON object.")
        values = dict(data)
        legacy_id = values.get("id")
        if isinstance(legacy_id, int) and not isinstance(legacy_id, bool):
            # Stable UUID5 lets older task files load without rewriting or losing data.
            seed = f"week2-task:{legacy_id}:{values.get('title', '')}:{values.get('created_at', '')}"
            values["id"] = str(uuid5(NAMESPACE_URL, seed))
        if "completed" not in values:
            values["completed"] = values.get("completion", 0) == 100
        try:
            return cls(**values)
        except TypeError as exc:
            raise ValidationError(f"Task fields do not match the supported schema: {exc}") from exc
