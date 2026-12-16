import json
import unittest

from gitscribe.ai_client import encode_request, parse_response
from gitscribe.drafts import validate_draft
from gitscribe.errors import GitscribeError
from gitscribe.git_client import bound_patch
from gitscribe.sanitizer import Redactor, sensitive_path


class DraftAndSafetyTests(unittest.TestCase):
    redactor = Redactor(None, safe_mode=True)

    def test_commit_length_newlines_and_two_bullets(self) -> None:
        content = json.dumps({"title": "가" * 120 + "\n가", "changes": ["- 첫 번째", "둘째", "셋째"]})
        draft = validate_draft(f"```json\n{content}\n```", "commit", "plain", self.redactor)
        self.assertEqual(len(draft.title), 72)
        self.assertNotIn("\n", draft.title)
        self.assertTrue(draft.shortened)
        self.assertEqual(draft.body.splitlines(), ["- 첫 번째", "- 둘째"])

    def test_pr_length_and_bullets(self) -> None:
        response = {"title": "가" * 90, "why": ["배경"], "what": ["변경"], "how_to_test": ["검증"]}
        draft = validate_draft(json.dumps(response), "pr", "plain", self.redactor)
        self.assertEqual(len(draft.title), 80)
        self.assertEqual(draft.body, "## Why\n- 배경\n\n## What\n- 변경\n\n## How to Test\n- 검증")

    def test_each_pr_section_requires_a_substantive_bullet(self) -> None:
        pr = {"title": "검증할 초안", "why": ["배경"], "what": ["변경"], "how_to_test": ["검증"]}
        for name, heading in (("why", "Why"), ("what", "What"), ("how_to_test", "How to Test")):
            with self.subTest(section=name), self.assertRaisesRegex(GitscribeError, heading):
                validate_draft(json.dumps({**pr, name: [" ", "-"]}), "pr", "plain", self.redactor)

    def test_plain_and_team_preserve_context(self) -> None:
        content = '{"title":"docs(bookings): 슬롯 확인 안내"}'
        self.assertEqual(validate_draft(content, "commit", "team", self.redactor).title,
                         "docs(bookings): 슬롯 확인 안내")
        content = '{"title":"슬롯 확인 안내"}'
        self.assertEqual(validate_draft(content, "commit", "plain", self.redactor).title, "슬롯 확인 안내")
        self.assertEqual(validate_draft(content, "commit", "team", self.redactor).title, "chore: 슬롯 확인 안내")

    def test_redacts_response_and_removes_terminal_controls(self) -> None:
        raw = json.dumps({"title": "메모 \x1b]52;value\x07", "changes": ["Authorization: Bearer fixture-token",
                                                                "E-mail demo@example.invalid"]})
        output = validate_draft(raw, "commit", "plain", self.redactor).render("commit", raw=True)
        for value in ("\x1b", "\x07", "fixture-token", "demo@example.invalid"):
            self.assertNotIn(value, output)

    def test_sensitive_paths_and_patterns(self) -> None:
        for name in (".env.local", "infra/.aws/config", "credentials-prod.json", "example/private.pem"):
            self.assertTrue(sensitive_path(name))
        self.assertFalse(sensitive_path("app/auth.py"))
        raw = ("+-----BEGIN PRIVATE KEY-----\n+FAKE_PEM_CONTENT\n+-----END PRIVATE KEY-----\n"
               "+url = 'postgresql://sample:synthetic-password@localhost/demo'\n"
               "+example='ghp_syntheticfixture1234'\n+access='eyJfixture.part.sig'")
        clean = self.redactor.clean(raw)
        for value in ("FAKE_PEM_CONTENT", "synthetic-password", "ghp_syntheticfixture1234", "eyJfixture.part.sig"):
            self.assertNotIn(value, clean)

    def test_limits_apply_across_staged_and_unstaged(self) -> None:
        texts, clipped = bound_patch("one\ntwo\n", "three\nfour\n", 3)
        self.assertEqual(texts, ("one\ntwo\n", "three\n"))
        self.assertTrue(clipped)
        with self.assertRaisesRegex(GitscribeError, "요청 크기"):
            encode_request({"messages": ["x" * 100_001]})
        with self.assertRaisesRegex(GitscribeError, "응답 크기"):
            parse_response(b"x" * 256_001)

    def test_response_can_omit_usage_and_reports_truncation(self) -> None:
        response = {"choices": [{"message": {"content": "text"}, "finish_reason": "stop"}]}
        self.assertIsNone(parse_response(json.dumps(response).encode()).total_tokens)
        response["choices"][0]["finish_reason"] = "length"
        with self.assertRaisesRegex(GitscribeError, "토큰 한도"):
            parse_response(json.dumps(response).encode())
