"""할 일 관리 CLI. 표준 라이브러리만 쓴다.

사용법:
    python todo.py add <내용> [--due YYYY-MM-DD]
    python todo.py list [--all] [--sort due] [--search <낱말>]
    python todo.py done <번호>
    python todo.py delete <번호>
    python todo.py edit <번호> [<새 내용>] [--due YYYY-MM-DD | --no-due]

할 일은 실행한 위치(현재 폴더)의 todos.json 에 저장한다.
"""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

DATA_FILE = "todos.json"


def data_path():
    """현재 작업 폴더의 저장 파일 경로."""
    return Path.cwd() / DATA_FILE


# \d 는 전각 숫자 같은 유니코드 숫자도 받으므로 ASCII 숫자만 쓴다.
_DUE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def parse_due(text):
    """YYYY-MM-DD 문자열을 date 로 바꾼다. 형식이 틀리거나 없는 날짜면 ValueError."""
    if not isinstance(text, str) or not _DUE_PATTERN.fullmatch(text):
        raise ValueError(f"마감일 형식이 올바르지 않습니다: {text} (YYYY-MM-DD)")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"없는 날짜입니다: {text}") from None


def load_todos(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} 형식이 올바르지 않습니다 (목록이어야 함).")
    for i, item in enumerate(data, start=1):
        if not isinstance(item, dict) or not isinstance(item.get("text"), str):
            raise ValueError(
                f"{path} 형식이 올바르지 않습니다 ({i}번 항목에 text 문자열이 없음)."
            )
        # done 이 없으면 미완료로 본다. 있으면 true/false 만 허용한다.
        if "done" in item and not isinstance(item["done"], bool):
            raise ValueError(
                f"{path} 형식이 올바르지 않습니다 ({i}번 항목의 done 은 true/false 여야 함)."
            )
        # due 는 없어도 된다. 있으면 올바른 YYYY-MM-DD 날짜 문자열이어야 한다.
        if "due" in item:
            try:
                parse_due(item["due"])
            except ValueError:
                raise ValueError(
                    f"{path} 형식이 올바르지 않습니다 ({i}번 항목의 due 는 YYYY-MM-DD 날짜여야 함)."
                ) from None
    return data


