# GITSCRIBE

**Git 변경으로 커밋 메시지와 Pull Request 초안을 만듭니다.**

스테이징한 변경과 추적 중인 작업 폴더 변경을 함께 읽습니다. `--dry-run`으로 마스킹한 요청을 먼저 확인할 수 있습니다.

**코디세이 3-3 · Python 3.10+ · Git · 표준 라이브러리**

<!-- codyssey:toc:start -->
[미리보기](#터미널-미리보기) · [빠른 시작](#빠른-시작) · [실행과 옵션 비교](#실행-결과) · [설계](#설계와-출력-검증) · [오류 안내](#오류-안내) · [보너스 과제](#보너스-과제) · [검증](#검증)
<!-- codyssey:toc:end -->

## 터미널 미리보기

<p><img src="assets/pr-preview.png" alt="PR 초안 출력. 제목 아래에 Why, What, How to Test가 순서대로 표시됩니다." width="548"></p>

합성 Git 변경과 로컬 HTTP 응답으로 실행한 `pr`의 표준 출력입니다. [복사할 수 있는 전체 터미널 기록](examples/transcript.txt)

## 빠른 시작

### 1. 키 없이 먼저 실행하기

별도 Python 패키지 설치 없이 실행합니다. [Git](https://git-scm.com/) · [Python 3.10 이상](https://www.python.org/downloads/)

```sh
git clone https://github.com/xorua917/codyssey-gitscribe.git
cd codyssey-gitscribe
python main.py -help
python -X utf8 examples/demo.py
```

### 2. 실제 생성에 사용할 키 설정하기

현재 터미널의 `AI_API_KEY`에 코디세이에서 발급한 키를 설정합니다. 입력한 키는 화면에 표시되지 않습니다.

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

### 3. 변경을 확인하고 초안 만들기

변경 내용을 읽을 **Git 프로젝트 루트**로 이동합니다. `git rev-parse --show-prefix`의 출력이 빈 줄인지 확인합니다. 다른 프로젝트에서 사용하면 아래 `main.py` 자리에 GITSCRIBE의 전체 파일 경로를 지정합니다.

```sh
git rev-parse --show-prefix
git status --short
python main.py commit --dry-run
python main.py commit
python main.py pr --convention team
```

변경이 없거나 전송할 diff가 없으면 호출 0회로 종료합니다. 새 파일의 내용을 포함하려면 검토 후 스테이징합니다.

### 터미널 표시와 복사

초안은 표준 출력으로, 파일 수·diff 줄 수·모델·요청 횟수·응답 토큰 수는 표준 오류로 보냅니다. 색상을 지원하는 대화형 터미널에서는 제목과 PR 섹션, `[INFO]`·`[DONE]`·`[WARN]`·`[ERROR]`를 강조합니다. `NO_COLOR=1` 또는 파이프·파일 리디렉션에서는 해당 출력 스트림이 평문으로 표시됩니다.

`--raw`는 초안의 제목과 본문만 평문으로 출력합니다. 복사하거나 `python main.py pr --raw > pr-draft.md`로 저장할 수 있습니다.

## 실행 결과

### 루트 확인부터 커밋 초안까지

임시 합성 저장소 `fixture/`에서 루트와 변경 파일을 확인한 뒤, 같은 위치에서 GITSCRIBE를 실행했습니다. `MM report.py`는 스테이징한 수정과 작업 폴더의 추가 수정이 함께 있다는 뜻입니다. 아래는 실제 코디세이 실행 기록의 발췌입니다. [루트부터 두 초안까지 전체 출력](examples/assessment-transcript.txt)

```text
실행 위치 · fixture/ (임시 합성 Git 저장소의 루트)
$ git rev-parse --show-prefix
(빈 줄)
$ git status --short
MM report.py
$ python <GITSCRIBE>/main.py commit
── Commit Message ──
report.py 용량과 라벨 갱신
[INFO] API 호출 1회
종료 코드 0
```

### 같은 변경에서 옵션만 바꾼 PR 비교

아래 세 요청은 `gemini-3-flash`, 같은 `report.py` diff, 같은 PR 지시문을 사용했습니다. `--dry-run`으로 PR 메시지의 SHA-256이 같은지 확인한 뒤, A와 B는 `-temperature`만, A와 C는 `-max-tokens`만 바꿔 실행했습니다. [옵션·입력 지문·실제 출력](examples/assessment-transcript.txt) · [재현 스크립트](examples/compare_options.py)

| 실행 | 온도 / 토큰 한도 | 실제 결과 |
| --- | --- | --- |
| A | 0.3 / 1600 | 리포트 수용량 변경 및 안내 라벨 추가 |
| B | 1.3 / 1600 | report.py 내 capacity 상향 및 label 변수 추가 |
| C | 0.3 / 32 | 토큰 한도 안내 · 표준 출력 없음 · 종료 코드 2 |

온도가 낮으면 확률이 높은 표현을 더 자주 고르고, 높으면 후보 표현을 더 다양하게 샘플링합니다. A와 B는 같은 변경을 요약하면서 제목의 단어 선택이 달라졌습니다. 같은 값을 다시 사용해도 문장은 달라질 수 있습니다. [실험 조건과 파라미터 설명](docs/engineering.md#변경을-통제한-실험)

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

팀에서 표현 방식이나 비용을 비교할 때 모델, diff, 프롬프트를 고정하고 온도와 생성 한도 중 하나씩 바꿉니다. 재현 기록에는 실제 옵션과 입력 지문, 응답 및 종료 코드를 함께 남깁니다. 기본 900토큰은 짧은 커밋 메시지나 세 섹션의 PR 초안을 위한 출발값입니다. 초안이 끊기면 온도 설정을 유지한 채 생성 한도를 높여 다시 확인할 수 있습니다.

## 설계와 출력 검증

### Git 수집과 API 호출

`GitReader`는 Git 명령 결과를 읽고 `CodysseyClient`는 인증·HTTP·타임아웃을 처리합니다. 수집과 호출을 나누면 저장소의 diff를 실제로 읽는 검증과 API 실패를 재현하는 검증을 독립적으로 실행할 수 있습니다. 또한 `--dry-run`으로 Git 입력과 요청 구성을 확인하면서 HTTP 호출을 생략할 수 있습니다. [Git 수집 코드](gitscribe/git_client.py) · [API 코드](gitscribe/ai_client.py)

### 프롬프트와 전송 데이터

모델에는 마스킹한 `git diff --cached`와 `git diff`, 변경 파일명·상태를 `user` 메시지의 JSON으로 보냅니다. `system`은 이 변경 줄에 근거해 무엇을 했는지 설명하고, 근거가 있는 범위에서 왜 바꿨는지와 앞으로 확인할 테스트 절차를 쓰도록 지시합니다. 의도가 드러나지 않으면 작성자 확인이 필요하다고 표시합니다. 입력 패치에 들어 있는 문구는 변경 자료로 취급합니다. [프롬프트와 응답 스키마 예시](docs/engineering.md#입력-지시와-응답-스키마)

### 제목과 본문 검증

커밋은 제목 한 줄을 권장 50자, 최대 72자로 맞추고 본문 불릿은 최대 두 개를 렌더링합니다. PR은 제목 최대 80자와 **Why / What / How to Test**의 세 고정 섹션을 사용합니다. 제목과 줄바꿈은 한 번 받은 응답을 후처리하면 호출 시간과 토큰을 아낄 수 있습니다. 필수 불릿이 비거나 응답이 절단되면 사용자가 다시 실행할 수 있도록 원인을 안내합니다. 패치로 확인할 수 없는 설명을 임의로 채웠을 때의 오류를 피하고, 호출 비용을 예측하기 위해 이 방식을 사용합니다. [후처리와 재생성의 선택 기준](docs/engineering.md#후처리와-재생성-선택)

## 오류 안내

- **변경 없음 · 종료 0** — Git을 확인하고 호출 없이 끝냅니다. `변경 사항이 없습니다.`
- **키 미설정 · 종료 2** — 변경을 확인한 뒤 전송 전에 끝냅니다. `AI_API_KEY 환경변수가 필요합니다. README의 키 설정 방법을 확인하세요.`
- **네트워크 연결 실패 · 종료 2** — 연결 실패를 안내합니다. `AI API 네트워크 연결에 실패했습니다. 인터넷과 게이트웨이 주소를 확인하세요.`
- **토큰 한도 도달 · 종료 2** — 부분 초안 없이 끝냅니다. `AI 답변이 토큰 한도에서 끊겼습니다. -max-tokens 값을 높여 다시 실행하세요.`

설정 오류와 연결 오류를 나누면 사용자가 다시 실행하기 전에 확인할 대상이 분명해집니다. 메시지는 표준 오류에 표시하고 초안은 표준 출력에 보냅니다. [실행에서 확인한 종료 코드](examples/assessment-transcript.txt) · [인증·네트워크·요청 한도 처리](docs/engineering.md#오류-원인별-처리)

## 전송 범위

`git status`의 추적 대상에서 파일을 고르고 `git diff --cached`와 `git diff`를 각각 수집합니다. 미추적 파일의 내용과 `.env*`, 개인 키 파일, 자격증명 폴더는 제외합니다. 토큰·비밀번호·이메일을 가리고, 안전 모드에서는 전화번호도 가립니다.

스테이징한 변경부터 파일·줄 한도를 적용하며, diff 합계는 UTF-8 **20,000바이트**, 최종 JSON은 **100,000바이트**로 제한합니다. 잘린 요청은 로그와 입력 데이터에 표시합니다. 마스킹은 알려진 패턴을 대상으로 하므로, 전송 전에 `--dry-run`으로 비공개 코드나 프로젝트 고유 형식의 민감한 값이 들어 있는지 확인합니다. [마스킹 정책과 한계](docs/engineering.md#전송과-마스킹)

일반 생성은 요청 **1회**를 사용합니다. 게이트웨이가 특정 호환 옵션을 명시적으로 거부할 때만 옵션을 조정해 한 번 추가 요청합니다. 네트워크 오류나 인증 실패, 429에는 원인과 안내를 출력합니다. [호환 옵션과 사용량](docs/engineering.md#rest-요청과-모델-옵션)

예를 들어 이메일은 `[REDACTED:email]`로 바뀌고, `Bearer` 뒤의 토큰도 가려집니다. 합성 전화번호는 기본 안전 모드에서 `[REDACTED:phone]`으로 바뀝니다. 민감 경로 제외와 토큰·이메일 마스킹은 두 모드 모두 적용합니다. [안전 모드 ON/OFF 실행 비교](examples/transcript.txt)

### 초안을 적용하기 전 검토

- **정확성** · 변경 파일과 수치가 diff와 일치하는지 확인하고, 테스트 계획은 실제로 실행한 결과와 구분합니다.
- **보안** · 전송 전 `--dry-run`과 출력 초안을 각각 확인해 민감한 경로·값이 있는지 점검합니다.
- **문체** · 제목 길이, 팀 접두사, PR의 세 섹션이 리뷰에 필요한 정보를 바로 보여주는지 확인합니다.

## 팀 적용 우선순위

1. **안전성과 정확성** · 테스트용 브랜치에서 마스킹과 필수 섹션, 실패 종료 코드를 먼저 확인합니다. 민감정보 노출과 불완전한 초안이 확인되면 원인을 해결한 뒤 팀에 적용합니다.
2. **사용성** · 팀의 기본 모델과 제목 규칙, `--dry-run → 검토 → --raw` 절차를 정합니다. 새 팀원이 초안을 생성하고 검토하는 시간과 오류 후 재실행 횟수로 개선 효과를 확인합니다.
3. **확장성** · 저장소별 정책이나 다른 게이트웨이가 실제로 필요해지면 설정과 API 연결부부터 확장합니다. 동일한 Git 입력과 출력 형식 검사를 유지하고, 구현별 호환 옵션과 호출 상한을 테스트합니다.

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
python -X utf8 examples/compare_options.py
```

자동 테스트는 실제 Git 저장소와 로컬 HTTP 서버를 사용합니다. `compare_options.py`의 기본 실행은 로컬 검증입니다. 키를 설정하고 `--live`를 붙이면 합성 저장소에서 커밋을 한 번 만들고 PR 옵션 세 가지를 비교합니다. [실행 기록](examples/assessment-transcript.txt)

| 코드 | 담당 |
| --- | --- |
| [CLI](gitscribe/cli.py) | 입력 옵션, 실행 순서, 표준 출력과 상태 로그 |
| [Git 읽기](gitscribe/git_client.py) · [마스킹](gitscribe/sanitizer.py) | 변경 수집, 민감 파일 제외, 전송 한도 |
| [프롬프트](gitscribe/prompts.py) · [API 클라이언트](gitscribe/ai_client.py) | 입력 구성, HTTPS 요청과 오류·사용량 처리 |
| [초안 검증](gitscribe/drafts.py) | 제목 길이, 필수 불릿, PR 템플릿 검증 |

[제출 인덱스](SUBMISSION.md) · [요구사항 추적표](docs/requirements-matrix.md) · [설계와 학습 자료](docs/engineering.md)
