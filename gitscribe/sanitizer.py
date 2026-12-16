"""Exclude sensitive paths and redact common secrets from outgoing text."""

import re
from pathlib import PurePosixPath


PRIVATE_DIRS = {".aws", ".gnupg", ".kube", ".ssh", "credentials", "secrets"}
PRIVATE_NAMES = {".netrc", ".npmrc", ".pypirc", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"}
PRIVATE_SUFFIXES = {".key", ".pem", ".pfx", ".p12", ".kdbx"}
PRIVATE_FILE = re.compile(r"^(?:credentials?|secrets?|service[-_]?account)(?:[._-]|$)")

UNSAFE_TEXT = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|$)", re.DOTALL)
BEARER = re.compile(r"(?i)(\bbearer[ \t]+)[A-Za-z0-9._~+/=-]+")
URL_CREDENTIALS = re.compile(r"(?i)(\b[a-z][a-z0-9+.-]*://)[^\s/@]+:[^\s/@]+@")
ASSIGNMENT = re.compile(
    r"""(?ix) (\b[-\w]*(?:api[_-]?key|password|passwd|secret|token)[-\w]*['"]?[ \t]*[:=][ \t]*) """
    r"""(?: "(?:\\.|[^"\\\n])*" | '(?:\\.|[^'\\\n])*' | [^\s,;]+ )"""
)
KNOWN_TOKEN = re.compile(
    r"(?<![\w-])(?:sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9_]{12,}|"
    r"github_pat_[A-Za-z0-9_]{12,}|(?:AKIA|ASIA)[A-Z0-9]{16}|"
    r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)(?![\w-])"
)
EMAIL = re.compile(r"(?i)(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(
    r"(?<!\d)(?:(?:\+82[ -]?)?0?1[016789][ -]?\d{3,4}[ -]?\d{4}|"
    r"\+1[ -]\d{3}[ -]\d{3}[ -]\d{4})(?!\d)"
)


def sensitive_path(name: str) -> bool:
    path = PurePosixPath(name.casefold())
    return (
        path.name.startswith(".env")
        or path.name in PRIVATE_NAMES
        or path.suffix in PRIVATE_SUFFIXES
        or bool(PRIVATE_FILE.match(path.name))
        or any(directory in PRIVATE_DIRS for directory in path.parts[:-1])
    )


class Redactor:
    """Always remove credentials and email. Apply extra patterns in safe mode."""

    def __init__(self, key: str | None, safe_mode: bool) -> None:
        self._key = key
        self.safe_mode = safe_mode

    def clean(self, text: str) -> str:
        if self._key:
            text = text.replace(self._key, "[REDACTED:key]")
        text = UNSAFE_TEXT.sub("�", text.replace("\r\n", "\n"))
        text = PRIVATE_KEY.sub("[REDACTED:private-key]", text)
        text = BEARER.sub(r"\1[REDACTED:token]", text)
        text = URL_CREDENTIALS.sub(r"\1[REDACTED:credentials]@", text)
        text = ASSIGNMENT.sub(r"\1[REDACTED:secret]", text)
        text = KNOWN_TOKEN.sub("[REDACTED:token]", text)
        text = EMAIL.sub("[REDACTED:email]", text)
        if self.safe_mode:
            text = PHONE.sub("[REDACTED:phone]", text)
        return text
