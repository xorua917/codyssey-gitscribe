"""Validate structured drafts and render them with stable section boundaries."""

import json
import re
from dataclasses import dataclass

from .errors import GitscribeError
from .sanitizer import Redactor


FENCED_JSON = re.compile(r"\A```(?:json)?[^\S\n]*\n(.*?)\n```\Z", re.DOTALL | re.IGNORECASE)
TEAM_PREFIX = re.compile(r"^(?:feat|fix|docs|refactor|test|chore)(?:\([a-zA-Z0-9._/-]{1,24}\))?!?:\s+\S")
LEADING_MARKUP = re.compile(r"^(?:(?:[-*•#]+|\d+[.)])\s+)+")
PR_SECTIONS = (("why", "Why"), ("what", "What"), ("how_to_test", "How to Test"))


@dataclass(frozen=True)
class Draft:
    title: str
    body: str
    shortened: bool

    def render(self, kind: str, *, raw: bool) -> str:
        if raw:
            return self.title + ("\n\n" + self.body if self.body else "")
        if kind == "commit":
            return "── Commit Message ──\n" + self.render(kind, raw=True)
        return f"── PR Title ──\n{self.title}\n\n── PR Body ──\n{self.body}"


def one_line(value: str, redactor: Redactor) -> str:
    clean = " ".join(redactor.clean(value).split())
    return LEADING_MARKUP.sub("", clean).strip()


def shortened_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    first = text[:limit - 1].rstrip()
    word_break = first.rfind(" ")
    if word_break >= limit * 0.75:
        first = first[:word_break]
    return first + "…"


def bullets(value: object, redactor: Redactor, *, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str):
            clean = one_line(item, redactor)
            if any(letter.isalnum() for letter in clean):
                result.append("- " + shortened_text(clean, 300))
        if len(result) == limit:
            break
    return result


def validate_draft(content: str, kind: str, convention: str, redactor: Redactor) -> Draft:
    candidate = content.replace("\r\n", "\n").strip()
    match = FENCED_JSON.fullmatch(candidate)
    if match:
        candidate = match.group(1)
    try:
        fields = json.loads(candidate)
    except (ValueError, RecursionError):
        raise GitscribeError("AI 초안이 JSON 형식이 아닙니다. 모델을 바꾸거나 다시 실행하세요.") from None
    raw_title = fields.get("title") if isinstance(fields, dict) else None
    title = one_line(raw_title, redactor) if isinstance(raw_title, str) else ""
    if not any(letter.isalnum() for letter in title):
        raise GitscribeError("AI 초안에 제목이 없습니다.")
    if convention == "team" and not TEAM_PREFIX.match(title):
        title = "chore: " + title
    limit = 72 if kind == "commit" else 80
    short = shortened_text(title, limit)
    if kind == "commit":
        body = "\n".join(bullets(fields.get("changes"), redactor, limit=2))
    else:
        sections = []
        for key, heading in PR_SECTIONS:
            items = bullets(fields.get(key), redactor, limit=4)
            if not items:
                raise GitscribeError(f"AI 초안의 {heading} 섹션에 내용이 있는 불릿이 필요합니다.")
            sections.append("\n".join([f"## {heading}", *items]))
        body = "\n\n".join(sections)
    return Draft(short, body, title != short)
