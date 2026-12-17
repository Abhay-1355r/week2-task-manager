# Task Manager Study Guide

This guide explains the Week 2 Task Manager project as a learning exercise. Read it with the code open. Trace one request at a time instead of trying to memorize every file.

## 1. What this project is meant to teach

The Day 14 exercise combines several Python ideas in one small application:

- split a program into modules with clear responsibilities
- represent an application concept with a class
- keep business rules independent of the interface
- convert Python objects to and from JSON
- validate both new input and persisted data
- report expected errors in a useful way
- use dependency injection so storage can be replaced
- test business logic without driving the CLI

The website is an extra interface requested later. It does not replace the original CLI exercise. Both interfaces share the same service and storage code.

## 2. Architecture at a glance

```mermaid
flowchart TD
    User[User] --> CLI[taskapp/cli.py]
    User --> Web[web_app.py]
    CLI --> Service[TaskService]
    Web --> Service
    Service --> Model[Task model and validation]
    Service --> Repo[TaskRepository contract]
    Repo -. implemented by .-> JSON[TaskStorage JSON adapter]
    JSON --> File[(tasks.json)]
```

The normal add-task path is:

1. The CLI asks for a title, or the website parses a submitted form.
2. The interface calls `TaskService.add_task(...)`.
3. The service constructs a `Task`. The model validates and normalizes the values.
4. The service creates a candidate task list and gives it to storage to save.
5. `TaskStorage` turns each task into a dictionary, serializes the dictionaries as JSON, and atomically replaces `tasks.json`.
6. The service keeps the new list in memory and the interface reports success.

The interface should not open `tasks.json` directly. The service should not print prompts. The model should not know about HTML, command-line arguments, or files.

## 3. File-by-file responsibilities

### `main.py` and `task_manager.py`

These are launchers. Their `if __name__ == "__main__":` guards call the CLI only when a file is run directly. Importing either module does not start an interactive session.

### `taskapp/models.py`

Defines `Task`, the data and rules for one task. Its main tools are:

- `@dataclass` generates the constructor and common methods.
- `__post_init__` runs after construction to trim text, create missing IDs/timestamps, and validate fields.
- `uuid4()` creates a new UUID, independent of the task's position in a list.
- `asdict()` turns the dataclass fields into a plain dictionary for JSON encoding.
- `from_dict()` is a `@classmethod` factory that rebuilds a validated Task from saved data.

The first field is `title`, so `Task("Learn Python")` is valid. The other fields have defaults.

### `taskapp/storage.py`

Defines the storage boundary and the JSON implementation:

- `TaskRepository` is a `Protocol` describing the operations the service needs: `load()` and `save()`.
- `TaskStorage` reads and writes JSON files and turns malformed files into `StorageError` exceptions.
- Saving uses a temporary file followed by `os.replace()`. This reduces the chance of leaving a half-written JSON file if the process stops during a save.
- Each write uses a unique temporary filename so concurrent threads do not collide on one `.tmp` path.

The service depends on the repository contract. `TaskStorage` is the current implementation of that contract.

### `taskapp/service.py`

Contains business operations such as add, find, update, complete, uncomplete, and delete. It receives storage through its constructor:

```python
service = TaskService(TaskStorage("tasks.json"))
```

That wiring is dependency injection. The service is not responsible for deciding which file or database to use.

The service reloads the latest saved task list before each write and guards the read-modify-save sequence with a shared `RLock`. This matters because the local website uses a threaded HTTP server: two requests can arrive close together. Public methods return copied Task objects so a caller changing a returned object cannot silently alter the service's in-memory state.

### `taskapp/cli.py`

Prints the menu, reads input, calls service methods, and displays results. It catches expected errors and keeps the menu running.

### `web_app.py`

Provides an optional local website. Its HTTP handler parses forms and calls the same service. It does not implement task rules or write JSON itself.

### `tests/`

Tests model validation, service behavior, and JSON persistence independently. The service tests use a small in-memory storage fake, so those tests do not need to touch `tasks.json`.

## 4. OOP concepts in this code

