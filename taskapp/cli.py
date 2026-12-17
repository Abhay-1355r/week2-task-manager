"""Interactive command-line interface (presentation layer)."""

from .models import TaskManagerError
from .service import TaskService
from .storage import TaskStorage


def display_tasks(service: TaskService) -> None:
    tasks = service.get_all_tasks()
    if not tasks:
        print("\nNo tasks yet. Add one to get started.")
        return
    print("\n--- TASKS ---")
    for task in tasks:
        status = "Complete" if task.completed else "Pending"
        deadline = task.deadline or "none"
        print(
            f"{task.id} | {status} | {task.completion}% | {task.title}\n"
            f"  Description: {task.description or 'none'}\n"
            f"  Difficulty: {task.difficulty} | Urgency: {task.urgency} | Deadline: {deadline}\n"
            f"  Created (UTC): {task.created_at}"
        )


def _add_task(service: TaskService) -> None:
    title = input("Title: ")
    description = input("Description: ")
    difficulty = input("Difficulty [low/medium/high] (medium): ") or "medium"
    urgency = input("Urgency [low/medium/high] (medium): ") or "medium"
    deadline = input("Deadline YYYY-MM-DD (blank for none): ") or None
    task = service.add_task(title, description, difficulty, urgency, deadline)
    print(f"Task added. ID: {task.id}")


def _update_task(service: TaskService) -> None:
    task_id = input("Task ID: ").strip()
    changes = {}
    title = input("New title (blank to keep): ")
    description = input("New description (blank to keep, '-' to clear): ")
    difficulty = input("Difficulty low/medium/high (blank to keep): ")
    urgency = input("Urgency low/medium/high (blank to keep): ")
    completion = input("Completion percentage 0-100 (blank to keep): ")
    deadline = input("Deadline YYYY-MM-DD (blank to keep, '-' to clear): ")
    if title:
        changes["title"] = title
    if description:
        changes["description"] = "" if description == "-" else description
    if difficulty:
        changes["difficulty"] = difficulty
    if urgency:
        changes["urgency"] = urgency
    if completion:
        try:
            changes["completion"] = int(completion)
        except ValueError as exc:
            raise ValueError("Completion must be a whole number from 0 to 100.") from exc
    if deadline:
        changes["deadline"] = "" if deadline == "-" else deadline
    if not changes:
        print("No changes entered.")
        return
    task = service.update_task(task_id, **changes)
    print(f"Task updated: {task.title}")


def run_menu(service: TaskService) -> None:
    """Run one interactive session using an already-created service."""
    while True:
        print(
            "\n--- TASK MANAGER ---\n"
            "1. Add task\n"
            "2. View all tasks\n"
            "3. Update task\n"
            "4. Delete task\n"
            "5. Mark task complete\n"
            "6. Unmark task\n"
            "7. Exit"
        )
        choice = input("Choose an option: ").strip()
        try:
            if choice == "1":
                _add_task(service)
            elif choice == "2":
                display_tasks(service)
            elif choice == "3":
                _update_task(service)
            elif choice == "4":
                service.delete_task(input("Task ID: ").strip())
                print("Task deleted.")
            elif choice == "5":
                service.complete_task(input("Task ID: ").strip())
                print("Task completed.")
            elif choice == "6":
                service.uncomplete_task(input("Task ID: ").strip())
                print("Task marked pending.")
            elif choice == "7":
                print("Exiting Task Manager.")
                break
            else:
                print("Choose a number from 1 to 7.")
        except (TaskManagerError, ValueError, LookupError, OSError) as exc:
            print(f"Error: {exc}")


def main() -> None:
    try:
        service = TaskService(TaskStorage("tasks.json"))
    except (TaskManagerError, OSError) as exc:
        print(f"Could not start Task Manager: {exc}")
        return
    try:
        run_menu(service)
    except (EOFError, KeyboardInterrupt):
        print("\nExiting Task Manager.")
