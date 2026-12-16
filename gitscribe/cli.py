"""Command-line entry point. Stdout carries drafts and stderr carries status."""

import argparse
import json
import os
import re
import sys
from io import TextIOWrapper
from pathlib import Path
from collections.abc import Sequence
from typing import TextIO

from .ai_client import CodysseyClient, DEFAULT_MAX_TOKENS, DEFAULT_MODEL, encode_request, request_payload
from .drafts import Draft, validate_draft
from .errors import GitscribeError
from .git_client import GitReader
from .prompts import CONVENTIONS, messages_for
from .sanitizer import Redactor


MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:-]{0,99}")
STATUS_COLORS = {"INFO": "36", "DONE": "32", "WARN": "33", "ERROR": "31"}


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        redactor = Redactor(os.environ.get("AI_API_KEY", "").strip(), safe_mode=True)
        super().error(redactor.clean(message))


def bounded_integer(value: str, maximum: int) -> int:
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("정수를 입력하세요.") from None
    if not 1 <= parsed <= maximum:
        raise argparse.ArgumentTypeError(f"1부터 {maximum:,}까지 입력하세요.")
    return parsed


def temperature(value: str) -> float | None:
    if value == "auto":
        return None
    try:
        parsed = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("auto 또는 0에서 2 사이를 입력하세요.") from None
    if not 0 <= parsed <= 2:
        raise argparse.ArgumentTypeError("auto 또는 0에서 2 사이를 입력하세요.")
    return parsed


def token_limit(value: str) -> int | None:
    return None if value == "auto" else bounded_integer(value, 4096)


def build_parser() -> argparse.ArgumentParser:
    result = SafeParser(
        prog="python main.py", add_help=False, allow_abbrev=False,
        description="GITSCRIBE · Git 변경을 읽어 커밋 메시지와 Pull Request 초안을 만듭니다.",
    )
    result.add_argument("-h", "-help", "--help", action="help", help="사용법을 표시합니다")
    commands = result.add_subparsers(dest="kind", required=True)
    for name, help_text in (("commit", "커밋 메시지 초안"), ("pr", "Pull Request 초안")):
        command = commands.add_parser(name, help=help_text, add_help=False, allow_abbrev=False)
        command.add_argument("-h", "-help", "--help", action="help", help="사용법을 표시합니다")
        command.add_argument("-model", "--model", default=DEFAULT_MODEL, metavar="ID",
                             help=f"모델 ID (기본 {DEFAULT_MODEL})")
        command.add_argument("-temperature", "--temperature", type=temperature, metavar="0–2|auto",
                             help="샘플링 온도 (기본 auto, 모델 기본값)")
        command.add_argument("-max-tokens", "--max-tokens", type=token_limit, default=DEFAULT_MAX_TOKENS,
                             metavar="N|auto", help=f"생성 토큰 상한 (기본 {DEFAULT_MAX_TOKENS})")
        safe = command.add_mutually_exclusive_group()
        safe.add_argument("-safe-mode", "--safe-mode", action="store_true", default=True,
                          help="기본 보호에 전화번호 마스킹을 추가합니다 (기본 켬)")
        safe.add_argument("--no-safe-mode", dest="safe_mode", action="store_false",
                          help="전화번호 마스킹을 끕니다. 키·이메일 보호는 적용됩니다")
        command.add_argument("-max-files", "--max-files", type=lambda value: bounded_integer(value, 30),
                             default=10, metavar="N", help="보낼 파일 수 (기본 10, 최대 30)")
        command.add_argument("-max-lines", "--max-lines", type=lambda value: bounded_integer(value, 600),
                             default=200, metavar="N", help="보낼 diff 줄 수 (기본 200, 최대 600)")
        command.add_argument("-convention", "--convention", choices=CONVENTIONS, default="plain",
                             help="제목과 본문의 팀 규칙 (기본 plain)")
        mode = command.add_mutually_exclusive_group()
        mode.add_argument("--dry-run", action="store_true", help="전송할 JSON을 로컬에서 미리 봅니다")
        mode.add_argument("--raw", action="store_true", help="복사할 제목과 본문을 표준 출력에 기록합니다")
    return result


def supports_color(stream: TextIO) -> bool:
    if not stream.isatty() or os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return False
    if os.name != "nt":
        return True

    from ctypes import byref, c_uint32, c_void_p, windll
    from msvcrt import get_osfhandle

    try:
        handle = c_void_p(get_osfhandle(stream.fileno()))
    except (OSError, ValueError):
        return False
    mode = c_uint32()
    enable_virtual_terminal_processing = 0x0004
    return bool(windll.kernel32.GetConsoleMode(handle, byref(mode))
                and mode.value & enable_virtual_terminal_processing)


