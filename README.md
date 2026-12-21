# Week 2 Task Manager

A modular Python task manager with a numbered command-line menu, JSON persistence, validation, and error handling. The optional local website uses the same model, service, and storage layers.

## Run the command-line app

Requires Python 3.10 or later. No third-party packages are needed.

```bash
python3 main.py
```

The app opens a numbered menu for adding, viewing, updating, deleting, completing, and unmarking tasks. The older launcher still works:

```bash
python3 task_manager.py
```

## Run the optional website

```bash
python3 web_app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Stop the server with `Ctrl+C`. The website is an extra interface; it calls the same `TaskService` as the CLI.

## Task data

Tasks have UUID IDs, UTC creation timestamps, title, description, completion status, and the sketch's extra difficulty, urgency, completion percentage, and optional deadline fields. Existing tasks in the earlier integer-ID format are read compatibly. Their IDs are converted to stable UUIDs in memory; the next successful save writes the upgraded format.

## Tests

Run the standard-library test suite from the project folder:

```bash
python3 -m unittest discover -v
```

See [STUDY_GUIDE.md](STUDY_GUIDE.md) for the architecture walkthrough, OOP concepts, data flow, and learning exercises.

## Project layout

```text
main.py                 interactive CLI entry point
task_manager.py         alternate CLI entry point
web_app.py              optional local website
taskapp/models.py       Task class and runtime validation
taskapp/storage.py      repository contract and JSON implementation
taskapp/service.py      business operations
taskapp/cli.py          terminal interaction
tasks.json              persisted application data
tests/                  service, model, and storage tests
STUDY_GUIDE.md           detailed learning notes
```

## License

[MIT](LICENSE)

