"""Exercise the real command flow against Git and a local HTTP stub."""

import contextlib
import io
import json
import os
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError

from gitscribe.cli import main, supports_color
from support import FAKE_KEY, git, initialize, reply, stub_api, working_dir, write


COMMIT = {"title": "회차 정원을 8석으로 조정", "changes": ["report.py의 회차 정원을 갱신"]}
PR = {
    "title": "회차 정원을 8석으로 조정",
    "why": ["변경된 회차 정원을 코드에 반영"],
    "what": ["report.py의 정원 값을 6에서 8로 변경"],
    "how_to_test": ["report.py에서 capacity 값이 8인지 확인"],
}


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        initialize(self.root)

    def run_cli(self, *args: str, key: str = FAKE_KEY) -> tuple[int, str, str]:
        output, errors = io.StringIO(), io.StringIO()
        with working_dir(self.root), patch("gitscribe.cli.os.environ", {**os.environ, "AI_API_KEY": key}), \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                result = main(args)
            except SystemExit as error:
                result = error.code
        return result, output.getvalue(), errors.getvalue()

    def test_help_and_option_ranges(self) -> None:
        code, output, _ = self.run_cli("commit", "-help")
        self.assertEqual(code, 0)
        for flag in ("-model", "-temperature", "-max-tokens", "-safe-mode", "--convention"):
            self.assertIn(flag, output)
        for option, value in (("-temperature", "nan"), ("-max-files", "31"),
                              ("-max-tokens", "0"), ("-max-lines", "601")):
            with self.subTest(option=option):
                self.assertEqual(self.run_cli("commit", option, value)[0], 2)
        code, _, errors = self.run_cli("commit", "--unexpected", FAKE_KEY)
        self.assertEqual(code, 2)
        self.assertNotIn(FAKE_KEY, errors)

    def test_clean_repo_needs_no_key_or_http(self) -> None:
        with patch("gitscribe.cli.CodysseyClient") as api:
            code, output, errors = self.run_cli("commit", key="")
        self.assertEqual((code, output), (0, ""))
        self.assertIn("변경 사항이 없습니다", errors)
        self.assertIn("API 호출 0회", errors)
        api.assert_not_called()

    def test_outside_root_does_not_call_git(self) -> None:
        self.root = self.root / "nested"
        self.root.mkdir()
        with patch("gitscribe.git_client.subprocess.run") as command:
            code, output, errors = self.run_cli("commit")
        self.assertEqual((code, output), (2, ""))
        self.assertIn("프로젝트 루트", errors)
        command.assert_not_called()

    def test_missing_git_has_actionable_message(self) -> None:
        with patch("gitscribe.git_client.subprocess.run", side_effect=FileNotFoundError):
            code, output, errors = self.run_cli("pr")
        self.assertEqual((code, output), (2, ""))
        self.assertIn("Git을 찾을 수 없습니다", errors)

    def test_git_diagnostic_does_not_echo_untrusted_stderr(self) -> None:
        from subprocess import CalledProcessError

        with patch("gitscribe.git_client.subprocess.run", side_effect=CalledProcessError(19, "git", stderr=FAKE_KEY)):
            code, _, errors = self.run_cli("commit")
        self.assertEqual(code, 2)
        self.assertIn("종료 코드 19", errors)
        self.assertNotIn(FAKE_KEY, errors)

    def test_missing_key_and_invalid_model(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        with patch("gitscribe.cli.CodysseyClient") as api:
            self.assertIn("AI_API_KEY 환경변수", self.run_cli("pr", key="")[2])
            code, _, errors = self.run_cli("pr", "-model", FAKE_KEY)
            self.assertEqual(code, 2)
            self.assertIn("모델 ID", errors)
            self.assertNotIn(FAKE_KEY, errors)
        api.assert_not_called()

    def test_untracked_file_content_is_not_read(self) -> None:
        write(self.root, "draft.txt", "LOCAL_ONLY_VALUE")
        code, output, errors = self.run_cli("commit", "--dry-run")
        self.assertEqual((code, output), (0, ""))
        self.assertIn("미추적 항목 제외 1개", errors)
        self.assertIn("API 호출 0회", errors)

    def test_unborn_head_and_literal_unicode_path(self) -> None:
        with TemporaryDirectory() as directory:
            self.root = Path(directory)
            initialize(self.root, commit=False)
            write(self.root, "회차[1].txt", "첫 회차 일정\n")
            git(self.root, "add", "--", "회차[1].txt")
            code, output, _ = self.run_cli("commit", "--dry-run")
        self.assertEqual(code, 0)
        data = json.loads(json.loads(output)["messages"][1]["content"])
        self.assertEqual(data["files"], [{"path": "회차[1].txt", "status": "A "}])
        self.assertIn("+첫 회차 일정", data["staged_diff"])

    def test_commit_captures_both_patches_and_leaves_git_unchanged(self) -> None:
        write(self.root, "report.py", "capacity = 7\n")
        git(self.root, "add", "--", "report.py")
        write(self.root, "report.py", "capacity = 8\n")
        write(self.root, "문의.txt", "untouched untracked file\n")
        before = git(self.root, "status", "--porcelain=v1", "-z"), git(self.root, "diff"), git(self.root, "diff", "--cached")
        with stub_api((200, reply(COMMIT))) as (url, requests), patch("gitscribe.ai_client.ENDPOINT", url):
            code, output, errors = self.run_cli("commit", "-model", "gemini-3-flash",
                                               "-temperature", "0.4", "-max-tokens", "500")
        self.assertEqual(code, 0)
        self.assertIn("Commit Message", output)
        self.assertIn(COMMIT["title"], output)
        self.assertIn("API 호출 1회", errors)
        self.assertIn("71토큰", errors)
        self.assertEqual(len(requests), 1)
        request = requests[0]
        self.assertEqual((request["method"], request["path"], request["type"], request["auth"]),
                         ("POST", "/v1/chat/completions", "application/json", f"Bearer {FAKE_KEY}"))
        sent = request["payload"]
        self.assertEqual((sent["model"], sent["temperature"], sent["max_tokens"]), ("gemini-3-flash", 0.4, 500))
        change = json.loads(sent["messages"][1]["content"])
        self.assertEqual(change["files"], [{"path": "report.py", "status": "MM"}])
        self.assertIn("+capacity = 7", change["staged_diff"])
        self.assertIn("+capacity = 8", change["unstaged_diff"])
        self.assertNotIn("문의.txt", sent["messages"][1]["content"])
        self.assertEqual(before, (git(self.root, "status", "--porcelain=v1", "-z"), git(self.root, "diff"),
                                  git(self.root, "diff", "--cached")))

    def test_pr_prints_three_sections_and_raw_has_no_decoration(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        with stub_api((200, reply(PR)), (200, reply(PR))) as (url, requests), patch("gitscribe.ai_client.ENDPOINT", url):
            rendered = self.run_cli("pr")
            raw = self.run_cli("pr", "--raw", "--convention", "team")
        self.assertEqual((rendered[0], raw[0]), (0, 0))
        self.assertIn("PR Title", rendered[1])
        self.assertIn("PR Body", rendered[1])
        self.assertIn("## Why\n-", raw[1])
        self.assertIn("## What\n-", raw[1])
        self.assertIn("## How to Test\n-", raw[1])
        self.assertTrue(raw[1].startswith("chore: "))
        self.assertNotIn("PR Title", raw[1])
        self.assertIn("type(scope): title", requests[1]["payload"]["messages"][0]["content"])
        self.assertNotIn("temperature", requests[0]["payload"])

    def test_color_requires_a_supported_terminal(self) -> None:
        terminal = io.StringIO()
        with patch("gitscribe.cli.os.name", "posix"), patch("gitscribe.cli.os.environ", {"TERM": "xterm"}):
            self.assertFalse(supports_color(terminal))
            with patch.object(terminal, "isatty", return_value=True):
                self.assertTrue(supports_color(terminal))
                with patch("gitscribe.cli.os.environ", {"NO_COLOR": "1"}):
                    self.assertFalse(supports_color(terminal))
                with patch("gitscribe.cli.os.environ", {"TERM": "dumb"}):
                    self.assertFalse(supports_color(terminal))

    def test_terminal_styles_preserve_drafts_logs_and_raw_output(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        response = (200, reply(PR))
        with stub_api(response, response, response, response) as (url, _), patch("gitscribe.ai_client.ENDPOINT", url):
            plain = self.run_cli("pr")
            plain_raw = self.run_cli("pr", "--raw")
            with patch("gitscribe.cli.supports_color", return_value=True):
                styled = self.run_cli("pr")
                styled_raw = self.run_cli("pr", "--raw")
                error = self.run_cli("pr", key="")
        ansi = re.compile(r"\x1b\[[\d;]*m")
        self.assertEqual((plain[0], styled[0], styled_raw[0]), (0, 0, 0))
        self.assertEqual(tuple(ansi.sub("", text) for text in styled[1:]), plain[1:])
        self.assertIn("\x1b[1;36m── PR Title ──\x1b[0m", styled[1])
        self.assertIn("\x1b[1m" + PR["title"] + "\x1b[0m", styled[1])
        self.assertIn("\x1b[1;36m## How to Test\x1b[0m", styled[1])
        self.assertIn("\x1b[1;32m[DONE]\x1b[0m", styled[2])
        self.assertEqual(styled_raw[1], plain_raw[1])
        self.assertEqual(error[:2], (2, ""))
        self.assertIn("\x1b[1;31m[ERROR]\x1b[0m AI_API_KEY", error[2])

    def test_preview_and_wire_payload_redact_and_exclude(self) -> None:
        write(self.root, "report.py", f"password = 'sample-secret'\ncontact = 'demo@example.invalid'\n"
              f"phone = '010-5555-0199'\nmarker = '{FAKE_KEY}'\n")
        write(self.root, ".env.production", "FILE_SHOULD_NOT_BE_SENT\n")
        git(self.root, "add", "-f", "--", ".env.production")
        with stub_api((200, reply(COMMIT))) as (url, requests), patch("gitscribe.ai_client.ENDPOINT", url):
            code, wire_output, wire_log = self.run_cli("commit", "-safe-mode")
        self.assertEqual(code, 0)
        wire = json.dumps(requests[0]["payload"], ensure_ascii=False)
        on = self.run_cli("commit", "-safe-mode", "--dry-run")
        off = self.run_cli("commit", "--no-safe-mode", "--dry-run")
        self.assertEqual((on[0], off[0]), (0, 0))
        self.assertEqual(requests[0]["payload"], json.loads(on[1]))
        for result in (wire, wire_output, wire_log, on[1], on[2], off[1], off[2]):
            for hidden in (FAKE_KEY, "FILE_SHOULD_NOT_BE_SENT", ".env.production", "sample-secret", "demo@example.invalid"):
                self.assertNotIn(hidden, result)
        self.assertIn("[REDACTED:email]", on[1])
        self.assertIn("[REDACTED:phone]", on[1])
        self.assertNotIn("010-5555-0199", on[1])
        self.assertIn("010-5555-0199", off[1])
        self.assertIn("API 호출 0회", off[2])

    def test_file_line_and_byte_limits(self) -> None:
        write(self.root, "report.py", "value = '" + "한" * 20_000 + "'\n")
        write(self.root, "second.txt", "row\n" * 20)
        git(self.root, "add", "--", "second.txt")
        code, output, errors = self.run_cli("commit", "--dry-run", "-max-files", "1", "-max-lines", "6")
        self.assertEqual(code, 0)
        data = json.loads(json.loads(output)["messages"][1]["content"])
        self.assertEqual(len(data["files"]), 1)
        self.assertLessEqual(len(data["unstaged_diff"].splitlines()), 6)
        self.assertLessEqual(len(data["unstaged_diff"].encode()), 20_000)
        self.assertTrue(data["truncated"])
        self.assertNotIn("second.txt", output)
        self.assertIn("일부 변경만", errors)

    def test_http_failures_are_safe_and_do_not_retry(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        for http_status, expected in ((401, "인증"), (403, "권한"), (429, "요청 한도"), (503, "서버 오류")):
            with self.subTest(status=http_status), stub_api((http_status, FAKE_KEY.encode())) as (url, requests), \
                 patch("gitscribe.ai_client.ENDPOINT", url):
                code, output, errors = self.run_cli("commit")
                self.assertEqual((code, output, len(requests)), (2, "", 1))
                self.assertIn(expected, errors)
                self.assertNotIn(FAKE_KEY, errors)
                self.assertIn("API 호출 1회", errors)

    def test_network_timeout_and_connection_errors(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        for error, expected in ((TimeoutError(), "시간이 초과"), (URLError(FAKE_KEY), "네트워크")):
            with self.subTest(exception=type(error)), \
                 patch("gitscribe.ai_client.build_opener") as opener:
                opener.return_value.open.side_effect = error
                code, _, errors = self.run_cli("pr")
                self.assertEqual(code, 2)
                self.assertIn(expected, errors)
                self.assertNotIn(FAKE_KEY, errors)

    def test_provider_rejects_unknown_model(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        body = b'{"error":{"code":"model_not_found","param":"model"}}'
        with stub_api((404, body)) as (url, requests), patch("gitscribe.ai_client.ENDPOINT", url):
            code, _, errors = self.run_cli("pr", "-model", "fictional-model")
        self.assertEqual((code, len(requests)), (2, 1))
        self.assertIn("지정한 모델", errors)

    def test_parameter_compatibility_uses_one_extra_request(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        body = b'{"error":{"param":"max_tokens","code":"unsupported_parameter"}}'
        with stub_api((400, body), (200, reply(COMMIT))) as (url, requests), patch("gitscribe.ai_client.ENDPOINT", url):
            code, _, errors = self.run_cli("commit")
        self.assertEqual((code, len(requests)), (0, 2))
        self.assertEqual(requests[0]["payload"]["max_tokens"], 900)
        self.assertNotIn("max_tokens", requests[1]["payload"])
        self.assertEqual(requests[1]["payload"]["max_completion_tokens"], 900)
        self.assertIn("API 호출 2회", errors)

    def test_temperature_can_fall_back_but_second_rejection_stops(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        temp = b'{"error":{"param":"temperature","code":"unsupported_value"}}'
        tokens = b'{"error":{"param":"max_tokens","code":"unsupported_parameter"}}'
        with stub_api((400, temp), (400, tokens)) as (url, requests), patch("gitscribe.ai_client.ENDPOINT", url):
            code, output, errors = self.run_cli("commit", "-temperature", "0.2")
        self.assertEqual((code, output, len(requests)), (2, "", 2))
        self.assertNotIn("temperature", requests[1]["payload"])
        self.assertIn("API 호출 2회", errors)

    def test_redirect_does_not_forward_authorization(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        with stub_api((200, reply(COMMIT))) as (other_url, other_requests):
            with stub_api((302, b"", {"Location": other_url})) as (url, requests), \
                 patch("gitscribe.ai_client.ENDPOINT", url):
                code, _, errors = self.run_cli("commit")
        self.assertEqual((code, len(requests), len(other_requests)), (2, 1, 0))
        self.assertIn("주소 이동", errors)

    def test_malformed_or_incomplete_response_never_prints_a_partial_draft(self) -> None:
        write(self.root, "report.py", "capacity = 8\n")
        for body, message in ((b"not-json", "Chat Completions JSON"), (reply({"title": "초안"}), "Why 섹션")):
            with self.subTest(error=message), stub_api((200, body)) as (url, requests), \
                 patch("gitscribe.ai_client.ENDPOINT", url):
                code, output, errors = self.run_cli("pr")
                self.assertEqual((code, output, len(requests)), (2, "", 1))
                self.assertIn(message, errors)