def status(level: str, message: str) -> None:
    tag = f"[{level}]"
    if (color := STATUS_COLORS.get(level)) and supports_color(sys.stderr):
        tag = f"\x1b[1;{color}m{tag}\x1b[0m"
    print(f"{tag} {message}", file=sys.stderr, flush=True)


def print_draft(draft: Draft, kind: str, *, raw: bool) -> None:
    message = draft.render(kind, raw=raw)
    if not raw and supports_color(sys.stdout):
        heading, title, body = message.split("\n", 2) if "\n" in message.removeprefix(
            message.partition("\n")[0] + "\n"
        ) else (*message.split("\n", 1), "")
        lines = [f"\x1b[1;36m{heading}\x1b[0m", f"\x1b[1m{title}\x1b[0m"]
        if body:
            lines.extend(f"\x1b[1;36m{line}\x1b[0m" if line.startswith(("── ", "## ")) else line
                         for line in body.split("\n"))
        message = "\n".join(lines)
    print(message)


def run(args: argparse.Namespace) -> int:
    key = os.environ.get("AI_API_KEY", "").strip()
    redactor = Redactor(key, args.safe_mode)
    client = None
    try:
        if not MODEL_ID.fullmatch(args.model) or redactor.clean(args.model) != args.model:
            raise GitscribeError("-model에 올바른 모델 ID를 입력하세요.")
        git = GitReader(Path.cwd())
        changes = git.status()
        if not changes:
            status("INFO", "변경 사항이 없습니다.")
            return 0

        patch = git.patch(changes, redactor, max_files=args.max_files, max_lines=args.max_lines)
        status("INFO", f"Git 변경 {len(changes)}개 · 전송 후보 {len(patch.files)}개 · diff {patch.line_count}줄")
        if patch.files:
            names = ", ".join(redactor.clean(" ".join(item.path.split())) for item in patch.files)
            status("INFO", f"파일 {names}")
        if patch.excluded_count or patch.untracked_count:
            status("INFO", f"민감 파일 제외 {patch.excluded_count}개 · 미추적 항목 제외 {patch.untracked_count}개")
        if patch.truncated:
            status("WARN", "전송 한도에 맞춰 일부 변경만 사용합니다.")
        if not patch.line_count:
            status("INFO", "전송할 diff가 없습니다. 새 파일을 포함하려면 검토 후 해당 파일을 스테이징하세요.")
            return 0

        status("INFO", f"모델 {args.model} · 안전 모드 {'ON' if args.safe_mode else 'OFF'}"
                       f" · diff {patch.byte_count:,}바이트")
        messages = messages_for(args.kind, args.convention, patch)
        payload = request_payload(args.model, messages, args.temperature, args.max_tokens)
        if args.dry_run:
            encode_request(payload)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            status("DONE", "전송 내용을 로컬에 표시했습니다.")
            return 0
        if not key:
            raise GitscribeError("AI_API_KEY 환경변수가 필요합니다. README의 키 설정 방법을 확인하세요.")
        if not key.isascii() or not key.isprintable() or " " in key:
            raise GitscribeError("AI_API_KEY 형식이 올바르지 않습니다. 발급된 키를 환경변수로 다시 설정하세요.")

        client = CodysseyClient(key)
        status("INFO", "코디세이 AI API에 변경 내용을 요청합니다.")
        completion = client.complete(payload)
        if completion.total_tokens is not None:
            status("INFO", f"API 응답 사용량 {completion.total_tokens:,}토큰")
        draft = validate_draft(completion.content, args.kind, args.convention, redactor)
        if draft.shortened:
            status("WARN", "제목을 허용 길이에 맞게 줄였습니다.")
        elif args.kind == "commit" and len(draft.title) > 50:
            status("INFO", "커밋 제목의 권장 길이는 50자입니다.")
        print_draft(draft, args.kind, raw=args.raw)
        status("DONE", "초안을 생성했습니다. 내용을 검토한 뒤 사용하세요.")
        return 0
    finally:
        if client and client.adjustment:
            status("WARN", client.adjustment)
        status("INFO", f"API 호출 {client.attempts if client else 0}회")


def main(argv: Sequence[str] | None = None) -> int:
    if argv is None:
        for stream in (sys.stdout, sys.stderr):
            if isinstance(stream, TextIOWrapper):
                stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except GitscribeError as error:
        status("ERROR", str(error))
        return 2
    except KeyboardInterrupt:
        status("INFO", "작업을 취소했습니다.")
        return 130