### Classes and instances

`Task`, `TaskService`, and `TaskStorage` are classes. A value such as `task = Task("Learn Python")` is an instance. Each instance holds data and provides behavior appropriate to its responsibility.

### Encapsulation

The model keeps task data and validation together. The service keeps business operations together. Task fields are public, so this is not strict encapsulation. The `completed` and `completion` fields synchronize when either is assigned, but other fields can still be changed directly without their construction-time validation. The service returns detached Task copies and writes validated replacements so interface code cannot accidentally mutate its saved state. Application code should change saved tasks through `TaskService`.

### Inheritance

Inheritance is used for exceptions:

```text
Exception
└── TaskManagerError
    ├── ValidationError
    ├── StorageError
    └── TaskNotFoundError
```

`ValidationError` also inherits from `ValueError`, and `TaskNotFoundError` also inherits from `LookupError`. This lets code catch either a specific error or a familiar built-in category.

There is no `UrgentTask(Task)` or `CompletedTask(Task)` subclass. Those would be poor fits because urgency and completion are properties of a task, not different kinds of task. Inheritance is most useful for an “is-a” relationship.

### Association and composition

- `TaskService` has a reference to a storage object. That is an association: the service uses the storage object.
- Because storage is injected, the service does not own its lifetime. Calling it composition would be imprecise.
- The application entry point creates the service and storage and wires them together. The running application is composed from those collaborators.

In casual diagrams, people sometimes use “composition” for any “has-a” relationship. In stricter OOP terminology, composition implies the containing object controls the contained object's lifetime.

### Abstraction and polymorphism

`TaskRepository` describes the behavior storage must provide without prescribing its internal implementation. `TaskService` calls `load()` and `save()` on the object it receives.

Another object that has compatible methods can be supplied, such as a future SQLite adapter. Python's `Protocol` uses structural typing: compatibility comes from having the required methods, not from inheriting from `TaskRepository`. This is a form of polymorphism through a shared interface.

### Dataclass, `self`, and `cls`

- `self` refers to the current Task instance. Instance methods use it to read or change that task.
- `cls` refers to the Task class in `from_dict()`. The class method can create an instance and serves as an alternative constructor.
- `@dataclass` generates common boilerplate such as `__init__`, `__repr__`, and equality comparison.
- `__post_init__` is a dataclass hook that runs after its generated `__init__`.

### Identity, references, and copying

Python assignment copies a reference, not the object:

```python
first = Task("Learn Python")
second = first
```

`first` and `second` refer to the same object. Mutating it through either name is visible through the other. By contrast:

```python
third = Task.from_dict(first.to_dict())
```

creates a separate Task instance with equivalent field values. This is why the assessment's object-identity question distinguishes `is` from equality.

## 5. Data model and invariants

The core Day 14 fields are:

| Field | Purpose | Rule |
|---|---|---|
| `id` | Stable task identity | UUID string |
| `title` | Short task name | Required, trimmed text |
| `description` | Optional details | Text; may be empty |
| `completed` | Core completion state | Boolean |
| `created_at` | Creation time | ISO timestamp normalized to UTC |

The project also retains fields from the earlier hand-drawn sketch:

| Extra field | Rule |
|---|---|
| `difficulty` | `low`, `medium`, or `high` |
| `urgency` | `low`, `medium`, or `high` |
| `completion` | Whole-number percentage from 0 to 100 |
| `deadline` | Optional date in `YYYY-MM-DD` format |

`completed` and `completion` must agree at the endpoints: 100% means completed; marking complete sets 100%; unmarking sets 0%. Partial values from 1% to 99% are pending.

## 6. JSON persistence: object to file and back

JSON does not store Python Task objects. The conversion path is:

```text
Task instance -> to_dict() -> Python dictionary -> json.dumps() -> tasks.json
tasks.json -> json.loads() -> Python dictionaries -> Task.from_dict() -> Task instances
```

The load path validates the top-level JSON list, each record's fields, each task's values, and uniqueness of IDs. Valid JSON syntax is not enough: for example, `{"title": 123}` parses as JSON but is invalid task data.

