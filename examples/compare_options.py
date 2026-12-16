"""Check the CLI from one synthetic repository and optionally compare live API options."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "tests"))

from support import git, initialize, write


def invoke(root: Path, arguments: tuple[str, ...], key: str = "") -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "AI_API_KEY": key}
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(PROJECT / "main.py"), *arguments],
        cwd=root, env=env, capture_output=True, encoding="utf-8", timeout=65, check=False,
    )
    if key and (key in result.stdout or key in result.stderr):
        raise RuntimeError("인증정보 때문에 이 실행의 기록을 표시할 수 없습니다.")
    return result


def print_run(label: str, arguments: tuple[str, ...], result: subprocess.CompletedProcess[str]) -> None:
    print(f"\n[{label}]")
    print("$ python <GITSCRIBE>/main.py", *arguments)
    if result.stdout:
        print(result.stdout, end="")
    else:
        print("(표준 출력 없음)")
    print(result.stderr, end="")
    print(f"종료 코드 {result.returncode}")


def fingerprint(value: object) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def compare(root: Path, model: str, key: str) -> bool:
    base = ("pr", "-model", model)
    cases = [
        ("루트에서 커밋 생성", ("commit",), "── Commit Message ──", 0),
        ("A · 낮은 온도", (*base, "-temperature", "0.3", "-max-tokens", "1600"), "## How to Test", 0),
        ("B · 높은 온도", (*base, "-temperature", "1.3", "-max-tokens", "1600"), "## How to Test", 0),
        ("C · 작은 생성 한도", (*base, "-temperature", "0.3", "-max-tokens", "32"), "토큰 한도에서 끊겼습니다", 2),
    ]
    inputs, pr_prompts = set(), set()
    for label, arguments, _, _ in cases:
        preview = invoke(root, (*arguments, "--dry-run"))
        if preview.returncode != 0 or "API 호출 0회" not in preview.stderr:
            raise RuntimeError("요청 미리보기를 검증하지 못했습니다.")
        payload = json.loads(preview.stdout)
        inputs.add(fingerprint(payload["messages"][1]["content"]))
        if arguments[0] == "pr":
            pr_prompts.add(fingerprint(payload["messages"]))
        temperature = payload.get("temperature", "auto")
        cap = payload.get("max_tokens", "auto")
        print(f"{label} · 모델 {payload['model']} · temperature {temperature} · max_tokens {cap}")
    if len(inputs) != 1 or len(pr_prompts) != 1:
        raise RuntimeError("실험 중에 Git 입력 또는 PR 프롬프트가 바뀌었습니다.")
    print(f"공통 Git 입력 SHA-256 {next(iter(inputs))}")
    print(f"공통 PR 메시지 SHA-256 {next(iter(pr_prompts))}")

    if not key:
        print("검증 결과 · 네 가지 요청을 로컬에서 미리 봤습니다. 실제 API 호출 0회")
        return True

    for label, arguments, expected, exit_code in cases:
        result = invoke(root, arguments, key)
        print_run(label, arguments, result)
        if (
            result.returncode != exit_code
            or expected not in result.stdout + result.stderr
            or (exit_code and result.stdout)
            or "모델이 temperature를 거부" in result.stderr
        ):
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="합성 diff로 코디세이 API를 검사합니다")
    parser.add_argument("--model", default="gemini-3-flash", help="PR 옵션을 비교할 모델")
    options = parser.parse_args()
    key = os.environ.pop("AI_API_KEY", "").strip()
    if options.live and not key:
        parser.error("--live 실행에는 AI_API_KEY 환경변수가 필요합니다.")

    with TemporaryDirectory() as directory:
        root = Path(directory) / "fixture"
        root.mkdir()
        initialize(root)
        if Path(git(root, "rev-parse", "--show-toplevel").strip()).resolve() != root.resolve():
            raise RuntimeError("합성 저장소의 루트 위치를 확인할 수 없습니다.")
        print("실행 위치 · fixture/ (임시 합성 Git 저장소의 루트)")
        print("$ git rev-parse --show-prefix")
        prefix = git(root, "rev-parse", "--show-prefix").strip()
        print(prefix or "(빈 줄)")
        print("$ git status --short")
        print(git(root, "status", "--short").strip() or "(출력 없음)")
        clean = invoke(root, ("commit",))
        print_run("변경 없음", ("commit",), clean)

        write(root, "report.py", "capacity = 8\n")
        git(root, "add", "--", "report.py")
        write(root, "report.py", "capacity = 8\nlabel = '회차 안내'\n")
        print("\n$ git status --short")
        print(git(root, "status", "--short"), end="")
        no_key = invoke(root, ("pr",))
        print_run("변경은 있으나 키 미설정", ("pr",), no_key)
        if clean.returncode != 0 or no_key.returncode != 2 or any(
            "API 호출 0회" not in item.stderr for item in (clean, no_key)
        ):
            raise RuntimeError("API를 호출하지 않는 두 경로의 종료 규칙이 맞지 않습니다.")
        print("\n[동일한 변경에서 보낸 옵션]")
        return 0 if compare(root, options.model, key if options.live else "") else 1


if __name__ == "__main__":
    raise SystemExit(main())
