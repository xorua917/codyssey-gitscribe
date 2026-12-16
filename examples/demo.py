"""Reproduce the transcript with synthetic Git changes and a local HTTP stub."""

import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch


PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT / "tests")]

from gitscribe.cli import main
from support import FAKE_KEY, git, initialize, reply, stub_api, working_dir, write


COMMIT = {"title": "회차 정원과 좌석 안내를 갱신", "changes": ["정원을 6석에서 8석으로 변경", "좌석 안내 문구를 덧붙임"]}
PR = {
    "title": "회차 정원과 좌석 안내를 갱신",
    "why": ["변경된 운영 정원과 안내 문구를 반영합니다."],
    "what": ["report.py에서 정원을 8석으로 올리고 좌석 확인 안내를 추가합니다."],
    "how_to_test": ["report.py에서 capacity = 8과 좌석 안내 문구를 확인합니다."],
}


def run(*arguments: str, show: bool = True) -> tuple[int, str, str]:
    output, log = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(log):
        code = main(arguments)
    if show:
        print("\n$ python main.py", *arguments)
        print(log.getvalue(), end="")
        print(output.getvalue(), end="")
        print(f"종료 코드 {code}")
    return code, output.getvalue(), log.getvalue()


def prepare(root: Path) -> None:
    initialize(root)
    write(root, "report.py", "capacity = 8\n")
    git(root, "add", "--", "report.py")
    write(root, "report.py", "capacity = 8\nlabel = '회차 안내'\n"
          "email = 'demo@example.invalid'\ncontact = '010-5555-0199'\n")


def offline_demo() -> int:
    print("GITSCRIBE · 합성 Git 변경과 로컬 HTTP 응답")
    print("실제 코디세이 API 호출 0회. 토큰 수는 테스트 응답의 usage 값입니다.")
    statuses = []
    with stub_api((200, reply(COMMIT, 87)), (200, reply(PR, 112)), (200, reply(COMMIT, 87))) as (url, requests), \
         patch("gitscribe.ai_client.ENDPOINT", url), patch("gitscribe.cli.os.environ", {**os.environ, "AI_API_KEY": FAKE_KEY}):
        statuses.append(run("commit")[0])
        statuses.append(run("pr")[0])
        statuses.append(run("commit", "--convention", "team", "--raw")[0])
        for mode in ("-safe-mode", "--no-safe-mode"):
            code, output, log = run("commit", mode, "--dry-run", show=False)
            statuses.append(code)
            content = json.loads(json.loads(output)["messages"][1]["content"])
            print(f"\n$ python main.py commit {mode} --dry-run")
            print("\n".join(line for line in content["unstaged_diff"].splitlines() if line.startswith(("+email", "+contact"))))
            print(log.splitlines()[-1])
        print(f"\n로컬 HTTP 요청 {len(requests)}회")
    return 2 if any(statuses) or len(requests) != 3 else 0


def entry() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="AI_API_KEY로 합성 diff를 코디세이 API에 전송")
    args = parser.parse_args()
    if args.live and not os.environ.get("AI_API_KEY", "").strip():
        print("AI_API_KEY를 설정해야 코디세이 API를 검증할 수 있습니다.", file=sys.stderr)
        return 2
    with TemporaryDirectory() as directory:
        root = Path(directory)
        prepare(root)
        with working_dir(root):
            if args.live:
                print("GITSCRIBE · 코디세이 API와 합성 Git 변경")
                commit = run("commit")[0]
                pr = run("pr")[0]
                return commit or pr
            return offline_demo()


if __name__ == "__main__":
    raise SystemExit(entry())