def save_todos(path, todos):
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(todos, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(path)


def _clean_text(text):
    """앞뒤 공백을 없앤 내용을 돌려준다. 비어 있으면 ValueError."""
    text = text.strip()
    if not text:
        raise ValueError("내용이 비어 있습니다.")
    return text


def add_todo(todos, text, due=None):
    """할 일을 추가하고 번호를 돌려준다. due 는 YYYY-MM-DD 문자열(선택)."""
    text = _clean_text(text)
    item = {"text": text, "done": False}
    if due is not None:
        parse_due(due)
        item["due"] = due
    todos.append(item)
    return len(todos)


def _check_number(todos, number):
    """list 에 보이는 번호(1부터)가 범위 안인지 확인한다."""
    if number < 1 or number > len(todos):
        raise ValueError(f"{number}번 할 일이 없습니다.")


def mark_done(todos, number):
    _check_number(todos, number)
    todos[number - 1]["done"] = True
    return todos[number - 1]


def delete_todo(todos, number):
    _check_number(todos, number)
    return todos.pop(number - 1)


def update_todo(todos, number, text=None, due=None, clear_due=False):
    """number 번 할 일의 내용과 마감일을 바꾼다. 완료 상태는 그대로 둔다.

    text 를 주면 내용을, due(YYYY-MM-DD) 를 주면 마감일을 바꾸고, clear_due 면 마감일을 지운다.
    실제로 바뀐 것만 {"text": (전, 후), "due": (전, 후)} 로 돌려준다. 마감일이 없으면 None 이다.
    결과가 지금과 같으면(같은 내용, 같은 마감일, 마감일 없는 항목에 clear_due) ValueError.
    검사 순서는 번호 → 바꿀 것이 있는지 → 내용 → 날짜 → 바뀌는 것이 있는지이다.
    모든 값을 먼저 검사한 뒤에 바꾸므로, 오류가 나면 아무것도 바뀌지 않는다.
    """
    _check_number(todos, number)
    if text is None and due is None and not clear_due:
        raise ValueError("바꿀 내용이나 마감일이 없습니다 (새 내용, --due YYYY-MM-DD, --no-due).")
    if due is not None and clear_due:
        raise ValueError("--due 와 --no-due 는 함께 쓸 수 없습니다.")
    if text is not None:
        text = _clean_text(text)
    if due is not None:
        parse_due(due)
    item = todos[number - 1]
    changes = {}
    if text is not None and text != item["text"]:
        changes["text"] = (item["text"], text)
    if due is not None or clear_due:
        new_due = None if clear_due else due
        if new_due != item.get("due"):
            changes["due"] = (item.get("due"), new_due)
    if not changes:
        raise ValueError("바뀌는 것이 없습니다.")
    if "text" in changes:
        item["text"] = text
    if "due" in changes:
        if clear_due:
            del item["due"]
        else:
            item["due"] = due
    return changes


def edit_todo(todos, number, text):
    """number 번 할 일의 내용을 바꾸고 (바꾸기 전, 바꾼 뒤) 내용을 돌려준다.

    완료 상태는 그대로 둔다.
    """
    return update_todo(todos, number, text=text)["text"]


def format_changes(number, item, changes):
    """update_todo 결과를 '수정했습니다: ...' 한 줄로 만든다."""
    if "text" in changes:
        old_text, new_text = changes["text"]
        line = f"수정했습니다: {number}. {old_text} -> {new_text}"
    else:
        line = f"수정했습니다: {number}. {item['text']}"
    if "due" in changes:
        old_due, new_due = changes["due"]
        line += f" (마감 {old_due or '없음'} -> {new_due or '없음'})"
    return line


def _due_key(item):
    """마감일 정렬 기준. 마감일이 없는 항목은 뒤로 간다.

    YYYY-MM-DD 문자열은 글자 순서가 날짜 순서와 같다.
    sorted 는 안정 정렬이라 마감일이 같거나 없는 항목끼리는 원래 순서를 유지한다.
    """
    due = item.get("due")
    return (due is None, due or "")


def format_todos(todos, show_done=True, today=None, sort=None, search=None):
    """목록을 글로 만든다. 번호는 숨김과 상관없이 전체 목록 기준이다.

    show_done 이 False 면 완료한 할 일을 숨기고, 숨긴 개수를 끝에 알린다.
    CLI 의 기본 list 는 show_done=False 로, list --all 은 show_done=True 로 부른다.
    마감일이 있으면 함께 보여 주고, 완료하지 않았는데 today 보다 지났으면 지남 표시를 붙인다.
    today 를 주지 않으면 오늘 날짜를 쓴다.
    due 가 올바르지 않은 항목이 있으면 ValueError 가 날 수 있다 (load_todos 를 거친 목록이면 나지 않음).
    sort 가 "due" 면 마감일이 이른 순서로 보여 준다. 정렬해도 번호는 전체 목록 기준이다.
    search 를 주면 내용에 그 낱말이 들어간 할 일만 보여 준다 (대소문자 구분 없음).
    숨긴 개수도 찾은 할 일 가운데에서 센다. 검색어가 비어 있으면 ValueError.
    """
    if search is not None:
        search = search.strip()
        if not search:
            raise ValueError("검색어가 비어 있습니다.")
    if today is None:
        today = datetime.date.today()
    if not todos:
        return "할 일이 없습니다."
    # 정렬 전에 전체 목록 기준 번호를 붙여 두어, 정렬 뒤에도 그 번호로 보여 준다.
    numbered = list(enumerate(todos, start=1))
    if search is not None:
        needle = search.casefold()
        numbered = [
            (i, item)
            for i, item in numbered
            if needle in item.get("text", "").casefold()
        ]
        if not numbered:
            return f'검색 "{search}": 맞는 할 일이 없습니다.'
    if sort == "due":
        numbered.sort(key=lambda pair: _due_key(pair[1]))
    lines = []
    hidden = 0
    for i, item in numbered:
        if item.get("done") and not show_done:
            hidden += 1
            continue
        mark = "x" if item.get("done") else " "
        line = f"{i}. [{mark}] {item.get('text', '')}"
        if "due" in item:
            if not item.get("done") and parse_due(item["due"]) < today:
                line += f" (마감 {item['due']}, 지남)"
            else:
                line += f" (마감 {item['due']})"
        lines.append(line)
    if hidden:
        if not lines:
            if search is None:
                lines.append("남은 할 일이 없습니다.")
            else:
                lines.append(f'검색 "{search}": 맞는 남은 할 일이 없습니다.')
        lines.append(f"(완료한 할 일 {hidden}개 숨김, 전부 보려면 list --all)")
    return "\n".join(lines)


def build_parser():
    parser = argparse.ArgumentParser(prog="todo", description="할 일 관리 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="할 일 추가")
    p_add.add_argument("text", nargs="+", help="할 일 내용")
    p_add.add_argument("--due", metavar="YYYY-MM-DD", help="마감일 (선택)")

    p_list = sub.add_parser("list", help="할 일 목록 보기 (기본: 완료한 할 일 숨김)")
    p_list.add_argument(
        "--all", action="store_true", help="완료한 할 일까지 전부 보기"
    )
    p_list.add_argument(
        "--sort", choices=["due"], help="정렬 기준 (due: 마감일 이른 순)"
    )
    p_list.add_argument(
        "--search", metavar="낱말", help="내용에 이 낱말이 들어간 할 일만 보기"
    )

    p_done = sub.add_parser("done", help="할 일 완료 표시")
    p_done.add_argument("number", type=int, help="완료할 할 일 번호")

    p_delete = sub.add_parser("delete", help="할 일 삭제")
    p_delete.add_argument("number", type=int, help="삭제할 할 일 번호")

    p_edit = sub.add_parser("edit", help="할 일 내용, 마감일 수정")
    p_edit.add_argument("number", type=int, help="수정할 할 일 번호")
    p_edit.add_argument("text", nargs="*", help="새 내용 (주지 않으면 내용은 그대로)")
    due_group = p_edit.add_mutually_exclusive_group()
    due_group.add_argument("--due", metavar="YYYY-MM-DD", help="새 마감일")
    due_group.add_argument("--no-due", action="store_true", help="마감일 지우기")
    return parser


def main(argv=None, today=None):
    """CLI 진입점. today 는 list 의 지남 판단에 쓰는 오늘 날짜(테스트용, 기본은 실제 오늘)."""
    args = build_parser().parse_args(argv)
    path = data_path()
    try:
        todos = load_todos(path)
        if args.command == "add":
            number = add_todo(todos, " ".join(args.text), due=args.due)
            save_todos(path, todos)
            print(f"추가했습니다: {number}. {todos[-1]['text']}")
        elif args.command == "list":
            print(
                format_todos(
                    todos,
                    show_done=args.all,
                    today=today,
                    sort=args.sort,
                    search=args.search,
                )
            )
        elif args.command == "done":
            item = mark_done(todos, args.number)
            save_todos(path, todos)
            print(f"완료했습니다: {args.number}. {item['text']}")
        elif args.command == "delete":
            item = delete_todo(todos, args.number)
            save_todos(path, todos)
            print(f"삭제했습니다: {args.number}. {item['text']}")
        elif args.command == "edit":
            changes = update_todo(
                todos,
                args.number,
                text=" ".join(args.text) if args.text else None,
                due=args.due,
                clear_due=args.no_due,
            )
            save_todos(path, todos)
            print(format_changes(args.number, todos[args.number - 1], changes))
    except (ValueError, OSError) as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
