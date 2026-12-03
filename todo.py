"""할 일 관리 CLI. 표준 라이브러리만 쓴다.

사용법:
    python todo.py add <내용>
    python todo.py list [--all]
    python todo.py done <번호>
    python todo.py delete <번호>
    python todo.py edit <번호> <새 내용>

할 일은 실행한 위치(현재 폴더)의 todos.json 에 저장한다.
"""

import argparse
import json
import sys
from pathlib import Path

DATA_FILE = "todos.json"


def data_path():
    """현재 작업 폴더의 저장 파일 경로."""
    return Path.cwd() / DATA_FILE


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
    return data


def save_todos(path, todos):
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(todos, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(path)


def add_todo(todos, text):
    text = text.strip()
    if not text:
        raise ValueError("내용이 비어 있습니다.")
    todos.append({"text": text, "done": False})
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


def edit_todo(todos, number, text):
    """number 번 할 일의 내용을 바꾸고 (바꾸기 전, 바꾼 뒤) 내용을 돌려준다.

    완료 상태는 그대로 둔다.
    """
    _check_number(todos, number)
    text = text.strip()
    if not text:
        raise ValueError("내용이 비어 있습니다.")
    item = todos[number - 1]
    old_text = item["text"]
    item["text"] = text
    return old_text, text


def format_todos(todos, show_done=True):
    """목록을 글로 만든다. 번호는 숨김과 상관없이 전체 목록 기준이다.

    show_done 이 False 면 완료한 할 일을 숨기고, 숨긴 개수를 끝에 알린다.
    CLI 의 기본 list 는 show_done=False 로, list --all 은 show_done=True 로 부른다.
    """
    if not todos:
        return "할 일이 없습니다."
    lines = []
    hidden = 0
    for i, item in enumerate(todos, start=1):
        if item.get("done") and not show_done:
            hidden += 1
            continue
        mark = "x" if item.get("done") else " "
        lines.append(f"{i}. [{mark}] {item.get('text', '')}")
    if hidden:
        if not lines:
            lines.append("남은 할 일이 없습니다.")
        lines.append(f"(완료한 할 일 {hidden}개 숨김, 전부 보려면 list --all)")
    return "\n".join(lines)


def build_parser():
    parser = argparse.ArgumentParser(prog="todo", description="할 일 관리 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="할 일 추가")
    p_add.add_argument("text", nargs="+", help="할 일 내용")

    p_list = sub.add_parser("list", help="할 일 목록 보기 (기본: 완료한 할 일 숨김)")
    p_list.add_argument(
        "--all", action="store_true", help="완료한 할 일까지 전부 보기"
    )

    p_done = sub.add_parser("done", help="할 일 완료 표시")
    p_done.add_argument("number", type=int, help="완료할 할 일 번호")

    p_delete = sub.add_parser("delete", help="할 일 삭제")
    p_delete.add_argument("number", type=int, help="삭제할 할 일 번호")

    p_edit = sub.add_parser("edit", help="할 일 내용 수정")
    p_edit.add_argument("number", type=int, help="수정할 할 일 번호")
    p_edit.add_argument("text", nargs="+", help="새 내용")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    path = data_path()
    try:
        todos = load_todos(path)
        if args.command == "add":
            number = add_todo(todos, " ".join(args.text))
            save_todos(path, todos)
            print(f"추가했습니다: {number}. {todos[-1]['text']}")
        elif args.command == "list":
            print(format_todos(todos, show_done=args.all))
        elif args.command == "done":
            item = mark_done(todos, args.number)
            save_todos(path, todos)
            print(f"완료했습니다: {args.number}. {item['text']}")
        elif args.command == "delete":
            item = delete_todo(todos, args.number)
            save_todos(path, todos)
            print(f"삭제했습니다: {args.number}. {item['text']}")
        elif args.command == "edit":
            old_text, new_text = edit_todo(todos, args.number, " ".join(args.text))
            save_todos(path, todos)
            print(f"수정했습니다: {args.number}. {old_text} -> {new_text}")
    except (ValueError, OSError) as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
