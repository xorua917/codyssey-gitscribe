# GITSCRIBE

**내가 고친 코드 설명을 AI가 대신 써주는 도우미**

스테이징한 변경과 아직 스테이징하지 않은 변경을 읽고, 검토할 커밋 메시지와 PR 초안을 만듭니다. 전송 전에 민감한 값을 마스킹하며, `--dry-run`으로 모델에 전달할 내용을 로컬에서 확인할 수 있습니다.

**코디세이 3-3 · Python 3.10+ · Git · 표준 라이브러리**

<!-- codyssey:toc:start -->
[빠른 시작](#빠른-시작) · [실행 결과](#실행-결과) · [옵션](#옵션) · [전송 범위](#전송-범위) · [보너스 과제](#보너스-과제) · [검증](#검증)
<!-- codyssey:toc:end -->

## 빠른 시작

1. [Git](https://git-scm.com/)과 [Python 3.10 이상](https://www.python.org/downloads/)을 준비합니다. 별도 Python 패키지 설치 없이 소스에서 실행합니다.

   ```sh
   git clone https://github.com/xorua917/codyssey-gitscribe.git
   cd codyssey-gitscribe
   python main.py -help
   python examples/demo.py
   ```

2. 실제 생성에는 코디세이에서 발급한 키를 `AI_API_KEY` 환경변수에 설정합니다. 키 입력을 숨기는 아래 명령을 사용합니다.

   **PowerShell 7**

   ```powershell
   $env:AI_API_KEY = Read-Host -MaskInput 'Codyssey API key'
   ```

   **Bash**

   ```bash
   read -r -s -p 'Codyssey API key: ' AI_API_KEY
   export AI_API_KEY
   printf '\n'
   ```

3. 변경이 있는 **Git 프로젝트 루트**에서 실행합니다. 다른 프로젝트에서는 `main.py` 자리에 GITSCRIBE의 경로를 지정합니다.

   ```sh
   python main.py commit --dry-run
   python main.py commit
   python main.py pr --convention team
   ```

변경이 없거나 전송할 diff가 없으면 호출 0회로 종료합니다. 새 파일의 내용을 포함하려면 검토 후 스테이징합니다. 생성한 문구는 변경 내용과 테스트 방법을 대조해 사용합니다.

## 실행 결과

코디세이 API에서 `gpt-5.4-mini`로 합성 Git 변경을 처리했습니다. 두 명령은 각각 한 번의 요청으로 종료 코드 0을 반환했습니다. [코디세이 실연동 기록](examples/live-transcript.txt)

| 명령 | API 호출 | 응답의 토큰 사용량 |
| --- | ---: | ---: |
| `commit` | 1회 | 444 |
| `pr` | 1회 | 550 |

### 오프라인 실행 예시

아래는 합성 Git 저장소와 로컬 HTTP 응답으로 재현한 초안입니다. [로컬 테스트 터미널 기록](examples/transcript.txt)

```text
── Commit Message ──
회차 정원과 좌석 안내를 갱신

- 정원을 6석에서 8석으로 변경
- 좌석 안내 문구를 덧붙임
```

```text
── PR Title ──
회차 정원과 좌석 안내를 갱신

── PR Body ──
## Why
- 변경된 운영 정원과 안내 문구를 반영합니다.

## What
- report.py에서 정원을 8석으로 올리고 좌석 확인 안내를 추가합니다.

## How to Test
- report.py에서 capacity = 8과 좌석 안내 문구를 확인합니다.
```

초안은 표준 출력으로, 파일 수·diff 줄 수·모델·요청 횟수·응답의 토큰 사용량은 표준 오류로 보냅니다. `--raw`는 제목과 본문을 바로 복사하거나 파일로 내보낼 때 사용합니다.

## 옵션

`commit` 또는 `pr` 뒤에 옵션을 넣습니다. 단일 하이픈 옵션에는 이중 하이픈 별칭도 있습니다.

| 옵션 | 기본 동작 |
| --- | --- |
| `-model ID` | `gpt-5.4-mini` 모델을 요청합니다. |
| `-temperature 0–2\|auto` | `auto`에서 모델 기본값을 사용합니다. 숫자가 낮을수록 표현의 변동이 줄어드는 경향이 있습니다. |
| `-max-tokens N\|auto` | 기본 900, 조정 범위 1~4,096입니다. `auto`는 모델 기본 한도를 사용합니다. |
| `-safe-mode` · `--no-safe-mode` | 기본 ON에서 전화번호도 마스킹합니다. OFF에서도 키·이메일 보호와 전송 한도를 적용합니다. |
| `-max-files N` · `-max-lines N` | 기본 파일 10개와 diff 200줄입니다. 각각 30개, 600줄까지 지정할 수 있습니다. |
| `--convention plain\|team` | 기본 `plain`은 동작 중심 제목입니다. `team`은 `docs(bookings): …` 같은 Conventional Commits 규칙을 적용합니다. |
| `--dry-run` · `--raw` | 요청 JSON을 로컬에서 확인하거나 초안 본문만 출력합니다. |
| `-help` | 전체 명령 또는 선택한 명령의 사용법을 표시합니다. |

## 전송 범위

`git status`의 추적 대상에서 파일을 고르고 `git diff --cached`와 `git diff`를 각각 수집합니다. 미추적 파일의 내용과 `.env*`, 개인 키 파일, 자격증명 폴더는 제외합니다. 토큰·비밀번호·이메일을 가리고, 안전 모드에서는 전화번호도 가립니다.

스테이징한 변경부터 파일·줄 한도를 적용하며, diff 합계는 UTF-8 **20,000바이트**, 최종 JSON은 **100,000바이트**로 제한합니다. 잘린 요청은 로그와 입력 데이터에 표시합니다. 마스킹은 알려진 패턴을 대상으로 하므로, 전송 전에 `--dry-run`으로 비공개 코드나 프로젝트 고유 형식의 민감한 값이 들어 있는지 확인합니다. [마스킹 정책과 한계](docs/engineering.md#전송과-마스킹)

일반 생성은 요청 **1회**를 사용합니다. 게이트웨이가 특정 호환 옵션을 명시적으로 거부할 때만 옵션을 조정해 한 번 추가 요청합니다. 네트워크 오류나 인증 실패, 429에는 원인과 안내를 출력합니다. [호환 옵션과 사용량](docs/engineering.md#rest-요청과-모델-옵션)

## 보너스 과제

<!-- codyssey:bonus:start -->
| 보너스 과제 | 구현 결과 | 확인 |
| --- | --- | --- |
| `G-001` 이전 프로젝트 실제 PR | 공방 예약 장부의 좌석 도표 확인 절차를 별도 브랜치에서 준비 | PARTIAL · [변경 검증과 PR 대기](docs/bonus.md#공방-예약-장부-적용) |
| `G-002` 컨벤션 커스터마이징 | 커밋 이력을 바탕으로 `plain`과 `team` 규칙 제공 | VERIFIED · [실행 비교](docs/bonus.md#컨벤션-비교) |
| `G-003` 안전 모드 | 기본 마스킹, 확장 규칙, 파일·줄·바이트 한도 설정 | VERIFIED · [ON/OFF 비교](docs/bonus.md#안전-모드-비교) |
<!-- codyssey:bonus:end -->

## 검증

```sh
python -X utf8 -m unittest discover -s tests -v
python -X utf8 examples/demo.py
```

자동 테스트는 실제 Git 저장소와 로컬 HTTP 서버를 사용합니다. 코디세이 실연동을 다시 확인하려면 키를 설정한 뒤 `python -X utf8 examples/demo.py --live`로 합성 변경에 대해 두 명령을 실행합니다.

| 코드 | 담당 |
| --- | --- |
| [CLI](gitscribe/cli.py) | 입력 옵션, 실행 순서, 표준 출력과 상태 로그 |
| [Git 읽기](gitscribe/git_client.py) · [마스킹](gitscribe/sanitizer.py) | 변경 수집, 민감 파일 제외, 전송 한도 |
| [프롬프트](gitscribe/prompts.py) · [API 클라이언트](gitscribe/ai_client.py) | 입력 구성, HTTPS 요청과 오류·사용량 처리 |
| [초안 검증](gitscribe/drafts.py) | 제목 길이, 필수 불릿, PR 템플릿 검증 |

[제출 인덱스](SUBMISSION.md) · [요구사항 추적표](docs/requirements-matrix.md) · [설계와 학습 자료](docs/engineering.md)
