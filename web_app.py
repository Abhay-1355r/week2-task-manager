#!/usr/bin/env python3
"""Run the task manager as a small local website."""

from __future__ import annotations

from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from taskapp.models import TaskManagerError, ValidationError
from taskapp.service import TaskNotFoundError, TaskService
from taskapp.storage import TaskStorage


PAGE_STYLE = """
<style>
:root{color-scheme:light;--ink:#202a25;--muted:#69766e;--line:#e4e9e4;--paper:#fff;--bg:#f5f7f4;--green:#23734d;--green2:#e8f3ec;--red:#a44343;--amber:#a46a13}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:34px 22px 60px}.top{display:flex;justify-content:space-between;align-items:center;margin-bottom:24px}.brand{font-size:14px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--green)}
h1{font-size:clamp(30px,5vw,46px);line-height:1.08;letter-spacing:-.04em;margin:0 0 9px}.subtitle{color:var(--muted);margin:0 0 26px}.grid{display:grid;grid-template-columns:330px 1fr;gap:22px;align-items:start}
.panel,.task{background:var(--paper);border:1px solid var(--line);border-radius:16px;box-shadow:0 5px 18px #24392c08}.panel{padding:22px}.panel h2{font-size:18px;margin:0 0 18px}
label{display:block;font-size:13px;font-weight:650;margin:12px 0 6px}input,textarea,select{width:100%;border:1px solid #d9e0da;border-radius:9px;background:white;padding:10px 11px;font:inherit;color:inherit}textarea{resize:vertical;min-height:76px}input:focus,textarea:focus,select:focus{outline:3px solid #23734d22;border-color:var(--green)}
.row{display:grid;grid-template-columns:1fr 1fr;gap:10px}.btn{display:inline-flex;align-items:center;justify-content:center;border:0;border-radius:9px;background:var(--green);color:white;text-decoration:none;padding:10px 14px;font:inherit;font-weight:700;cursor:pointer}.btn:hover{filter:brightness(.94)}.btn.secondary{background:#eef2ee;color:var(--ink)}.btn.danger{background:#fff0ef;color:var(--red)}.btn.small{padding:7px 10px;font-size:13px}.submit{width:100%;margin-top:16px}
.list-head{display:flex;justify-content:space-between;align-items:end;margin:0 0 13px}.list-head h2{margin:0;font-size:21px}.count{color:var(--muted);font-size:13px}.tasks{display:grid;gap:12px}.task{padding:18px}.tasktop{display:flex;justify-content:space-between;gap:12px;align-items:start}.tasktitle{font-size:17px;font-weight:750;margin:0;overflow-wrap:anywhere}.taskdesc{color:var(--muted);margin:6px 0 12px;white-space:pre-wrap;overflow-wrap:anywhere}.chips{display:flex;flex-wrap:wrap;gap:7px;margin:10px 0 14px}.chip{font-size:12px;padding:4px 9px;border-radius:99px;background:#f0f3f0;color:#58645b}.chip.high{background:#fff0e5;color:#94531b}.chip.done{background:var(--green2);color:var(--green)}.progress{height:7px;background:#edf0ed;border-radius:9px;overflow:hidden;margin:8px 0 4px}.progress span{display:block;height:100%;background:var(--green);border-radius:9px}.progresslabel{display:flex;justify-content:space-between;color:var(--muted);font-size:12px}.actions{display:flex;gap:7px;flex-wrap:wrap;margin-top:14px}.inline{display:flex;gap:7px;align-items:center}.inline input{width:82px;padding:7px}.empty{padding:44px 20px;text-align:center;color:var(--muted);border:1px dashed #cbd5cc;border-radius:15px;background:#fbfcfb}.error{background:#fff0ef;color:#8a2f2e;border:1px solid #f2d0ce;border-radius:11px;padding:12px 15px;margin:16px 0}.foot{color:var(--muted);font-size:12px;margin-top:23px}
.editbox{border-top:1px solid var(--line);margin-top:13px;padding-top:12px}.editbox summary{cursor:pointer;color:var(--green);font-size:13px;font-weight:700}.editbox form{padding-top:4px}
@media(max-width:760px){.wrap{padding:24px 15px 44px}.grid{grid-template-columns:1fr}.panel{padding:18px}.top{margin-bottom:20px}}
</style>
"""