### Existing task files

The current project had tasks with integer IDs and local-offset timestamps. The loader converts integer IDs to stable UUID5 values and normalizes timestamps to UTC in memory. It does not rewrite `tasks.json` merely because it was read. The next successful save writes the new UUID and UTC format while preserving the task contents.

UUID5 is used only for this one-time compatibility conversion so the same old task gets the same converted ID every time. New tasks use UUID4, which creates a fresh random UUID.

## 7. Validation and exception flow

Expected errors have types that identify the problem:

- `ValidationError`: invalid task fields or user input
- `TaskNotFoundError`: an ID is not present
- `StorageError`: file access, JSON syntax, or stored record problem

The model raises validation errors. Storage catches file/JSON problems and raises a storage error. The service raises a not-found error or lets validation/storage errors propagate. The CLI or website catches expected errors at the interface boundary and displays a message.

Avoid broad `except Exception` blocks for normal control flow. They can hide programming mistakes. Catch the specific error that the current layer knows how to handle.

## 8. Why dependency injection helps with SQLite

Today, the entry point chooses JSON storage:

```python
storage = TaskStorage("tasks.json")
service = TaskService(storage)
```

Later, an SQLite adapter could implement `load()` and `save()`. The application entry point would construct that adapter and inject it. The service can remain unchanged because it depends on the repository behavior, not JSON parsing.

This only works cleanly while business rules stay in `TaskService` and file/database details stay inside storage. If the CLI starts reading JSON itself, replacing JSON would force changes in multiple layers.

## 9. Complexity and current limits

For `n` tasks:

| Operation | In-memory search/list work | JSON persistence work |
|---|---:|---:|
| Add | O(1) append | O(n) rewrite |
| Find | O(n) | No additional write |
| Update/complete/delete | O(n) find/copy | O(n) rewrite |
| Load all tasks | O(n) | O(n) read and parse |

This is suitable for a small learning project. `TaskService` uses a process-wide lock and reloads the latest file before each change, so request threads and multiple service objects in this process do not overwrite one another's updates. Each save also uses a unique temporary filename.

The lock does not coordinate separate processes. If the CLI and multiple website servers write to the same JSON file simultaneously, a last-writer-wins update can still occur. For concurrent processes or multiple users, use a database and transaction/locking mechanisms.

## 10. How to run and study it

Start with the original CLI:

```bash
python3 main.py
```

Run the tests:

```bash
python3 -m unittest discover -v
```

Start the optional website separately:

```bash
python3 web_app.py
```

For each CLI menu choice, find the service method it calls. Then follow the service method into the model or storage. Ask yourself: which layer should own this rule, and why?

## 11. Practice: explain before editing

Try these without looking up an answer first:

1. In `first = Task("Learn Python")`, which object is constructed and when does `__post_init__` run?
2. Why does `second = first` alias the same object, while `Task.from_dict(first.to_dict())` creates a new one?
3. If JSON is replaced with SQLite, which object should change and which should not? What does the entry point inject?
4. Which exception should the model raise for an empty title? Which layer turns a malformed JSON file into a user-facing error?
5. What can go wrong if a Task field is changed directly instead of through `TaskService.update_task()`?
6. Why would an abstract base class for every task category add little value here?
7. What does the test `MemoryStorage` let the service test avoid doing?

Then use the original assessment questions from the Day 14 prompt. For the sorting exercise, first decide how you will sort ISO UTC timestamps without mutating the input list. For the conversation-history challenge, identify the model, service, repository, and interface before writing classes.

## 12. Suggested learning workflow

1. Read the `Task` dataclass and explain each field and validation rule aloud.
2. Trace `TaskService.add_task` from the CLI call through JSON save.
3. Read `MemoryStorage` in `tests/test_service.py` and explain why it satisfies the repository contract without inheriting from it.
4. Change one small behavior yourself, write a test first, and run the suite.
5. Explain the result before moving to the website or adding AI features.

The aim is to be able to redraw the architecture and explain each dependency, not to memorize the filenames.
