"""Disposable Git repositories and an HTTP stub used only by the tests."""

import json
import os
import subprocess
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread


FAKE_KEY = "synthetic-key-usable-only-in-tests"


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
        cwd=root, capture_output=True, check=True, encoding="utf-8",
    ).stdout


def initialize(root: Path, *, commit: bool = True) -> None:
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Synthetic Test")
    git(root, "config", "user.email", "synthetic@example.invalid")
    if commit:
        (root / "report.py").write_text("capacity = 6\n", encoding="utf-8")
        git(root, "add", "--", "report.py")
        git(root, "commit", "-qm", "Start the synthetic capacity example")


def write(root: Path, name: str, content: str) -> None:
    (root / name).write_text(content, encoding="utf-8")


def reply(draft: dict, tokens: int = 71) -> bytes:
    data = {
        "choices": [{"message": {"content": json.dumps(draft, ensure_ascii=False)}, "finish_reason": "stop"}],
        "usage": {"total_tokens": tokens},
    }
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


@contextmanager
def stub_api(*responses: tuple[int, bytes] | tuple[int, bytes, dict]) -> Iterator[tuple[str, list[dict]]]:
    pending = deque(responses)
    requests: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self._request()

        def do_GET(self) -> None:
            self._request()

        def _request(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            requests.append({"method": self.command, "path": self.path,
                             "auth": self.headers.get("Authorization"),
                             "type": self.headers.get("Content-Type"),
                             "payload": json.loads(raw) if raw else None})
            status, body, *headers = pending.popleft() if pending else (500, b"Unexpected request")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            for name, value in (headers[0] if headers else {}).items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            return

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1/chat/completions", requests
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def working_dir(path: Path) -> Iterator[None]:
    original = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(original)
