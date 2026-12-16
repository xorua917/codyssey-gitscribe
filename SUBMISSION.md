# 코디세이 3-3 제출 인덱스

**GITSCRIBE · 내가 고친 코드 설명을 AI가 대신 써주는 도우미 만들기**

- 제출 브랜치는 `main`입니다. [GitHub 저장소](https://github.com/xorua917/codyssey-gitscribe) · [커밋 이력](https://github.com/xorua917/codyssey-gitscribe/commits/main/)
- 설치, 키 설정, 커밋·PR 실행 명령과 출력 예시를 README에 정리했습니다. [실행 가이드](README.md)
- 공식 미션 요구사항의 구현 위치와 검증 범위를 연결했습니다. [요구사항 추적표](docs/requirements-matrix.md)
- Python 3.10.11과 3.12.14에서 같은 자동 테스트를 실행했습니다. 사용 예시는 합성 Git 저장소와 로컬 HTTP 응답으로 재현할 수 있습니다. [실행 기록](examples/transcript.txt) · [설계 설명](docs/engineering.md)
- 컨벤션 전후, 안전 모드 ON/OFF 비교와 이전 프로젝트의 로컬 변경을 정리했습니다. [보너스 근거](docs/bonus.md)

코디세이 API에서 합성 Git 변경을 사용해 `commit`과 `pr`이 각각 한 번의 요청으로 성공하는 것을 확인했습니다. `python -X utf8 examples/demo.py --live`로 같은 검증을 실행할 수 있습니다. [실제 응답과 호출 기록](examples/live-transcript.txt)

사전평가 보완 기록에는 Git 루트 확인부터 커밋·PR 초안까지의 실행, 같은 입력에서 `-temperature`와 `-max-tokens`를 각각 바꾼 결과, 키 누락과 토큰 한도의 종료 코드가 포함됩니다. [보완 실행 기록](examples/assessment-transcript.txt) · [재현 스크립트](examples/compare_options.py)
