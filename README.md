# pilot

할 일 관리 CLI. 멀티 에이전트 협업 흐름(팀장 → 코드작성 → PR → 리뷰어 → 사용자 머지)을 시험하는 시범 저장소다.

- 계획: `multi/plans/cm-ollama-운영계획.md` 1단계
- main은 PR로만 바꾼다. 머지는 사용자만 한다.
- PR과 코멘트 맨 앞에 `[코드작성]` `[리뷰어]` 꼬리표를 붙인다.
- 비밀값(토큰, 비밀번호, 키)은 저장소에 넣지 않는다.

## 사용법

Python 3.8 이상, 표준 라이브러리만 쓴다. 할 일은 **실행한 위치**의 `todos.json` 에 저장된다(저장소에는 올리지 않음).

```
python todo.py add 우유 사기
python todo.py list
python todo.py list --all
python todo.py done 1
python todo.py delete 1
python todo.py edit 1 두유 사기
```

`list` 는 완료하지 않은 할 일만 보여 주고, 숨긴 완료 개수를 끝에 알려 준다. `list --all` 은 완료한 할 일까지 전부 보여 준다. 번호는 숨김과 상관없이 전체 목록 기준이라, 보이는 번호 그대로 `done`, `delete`, `edit` 에 쓸 수 있다.

`edit` 는 내용만 바꾸고 완료 상태는 그대로 둔다. 바꾸기 전과 후를 `수정했습니다: 1. 우유 사기 -> 두유 사기` 처럼 보여 준다.

`delete` 로 지우면 뒤의 항목 번호가 하나씩 앞으로 당겨진다. 지운 할 일은 되돌릴 수 없다.

## 테스트

저장소 최상위 폴더에서 실행한다.

```
python -m unittest discover -s tests -t . -v
```
