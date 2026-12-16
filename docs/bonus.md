# 보너스 과제

## 공방 예약 장부 적용

이전 미션인 공방 예약 장부에서 Q06 잔여 좌석 도표의 값을 SQL 실행 결과와 대조하는 방법을 README에 추가했습니다. 별도 로컬 브랜치 `docs/reproduce-seat-availability`에서 준비했습니다. 기준은 공개 `main`의 `876ce0b`입니다. [기준 저장소](https://github.com/xorua917/codyssey-workshop-bookings/tree/876ce0b) · [README 변경 패치](../examples/workshop-bookings.patch)

`python -X utf8 run_lab.py queries`에서 `201|2|3|3`, `211|0|0|8`, `212|0|0|12`를 확인했습니다. 공방 저장소의 기존 테스트 12개가 통과했습니다. 검토용 문안에는 실측값과 검사 절차를 적었습니다. 이 브랜치에서 실제 AI 초안을 만들고 공개 PR 링크와 최종 문안 비교를 기록하는 단계가 남았습니다. [검토용 문안](../examples/workshop-pr-outline.md)

## 컨벤션 비교

공방 장부의 `Visualize seat availability and refine the workshop documentation` 및 `Explain workshop query choices and referential integrity`는 동작을 먼저 쓰고 바뀐 문서나 제약을 명시합니다. 이 이력을 바탕으로 `team`에서는 제목에 변경 유형을 추가하고, 본문에서 바뀐 산출물과 확인할 동작을 구체적으로 적는 규칙을 정의했습니다. [공개 커밋 이력](https://github.com/xorua917/codyssey-workshop-bookings/commits/main/)

| 규칙 | 제목 형식 | 같은 로컬 응답의 실행 결과 |
| --- | --- | --- |
| `--convention plain` | 동작과 변경 대상을 짧게 표현 | 회차 정원과 좌석 안내를 갱신 |
| `--convention team` | `type(scope): 제목`. 모델의 접두사가 없거나 형식에 맞지 않으면 `chore:` 적용 | chore: 회차 정원과 좌석 안내를 갱신 |

두 모드에서 PR의 **Why**, **What**, **How to Test** 헤더를 유지합니다. 팀 규칙의 접두사를 적용한 예는 `docs(bookings): 좌석 도표 수치 확인 절차 추가`입니다. [실행 출력](../examples/transcript.txt) · [프롬프트 규칙](../gitscribe/prompts.py)

## 안전 모드 비교

기본값은 파일 10개, diff 200줄·20,000바이트입니다. 파일과 줄은 `-max-files`, `-max-lines`로 조정할 수 있습니다. 합성 이메일과 전화번호로 두 모드의 요청을 미리 봤습니다.

| 합성 입력 | `-safe-mode --dry-run` | `--no-safe-mode --dry-run` |
| --- | --- | --- |
| 이메일 | `[REDACTED:email]` | `[REDACTED:email]` |
| 전화번호 | `[REDACTED:phone]` | 입력한 합성 전화번호 |
| HTTP 요청 | 0회 | 0회 |

키, 토큰, 비밀번호와 이메일 마스킹, 민감 파일 제외와 전송 한도는 두 모드에 적용합니다. [실행 출력](../examples/transcript.txt) · [마스킹과 파일 정책](engineering.md#전송과-마스킹)
