# 미션 요구사항 추적표

코디세이 3-3 안내문을 기준으로 정리했습니다. 로컬 HTTP 테스트는 합성 Git 데이터를 이용합니다.

| ID | 공식 요구사항 | 구현·증빙 | 상태 |
| --- | --- | --- | --- |
| R-001 | Git 프로젝트 루트에서 실행 | [Git 리더](../gitscribe/git_client.py) · Git 루트 밖·Git 부재 테스트 | 로컬 확인 |
| R-002 | status의 파일 목록, diff의 변경 내용 | [Git 리더](../gitscribe/git_client.py) · 인덱스와 작업 폴더 통합 테스트 | 로컬 확인 |
| R-003 | 변경 없음 안내와 종료 | [CLI](../gitscribe/cli.py) · 호출 0회 단언 | 로컬 확인 |
| R-004 | 환경변수 기반 키 관리 | [환경변수 예시](../.env.example) · [마스킹](../gitscribe/sanitizer.py) · 실제 전송 본문 검사 | 로컬 확인 |
| R-005 | 실제 AI API로 두 초안 생성 | [API 클라이언트](../gitscribe/ai_client.py) · [실연동 기록](../examples/live-transcript.txt) | 코디세이 API에서 두 명령 확인 |
| R-006 | 인증·네트워크 오류 안내 | [HTTP 오류 처리](../gitscribe/ai_client.py) · 401·403·429·503·타임아웃 테스트 | 로컬 확인 |
| R-007 | 모델·온도·생성 한도 옵션 | [CLI](../gitscribe/cli.py) · [호환 처리](../gitscribe/ai_client.py) | 로컬 확인 |
| R-008 | 커밋 제목과 변경 요약 출력 | [커밋 실행 출력](../examples/transcript.txt) · 본문 불릿 경계 테스트 | 로컬 확인 |
| R-009 | PR 제목과 Why/What/How to Test | [PR 실행 출력](../examples/transcript.txt) · 빈 섹션 거부 테스트 | 로컬 확인 |
| R-010 | 제목 길이·형식과 구획 | [길이·출력 검증](../tests/test_drafts_and_safety.py) | 로컬 확인 |
| R-011 | 전체 결과물 GitHub 반영 | [제출 브랜치](https://github.com/xorua917/codyssey-gitscribe/tree/main) | 원격 브랜치에서 확인 |
| R-012 | 설치·키·명령·실행 예시와 운영 안내 | [README](../README.md) · [전체 실행 기록](../examples/transcript.txt) | 문서 확인 |
| R-013 | Python 3.10 이상의 터미널 앱 | Python 3.10.11 및 3.12.14의 [자동 테스트](../tests) | 두 버전 확인 |
| R-015 | Git 읽기와 초안 출력의 실행 범위 | [Git 리더](../gitscribe/git_client.py) · 실행 전후 인덱스 및 작업 폴더 비교 | 로컬 확인 |
| R-016 | 민감정보 보호와 사용자의 검토 | [전송 규칙](engineering.md#전송과-마스킹) · [로컬 HTTP 전송 검사](../tests/test_cli.py) | 로컬 확인 |

권장 조건인 R-014는 요청 1회 정상 처리, 호환성 재시도 1회, 세 번째 요청을 만들지 않는 테스트로 확인했습니다. 보너스 3묶음의 구현과 근거는 별도 페이지에 있습니다. [보너스 과제](bonus.md)
