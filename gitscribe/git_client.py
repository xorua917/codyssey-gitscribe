"""Read staged and unstaged patches without changing Git state."""

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .errors import GitscribeError
from .sanitizer import Redactor, sensitive_path


MAX_DIFF_BYTES = 20_000
GIT_CONTEXT_VARIABLES = {
    "AI_API_KEY", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
}
CONFLICT_CODES = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}


@dataclass(frozen=True)
class Change:
    code: str
    path: str


@dataclass(frozen=True)
class Patch:
    files: tuple[Change, ...]
    staged: str
    unstaged: str
    excluded_count: int
    untracked_count: int
    truncated: bool

    @property
    def line_count(self) -> int:
        return len(self.staged.splitlines()) + len(self.unstaged.splitlines())

    @property
    def byte_count(self) -> int:
        return len(self.staged.encode("utf-8")) + len(self.unstaged.encode("utf-8"))


class GitReader:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _git(self, command: str, *args: str) -> bytes:
        env = {name: value for name, value in os.environ.items() if name not in GIT_CONTEXT_VARIABLES}
        env["GIT_OPTIONAL_LOCKS"] = "0"
        try:
            result = subprocess.run(
                ["git", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false",
                 "--literal-pathspecs", command, *args],
                cwd=self.root, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                check=True, timeout=15,
            )
        except FileNotFoundError:
            raise GitscribeError("Git을 찾을 수 없습니다. Git을 설치한 뒤 다시 실행하세요.") from None
        except subprocess.TimeoutExpired:
            raise GitscribeError(f"git {command} 실행 시간이 초과됐습니다.") from None
        except subprocess.CalledProcessError as error:
            raise GitscribeError(
                f"git {command} 실행이 실패했습니다 (종료 코드 {error.returncode}). 저장소 상태와 접근 권한을 확인하세요."
            ) from None
        except OSError:
            raise GitscribeError(f"git {command}를 시작할 수 없습니다. Git 설치와 실행 권한을 확인하세요.") from None
        return result.stdout

    def status(self) -> list[Change]:
        marker = self.root / ".git"
        if not (marker.is_dir() or marker.is_file()):
            raise GitscribeError("Git 저장소의 프로젝트 루트로 이동해 실행하세요.")
        output = self._git("status", "--porcelain=v1", "-z", "--no-renames",
                           "--untracked-files=normal", "--ignore-submodules=dirty")
        changes = [Change(row[:2].decode("ascii"), os.fsdecode(row[3:]))
                   for row in output.split(b"\0") if row]
        if any(change.code in CONFLICT_CODES for change in changes):
            raise GitscribeError("병합 충돌을 해결한 뒤 다시 실행하세요.")
        return changes

    def patch(self, changes: list[Change], redactor: Redactor, *, max_files: int, max_lines: int) -> Patch:
        untracked = sum(change.code == "??" for change in changes)
        eligible = [change for change in changes if change.code != "??" and not sensitive_path(change.path)]
        selected = eligible[:max_files]
        excluded = len(changes) - untracked - len(eligible)
        staged = redactor.clean(self._diff(selected, cached=True))
        unstaged = redactor.clean(self._diff(selected, cached=False))
        texts, clipped = bound_patch(staged, unstaged, max_lines)
        public_names = tuple(Change(item.code, redactor.clean(item.path)[:240]) for item in selected)
        return Patch(public_names, *texts, excluded, untracked, clipped or len(eligible) > max_files)

    def _diff(self, selected: list[Change], *, cached: bool) -> str:
        column = 0 if cached else 1
        paths = [item.path for item in selected if item.code[column] != " "]
        if not paths:
            return ""
        scope = ["--cached"] if cached else []
        data = self._git(
            "diff", *scope, "--no-ext-diff", "--no-textconv", "--no-color",
            "--no-renames", "--submodule=short", "--ignore-submodules=dirty", "--", *paths,
        )
        return data.decode("utf-8", errors="replace")


def bound_patch(staged: str, unstaged: str, max_lines: int) -> tuple[tuple[str, str], bool]:
    """Count lines and bytes once across both patches, with staged lines first."""
    remaining_lines, remaining_bytes = max_lines, MAX_DIFF_BYTES
    limited: list[str] = []
    clipped = False
    for patch in (staged, unstaged):
        kept = []
        for line in patch.splitlines(keepends=True):
            if not remaining_lines or not remaining_bytes:
                clipped = True
                break
            encoded = line.encode("utf-8")
            if len(encoded) > remaining_bytes:
                kept.append(encoded[:remaining_bytes].decode("utf-8", errors="ignore"))
                remaining_bytes = 0
                clipped = True
                break
            kept.append(line)
            remaining_lines -= 1
            remaining_bytes -= len(encoded)
        limited.append("".join(kept))
    return (limited[0], limited[1]), clipped
