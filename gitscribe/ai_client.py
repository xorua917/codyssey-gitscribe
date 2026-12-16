"""Bounded, non-streaming Chat Completions over the Codyssey HTTPS gateway."""

import http.client
import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .errors import GitscribeError


ENDPOINT = "https://copa.codyssey.kr/v1/chat/completions"
DEFAULT_MODEL = "gpt-5.4-mini"
DEFAULT_MAX_TOKENS = 900
MAX_REQUEST_BYTES = 100_000
MAX_RESPONSE_BYTES = 256_000
HTTP_TIMEOUT = 25
TOKEN_PARAMETERS = {"max_tokens", "max_completion_tokens"}


@dataclass(frozen=True)
class Completion:
    content: str
    total_tokens: int | None


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Keep the Bearer token on the configured endpoint."""
        return None


def request_payload(
    model: str, messages: list[dict[str, str]], temperature: float | None, max_tokens: int | None,
) -> dict:
    payload = {"model": model, "messages": messages}
    if temperature is not None:
        payload["temperature"] = temperature
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    return payload


def encode_request(payload: dict) -> bytes:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > MAX_REQUEST_BYTES:
        raise GitscribeError("요청 크기가 한도를 넘었습니다. -max-files 또는 -max-lines를 낮춰 다시 실행하세요.")
    return body


class CodysseyClient:
    def __init__(self, key: str) -> None:
        self._key = key
        self._opener = build_opener(NoRedirects())
        self.attempts = 0
        self.adjustment: str | None = None

    def complete(self, payload: dict) -> Completion:
        current = payload.copy()
        while self.attempts < 2:
            request = Request(
                ENDPOINT, data=encode_request(current), method="POST",
                headers={"Authorization": f"Bearer {self._key}", "Content-Type": "application/json",
                         "Accept": "application/json"},
            )
            self.attempts += 1
            try:
                with self._opener.open(request, timeout=HTTP_TIMEOUT) as response:
                    raw = response.read(MAX_RESPONSE_BYTES + 1)
            except HTTPError as error:
                with error:
                    details = error_details(error) if error.code in (400, 404, 422) else {}
                if self.attempts == 1 and error.code in (400, 422):
                    self.adjustment = adjust_parameter(current, details)
                    if self.adjustment:
                        continue
                raise GitscribeError(http_message(error.code, details)) from None
            except TimeoutError:
                raise GitscribeError("AI API 응답 시간이 초과됐습니다. 연결 상태를 확인하고 다시 실행하세요.") from None
            except URLError as error:
                if isinstance(error.reason, TimeoutError):
                    raise GitscribeError("AI API 응답 시간이 초과됐습니다. 연결 상태를 확인하세요.") from None
                raise GitscribeError("AI API 네트워크 연결에 실패했습니다. 인터넷과 게이트웨이 주소를 확인하세요.") from None
            except (OSError, http.client.HTTPException):
                raise GitscribeError("AI API 응답을 끝까지 읽지 못했습니다. 연결 상태를 확인하세요.") from None
            return parse_response(raw)
        raise GitscribeError("API 호출 한도에 도달했습니다.")


def error_details(error: HTTPError) -> dict:
    """Read only enough to classify a provider error. Never echo its body."""
    try:
        data = json.loads(error.read(16_384))
    except (ValueError, OSError, http.client.HTTPException, RecursionError):
        return {}
    details = data.get("error") if isinstance(data, dict) else None
    return details if isinstance(details, dict) else {}


def adjust_parameter(payload: dict, details: dict) -> str | None:
    parameter = details.get("param")
    code = details.get("code")
    message = details.get("message")
    message = message.lower() if isinstance(message, str) else ""
    unsupported = code in ("unsupported_parameter", "unsupported_value", "unknown_parameter") or any(
        phrase in message for phrase in ("not supported", "does not support", "unsupported", "unrecognized")
    )
    if not isinstance(parameter, str):
        parameter = next((name for name in ("temperature", "max_completion_tokens", "max_tokens")
                          if name in payload and name in message), "")
    if not unsupported or parameter not in payload:
        return None
    if parameter == "temperature":
        del payload[parameter]
        return "모델이 temperature를 거부해 모델 기본값으로 한 번 다시 요청했습니다."
    if parameter in TOKEN_PARAMETERS:
        alternate = "max_completion_tokens" if parameter == "max_tokens" else "max_tokens"
        payload[alternate] = payload.pop(parameter)
        return f"모델이 {parameter}를 거부해 {alternate}로 한 번 다시 요청했습니다."
    return None


def http_message(status: int, details: dict) -> str:
    if status in (401, 403):
        return f"AI API 인증 또는 권한 오류 (HTTP {status}). AI_API_KEY와 모델 접근 권한을 확인하세요."
    if details.get("code") in ("model_not_found", "invalid_model") or details.get("param") == "model":
        return f"AI API가 지정한 모델을 찾지 못했습니다 (HTTP {status}). -model 값을 확인하세요."
    if status in (400, 422):
        return f"AI API가 요청 옵션을 거부했습니다 (HTTP {status}). 모델 ID나 -temperature/-max-tokens 설정을 확인하세요."
    if status == 404:
        return "AI API 주소 또는 모델을 찾을 수 없습니다 (HTTP 404). -model 값과 게이트웨이 상태를 확인하세요."
    if status == 429:
        return "AI API 요청 한도에 도달했습니다 (HTTP 429). 사용량과 요청 제한을 확인하세요."
    if 500 <= status < 600:
        return f"AI API 서버 오류 (HTTP {status}). 잠시 뒤 다시 실행하세요."
    if 300 <= status < 400:
        return f"AI API가 주소 이동을 응답했습니다 (HTTP {status}). 코디세이 게이트웨이 주소를 확인하세요."
    return f"AI API 요청이 실패했습니다 (HTTP {status})."


def parse_response(raw: bytes) -> Completion:
    if len(raw) > MAX_RESPONSE_BYTES:
        raise GitscribeError("AI API 응답 크기가 한도를 넘었습니다.")
    try:
        body = json.loads(raw)
        choice = body["choices"][0]
        message = choice["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError, RecursionError):
        raise GitscribeError("AI API 응답이 정상 Chat Completions JSON 형식이 아닙니다.") from None
    if choice.get("finish_reason") == "length":
        raise GitscribeError("AI 답변이 토큰 한도에서 끊겼습니다. -max-tokens 값을 높여 다시 실행하세요.")
    if not isinstance(message, str) or not message.strip():
        raise GitscribeError("AI API가 비어 있거나 읽을 수 없는 초안을 반환했습니다.")
    usage = body.get("usage")
    tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
    return Completion(message, tokens if type(tokens) is int and tokens >= 0 else None)