def render_page(error: str | None = None, tasks=None) -> str:
    if tasks is None:
        tasks = TaskService(TaskStorage("tasks.json")).list_tasks()
    tasks.sort(key=lambda task: (task.completed, task.deadline or "9999-12-31", task.id))
    done = sum(task.completed for task in tasks)
    cards = []
    for task in tasks:
        title = escape(task.title)
        description = escape(task.description)
        deadline = escape(task.deadline or "No deadline")
        urgency_class = "high" if task.urgency == "high" else ""
        done_chip = '<span class="chip done">Complete</span>' if task.completed else ""
        description_html = f'<p class="taskdesc">{description}</p>' if description else ""
        edit_form = f"""
          <details class="editbox"><summary>Edit task details</summary>
            <form method="post" action="/edit/{task.id}">
              <label for="edit-title-{task.id}">Title</label><input id="edit-title-{task.id}" name="title" value="{title}" maxlength="200" required>
              <label for="edit-description-{task.id}">Description</label><textarea id="edit-description-{task.id}" name="description">{description}</textarea>
              <div class="row"><div><label for="edit-urgency-{task.id}">Urgency</label><select id="edit-urgency-{task.id}" name="urgency">
                {''.join(f'<option value="{level}" {"selected" if task.urgency == level else ""}>{level.title()}</option>' for level in ("low", "medium", "high"))}
              </select></div><div><label for="edit-difficulty-{task.id}">Difficulty</label><select id="edit-difficulty-{task.id}" name="difficulty">
                {''.join(f'<option value="{level}" {"selected" if task.difficulty == level else ""}>{level.title()}</option>' for level in ("low", "medium", "high"))}
              </select></div></div>
              <label for="edit-deadline-{task.id}">Deadline</label><input id="edit-deadline-{task.id}" name="deadline" type="date" value="{escape(task.deadline or '')}">
              <button class="btn secondary small" type="submit">Save details</button>
            </form>
          </details>"""
        cards.append(f"""
        <article class="task">
          <div class="tasktop"><h3 class="tasktitle">{title}</h3><span class="count">#{task.id}</span></div>
          {description_html}
          <div class="chips"><span class="chip {urgency_class}">Urgency: {escape(task.urgency.title())}</span>
          <span class="chip">Difficulty: {escape(task.difficulty.title())}</span><span class="chip">Due: {deadline}</span>{done_chip}</div>
          <div class="progress" aria-label="{task.completion}% complete"><span style="width:{task.completion}%"></span></div>
          <div class="progresslabel"><span>Progress</span><span>{task.completion}%</span></div>
          {edit_form}
          <div class="actions">
            <form class="inline" method="post" action="/update/{task.id}">
              <label for="progress-{task.id}">%</label><input id="progress-{task.id}" name="completion" type="number" min="0" max="100" value="{task.completion}" required>
              <button class="btn secondary small" type="submit">Save progress</button>
            </form>
            <form method="post" action="/toggle/{task.id}"><button class="btn small" type="submit">{'Unmark' if task.completed else 'Mark complete'}</button></form>
            <form method="post" action="/delete/{task.id}" onsubmit="return confirm('Delete this task?')"><button class="btn danger small" type="submit">Delete</button></form>
          </div>
        </article>""")
    task_content = "".join(cards) or '<div class="empty">No tasks yet. Add your first task to get started.</div>'
    error_html = f'<div class="error" role="alert">{escape(error)}</div>' if error else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#f5f7f4"><title>Taskboard</title>{PAGE_STYLE}</head>
<body><main class="wrap"><div class="top"><span class="brand">Taskboard</span><span class="count">Local task manager</span></div>
<h1>Make room for<br>what matters.</h1><p class="subtitle">{len(tasks)} tasks · {done} completed</p>{error_html}
<div class="grid"><section class="panel"><h2>Add a task</h2><form method="post" action="/add">
<label for="title">Title</label><input id="title" name="title" maxlength="200" required placeholder="What needs doing?">
<label for="description">Description</label><textarea id="description" name="description" placeholder="Add a few details"></textarea>
<div class="row"><div><label for="urgency">Urgency</label><select id="urgency" name="urgency"><option>low</option><option selected>medium</option><option>high</option></select></div>
<div><label for="difficulty">Difficulty</label><select id="difficulty" name="difficulty"><option>low</option><option selected>medium</option><option>high</option></select></div></div>
<label for="deadline">Deadline</label><input id="deadline" name="deadline" type="date">
<button class="btn submit" type="submit">Add task</button></form></section>
<section><div class="list-head"><h2>Your tasks</h2><span class="count">{len(tasks) - done} open</span></div><div class="tasks">{task_content}</div></section></div>
<p class="foot">Your tasks are stored locally in tasks.json.</p></main></body></html>"""


class TaskHandler(BaseHTTPRequestHandler):
    server_version = "Taskboard/1.0"
    max_body_bytes = 1_000_000

    def do_GET(self) -> None:
        if urlsplit(self.path).path != "/":
            self.send_error(404, "Page not found")
            return
        try:
            self._send_html(render_page())
        except TaskManagerError as exc:
            self._send_html(render_page(str(exc), tasks=[]), status=500)

    def do_POST(self) -> None:
        try:
            self._check_origin()
            form = self._read_form()
            path = urlsplit(self.path).path.strip("/").split("/")
            action = path[0]
            service = TaskService(TaskStorage("tasks.json"))
            if action == "add" and len(path) == 1:
                service.add_task(
                    form.get("title", ""), form.get("description", ""),
                    form.get("difficulty", "medium"), form.get("urgency", "medium"),
                    form.get("deadline") or None,
                )
            elif action in {"edit", "update", "toggle", "delete"} and len(path) == 2:
                task_id = path[1]
                if action == "edit":
                    service.update_task(
                        task_id,
                        title=form.get("title", ""),
                        description=form.get("description", ""),
                        urgency=form.get("urgency", "medium"),
                        difficulty=form.get("difficulty", "medium"),
                        deadline=form.get("deadline", ""),
                    )
                elif action == "update":
                    try:
                        completion = int(form.get("completion", ""))
                    except ValueError as exc:
                        raise ValidationError("Completion must be a whole number from 0 to 100.") from exc
                    service.update_task(task_id, completion=completion)
                elif action == "toggle":
                    current = next((task for task in service.list_tasks() if task.id == task_id), None)
                    if current is None:
                        raise TaskNotFoundError(f"Task #{task_id} was not found.")
                    service.set_completed(task_id, not current.completed)
                else:
                    service.delete_task(task_id)
            else:
                self.send_error(404, "Action not found")
                return
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
        except TaskNotFoundError as exc:
            self._send_html(render_page(str(exc), tasks=[]), status=404)
        except (TaskManagerError, ValueError) as exc:
            try:
                page = render_page(str(exc))
            except TaskManagerError:
                page = render_page(str(exc), tasks=[])
            self._send_html(page, status=400)
        except (BrokenPipeError, ConnectionResetError):
            return

    def _check_origin(self) -> None:
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).netloc != self.headers.get("Host"):
            raise ValidationError("Request origin does not match this local website.")

    def _read_form(self) -> dict[str, str]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValidationError("Invalid request length.") from exc
        if length < 0 or length > self.max_body_bytes:
            raise ValidationError("Form submission is too large.")
        raw = self.rfile.read(length)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationError("Form must contain valid UTF-8 text.") from exc
        return {key: values[-1] for key, values in parse_qs(text, keep_blank_values=True).items()}

    def _send_html(self, content: str, status: int = 200) -> None:
        body = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'self'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        print(f"[{self.log_date_time_string()}] {format % args}")


def main() -> None:
    address = "127.0.0.1"
    port = 8000
    server = ThreadingHTTPServer((address, port), TaskHandler)
    print(f"Taskboard running at http://{address}:{port} (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Taskboard...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
