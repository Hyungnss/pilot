import contextlib
import datetime
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

import todo


class TodoLogicTest(unittest.TestCase):
    def test_add_appends_item(self):
        todos = []
        self.assertEqual(todo.add_todo(todos, "  우유 사기 "), 1)
        self.assertEqual(todos, [{"text": "우유 사기", "done": False}])

    def test_add_rejects_empty(self):
        with self.assertRaises(ValueError):
            todo.add_todo([], "   ")

    def test_mark_done(self):
        todos = [{"text": "a", "done": False}, {"text": "b", "done": False}]
        todo.mark_done(todos, 2)
        self.assertTrue(todos[1]["done"])
        self.assertFalse(todos[0]["done"])

    def test_mark_done_out_of_range(self):
        todos = [{"text": "a", "done": False}]
        for n in (0, 2, -1):
            with self.subTest(number=n):
                with self.assertRaisesRegex(ValueError, rf"^{n}번 할 일이 없습니다\.$"):
                    todo.mark_done(todos, n)

    def test_delete_todo_returns_item(self):
        todos = [{"text": "a", "done": False}, {"text": "b", "done": True}]
        item = todo.delete_todo(todos, 2)
        self.assertEqual(item, {"text": "b", "done": True})
        self.assertEqual(todos, [{"text": "a", "done": False}])

    def test_delete_todo_out_of_range(self):
        todos = [{"text": "a", "done": False}]
        for n in (0, 2, -1):
            with self.subTest(number=n):
                with self.assertRaisesRegex(ValueError, rf"^{n}번 할 일이 없습니다\.$"):
                    todo.delete_todo(todos, n)
        self.assertEqual(todos, [{"text": "a", "done": False}])

    def test_edit_todo(self):
        todos = [{"text": "a", "done": True}]
        self.assertEqual(todo.edit_todo(todos, 1, "  b "), ("a", "b"))
        self.assertEqual(todos, [{"text": "b", "done": True}])

    def test_edit_todo_errors(self):
        todos = [{"text": "a", "done": False}]
        for n in (0, 2, -1):
            with self.subTest(number=n):
                with self.assertRaisesRegex(ValueError, rf"^{n}번 할 일이 없습니다\.$"):
                    todo.edit_todo(todos, n, "b")
        with self.assertRaisesRegex(ValueError, r"^내용이 비어 있습니다\.$"):
            todo.edit_todo(todos, 1, "   ")
        # 번호와 내용이 둘 다 틀리면 번호 오류가 먼저 난다.
        with self.assertRaisesRegex(ValueError, r"^5번 할 일이 없습니다\.$"):
            todo.edit_todo(todos, 5, "   ")
        self.assertEqual(todos, [{"text": "a", "done": False}])

    def test_format_empty(self):
        self.assertEqual(todo.format_todos([]), "할 일이 없습니다.")

    def test_format_items(self):
        todos = [{"text": "a", "done": True}, {"text": "b", "done": False}]
        self.assertEqual(todo.format_todos(todos), "1. [x] a\n2. [ ] b")

    def test_format_hide_done_keeps_numbers(self):
        todos = [
            {"text": "a", "done": True},
            {"text": "b", "done": False},
            {"text": "c", "done": True},
            {"text": "d", "done": False},
        ]
        self.assertEqual(
            todo.format_todos(todos, show_done=False),
            "2. [ ] b\n4. [ ] d\n(완료한 할 일 2개 숨김, 전부 보려면 list --all)",
        )

    def test_format_hide_done_nothing_hidden(self):
        todos = [{"text": "a", "done": False}]
        self.assertEqual(todo.format_todos(todos, show_done=False), "1. [ ] a")

    def test_format_hide_done_all_done(self):
        todos = [{"text": "a", "done": True}]
        self.assertEqual(
            todo.format_todos(todos, show_done=False),
            "남은 할 일이 없습니다.\n(완료한 할 일 1개 숨김, 전부 보려면 list --all)",
        )

    def test_format_hide_done_empty(self):
        self.assertEqual(todo.format_todos([], show_done=False), "할 일이 없습니다.")


class TodoCliTest(unittest.TestCase):
    def setUp(self):
        self._old_cwd = os.getcwd()
        self._tmp = tempfile.TemporaryDirectory()
        os.chdir(self._tmp.name)

    def tearDown(self):
        os.chdir(self._old_cwd)
        self._tmp.cleanup()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = todo.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_add_list_done_flow(self):
        self.assertEqual(self.run_cli("add", "책", "읽기")[0], 0)
        self.assertEqual(self.run_cli("add", "운동")[0], 0)
        self.assertEqual(self.run_cli("done", "1")[0], 0)
        code, out, _ = self.run_cli("list", "--all")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "1. [x] 책 읽기\n2. [ ] 운동")

    def test_list_hides_done_by_default(self):
        for text in ("하나", "둘", "셋"):
            self.run_cli("add", text)
        self.run_cli("done", "2")
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(),
            "1. [ ] 하나\n3. [ ] 셋\n(완료한 할 일 1개 숨김, 전부 보려면 list --all)",
        )
        # 보이는 번호 그대로 done, delete 할 수 있다.
        self.assertEqual(self.run_cli("done", "3")[1].strip(), "완료했습니다: 3. 셋")
        self.assertEqual(self.run_cli("delete", "1")[1].strip(), "삭제했습니다: 1. 하나")
        # 남은 둘, 셋은 모두 완료라 기본 list 에서는 전부 숨겨진다.
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(),
            "남은 할 일이 없습니다.\n(완료한 할 일 2개 숨김, 전부 보려면 list --all)",
        )

    def test_list_all_done(self):
        self.run_cli("add", "하나")
        self.run_cli("done", "1")
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(),
            "남은 할 일이 없습니다.\n(완료한 할 일 1개 숨김, 전부 보려면 list --all)",
        )
        _, out, _ = self.run_cli("list", "--all")
        self.assertEqual(out.strip(), "1. [x] 하나")

    def test_list_all_when_no_file(self):
        code, out, _ = self.run_cli("list", "--all")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "할 일이 없습니다.")

    def test_saves_in_current_directory(self):
        self.run_cli("add", "하나")
        path = Path(self._tmp.name) / "todos.json"
        self.assertTrue(path.exists())
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data, [{"text": "하나", "done": False}])

    def test_list_when_no_file(self):
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "할 일이 없습니다.")

    def test_done_invalid_number(self):
        self.run_cli("add", "하나")
        code, _, err = self.run_cli("done", "5")
        self.assertEqual(code, 1)
        self.assertIn("5번 할 일이 없습니다", err)

    def test_corrupt_file(self):
        Path("todos.json").write_text("{not json", encoding="utf-8")
        code, _, err = self.run_cli("list")
        self.assertEqual(code, 1)
        self.assertIn("오류", err)

    def test_not_a_list(self):
        Path("todos.json").write_text("{}", encoding="utf-8")
        code, _, err = self.run_cli("list")
        self.assertEqual(code, 1)
        self.assertIn("형식이 올바르지 않습니다", err)

    def test_items_not_dict(self):
        Path("todos.json").write_text("[1, 2]", encoding="utf-8")
        for argv in (("list",), ("done", "1"), ("add", "x")):
            code, _, err = self.run_cli(*argv)
            self.assertEqual(code, 1, argv)
            self.assertIn("형식이 올바르지 않습니다", err)

    def test_item_text_not_str(self):
        Path("todos.json").write_text('[{"text": 1, "done": false}]', encoding="utf-8")
        code, _, err = self.run_cli("list")
        self.assertEqual(code, 1)
        self.assertIn("형식이 올바르지 않습니다", err)

    def test_os_error(self):
        Path("todos.json").mkdir()
        code, _, err = self.run_cli("list")
        self.assertEqual(code, 1)
        self.assertIn("오류", err)

    def test_add_empty_text(self):
        code, _, err = self.run_cli("add", "  ")
        self.assertEqual(code, 1)
        self.assertIn("내용이 비어 있습니다", err)
        self.assertFalse(Path("todos.json").exists())

    def test_done_already_done(self):
        # 이미 완료한 항목에 done 을 다시 해도 오류 없이 완료 상태를 유지한다.
        self.run_cli("add", "하나")
        self.assertEqual(self.run_cli("done", "1")[0], 0)
        self.assertEqual(self.run_cli("done", "1")[0], 0)
        _, out, _ = self.run_cli("list", "--all")
        self.assertEqual(out.strip(), "1. [x] 하나")

    def test_no_tmp_left_after_save(self):
        self.run_cli("add", "하나")
        self.run_cli("done", "1")
        self.assertTrue(Path("todos.json").exists())
        self.assertFalse(Path("todos.json.tmp").exists())

    def test_done_not_bool(self):
        for value in ('"no"', "1", "null"):
            with self.subTest(done=value):
                Path("todos.json").write_text(
                    '[{"text": "a", "done": false}, {"text": "b", "done": %s}]' % value,
                    encoding="utf-8",
                )
                for argv in (("list",), ("done", "1"), ("add", "x")):
                    code, _, err = self.run_cli(*argv)
                    self.assertEqual(code, 1, argv)
                    self.assertIn("2번 항목의 done", err)

    def test_done_missing_is_not_done(self):
        # done 이 없으면 미완료로 보고, done 명령으로 완료 처리할 수 있다.
        Path("todos.json").write_text('[{"text": "a"}]', encoding="utf-8")
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "1. [ ] a")
        self.assertEqual(self.run_cli("done", "1")[0], 0)
        _, out, _ = self.run_cli("list", "--all")
        self.assertEqual(out.strip(), "1. [x] a")

    def test_delete(self):
        self.run_cli("add", "하나")
        self.run_cli("add", "둘")
        code, out, _ = self.run_cli("delete", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "삭제했습니다: 1. 하나")
        data = json.loads(Path("todos.json").read_text(encoding="utf-8"))
        self.assertEqual(data, [{"text": "둘", "done": False}])

    def test_delete_renumbers(self):
        for text in ("하나", "둘", "셋"):
            self.run_cli("add", text)
        self.run_cli("done", "3")
        self.assertEqual(self.run_cli("delete", "2")[0], 0)
        _, out, _ = self.run_cli("list", "--all")
        self.assertEqual(out.strip(), "1. [ ] 하나\n2. [x] 셋")
        self.assertEqual(self.run_cli("done", "2")[0], 0)
        self.assertEqual(self.run_cli("delete", "2")[1].strip(), "삭제했습니다: 2. 셋")

    def test_delete_invalid_number(self):
        self.run_cli("add", "하나")
        for n in ("0", "-1", "2"):
            with self.subTest(number=n):
                code, _, err = self.run_cli("delete", n)
                self.assertEqual(code, 1)
                self.assertIn(f"{n}번 할 일이 없습니다", err)
        _, out, _ = self.run_cli("list")
        self.assertEqual(out.strip(), "1. [ ] 하나")

    def test_delete_from_empty(self):
        code, _, err = self.run_cli("delete", "1")
        self.assertEqual(code, 1)
        self.assertIn("1번 할 일이 없습니다", err)
        self.assertFalse(Path("todos.json").exists())

    def test_edit(self):
        self.run_cli("add", "우유", "사기")
        self.run_cli("add", "운동")
        code, out, _ = self.run_cli("edit", "1", "두유", "사기")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "수정했습니다: 1. 우유 사기 -> 두유 사기")
        data = json.loads(Path("todos.json").read_text(encoding="utf-8"))
        self.assertEqual(
            data,
            [{"text": "두유 사기", "done": False}, {"text": "운동", "done": False}],
        )

    def test_edit_keeps_done(self):
        self.run_cli("add", "하나")
        self.run_cli("add", "둘")
        self.run_cli("done", "1")
        self.assertEqual(self.run_cli("edit", "1", "일")[0], 0)
        self.assertEqual(self.run_cli("edit", "2", "이")[0], 0)
        _, out, _ = self.run_cli("list", "--all")
        self.assertEqual(out.strip(), "1. [x] 일\n2. [ ] 이")

    def test_edit_invalid_number(self):
        self.run_cli("add", "하나")
        for n in ("0", "-1", "2"):
            with self.subTest(number=n):
                code, _, err = self.run_cli("edit", n, "새것")
                self.assertEqual(code, 1)
                self.assertIn(f"{n}번 할 일이 없습니다", err)
        _, out, _ = self.run_cli("list")
        self.assertEqual(out.strip(), "1. [ ] 하나")

    def test_edit_from_empty(self):
        code, _, err = self.run_cli("edit", "1", "새것")
        self.assertEqual(code, 1)
        self.assertIn("1번 할 일이 없습니다", err)
        self.assertFalse(Path("todos.json").exists())

    def test_edit_empty_text(self):
        self.run_cli("add", "하나")
        code, _, err = self.run_cli("edit", "1", "  ")
        self.assertEqual(code, 1)
        self.assertIn("내용이 비어 있습니다", err)
        _, out, _ = self.run_cli("list")
        self.assertEqual(out.strip(), "1. [ ] 하나")

    def test_edit_hidden_done_item(self):
        # 기본 list 에서 숨겨진 완료 항목도 전체 목록 번호로 수정된다.
        for text in ("하나", "둘", "셋"):
            self.run_cli("add", text)
        self.run_cli("done", "2")
        _, out, _ = self.run_cli("list")
        self.assertNotIn("둘", out)
        code, out, _ = self.run_cli("edit", "2", "이")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "수정했습니다: 2. 둘 -> 이")
        _, out, _ = self.run_cli("list", "--all")
        self.assertEqual(out.strip(), "1. [ ] 하나\n2. [x] 이\n3. [ ] 셋")


class DueDateTest(unittest.TestCase):
    TODAY = datetime.date(2026, 12, 3)

    def setUp(self):
        self._old_cwd = os.getcwd()
        self._tmp = tempfile.TemporaryDirectory()
        os.chdir(self._tmp.name)

    def tearDown(self):
        os.chdir(self._old_cwd)
        self._tmp.cleanup()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = todo.main(list(argv), today=self.TODAY)
        return code, out.getvalue(), err.getvalue()

    def read_data(self):
        return json.loads(Path("todos.json").read_text(encoding="utf-8"))

    def test_parse_due(self):
        self.assertEqual(todo.parse_due("2026-02-28"), datetime.date(2026, 2, 28))
        for bad in ("2026-2-28", "20260228", "2026/02/28", "내일", "", "2026-02-28 "):
            with self.subTest(due=bad):
                with self.assertRaisesRegex(ValueError, "마감일 형식이 올바르지 않습니다"):
                    todo.parse_due(bad)
        for bad in ("2026-02-30", "2026-13-01", "2025-02-29"):
            with self.subTest(due=bad):
                with self.assertRaisesRegex(ValueError, "없는 날짜입니다"):
                    todo.parse_due(bad)

    def test_parse_due_ascii_digits_only(self):
        # 전각 숫자나 다른 유니코드 숫자는 형식 오류로 본다.
        for bad in ("２０２６-１２-３１", "2026-１２-31", "٢٠٢٦-١٢-٣١"):
            with self.subTest(due=bad):
                with self.assertRaisesRegex(ValueError, "마감일 형식이 올바르지 않습니다"):
                    todo.parse_due(bad)

    def test_add_due_fullwidth_digits(self):
        code, _, err = self.run_cli("add", "하나", "--due", "２０２６-１２-３１")
        self.assertEqual(code, 1)
        self.assertIn("마감일 형식이 올바르지 않습니다", err)
        self.assertFalse(Path("todos.json").exists())

    def test_load_fullwidth_due(self):
        Path("todos.json").write_text(
            '[{"text": "a", "due": "２０２６-１２-３１"}]', encoding="utf-8"
        )
        code, _, err = self.run_cli("list")
        self.assertEqual(code, 1)
        self.assertIn("1번 항목의 due", err)

    def test_parse_due_leap_years(self):
        # 4로 나뉘면 윤년, 100으로 나뉘면 평년, 400으로 나뉘면 윤년.
        self.assertEqual(todo.parse_due("2028-02-29"), datetime.date(2028, 2, 29))
        self.assertEqual(todo.parse_due("2000-02-29"), datetime.date(2000, 2, 29))
        with self.assertRaisesRegex(ValueError, "없는 날짜입니다: 2100-02-29"):
            todo.parse_due("2100-02-29")

    def test_add_with_due(self):
        code, out, _ = self.run_cli("add", "보고서", "제출", "--due", "2026-12-31")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "추가했습니다: 1. 보고서 제출")
        self.assertEqual(
            self.read_data(),
            [{"text": "보고서 제출", "done": False, "due": "2026-12-31"}],
        )
        _, out, _ = self.run_cli("list")
        self.assertEqual(out.strip(), "1. [ ] 보고서 제출 (마감 2026-12-31)")

    def test_add_without_due_has_no_due_key(self):
        self.run_cli("add", "하나")
        self.assertEqual(self.read_data(), [{"text": "하나", "done": False}])

    def test_add_due_bad_format(self):
        code, _, err = self.run_cli("add", "하나", "--due", "2026/12/31")
        self.assertEqual(code, 1)
        self.assertIn("마감일 형식이 올바르지 않습니다", err)
        self.assertFalse(Path("todos.json").exists())

    def test_add_due_nonexistent_date(self):
        code, _, err = self.run_cli("add", "하나", "--due", "2026-02-30")
        self.assertEqual(code, 1)
        self.assertIn("없는 날짜입니다: 2026-02-30", err)
        self.assertFalse(Path("todos.json").exists())

    def test_list_overdue(self):
        self.run_cli("add", "지난것", "--due", "2026-12-02")
        self.run_cli("add", "오늘", "--due", "2026-12-03")
        self.run_cli("add", "내일", "--due", "2026-12-04")
        self.run_cli("add", "마감없음")
        _, out, _ = self.run_cli("list")
        self.assertEqual(
            out.strip(),
            "1. [ ] 지난것 (마감 2026-12-02, 지남)\n"
            "2. [ ] 오늘 (마감 2026-12-03)\n"
            "3. [ ] 내일 (마감 2026-12-04)\n"
            "4. [ ] 마감없음",
        )

    def test_list_due_today_not_overdue(self):
        self.run_cli("add", "오늘", "--due", "2026-12-03")
        _, out, _ = self.run_cli("list")
        self.assertEqual(out.strip(), "1. [ ] 오늘 (마감 2026-12-03)")

    def test_done_item_not_overdue(self):
        self.run_cli("add", "지난것", "--due", "2026-11-01")
        self.run_cli("done", "1")
        _, out, _ = self.run_cli("list", "--all")
        self.assertEqual(out.strip(), "1. [x] 지난것 (마감 2026-11-01)")

    def test_today_injection(self):
        todos = [{"text": "a", "done": False, "due": "2026-12-03"}]
        self.assertEqual(
            todo.format_todos(todos, today=datetime.date(2026, 12, 3)),
            "1. [ ] a (마감 2026-12-03)",
        )
        self.assertEqual(
            todo.format_todos(todos, today=datetime.date(2026, 12, 4)),
            "1. [ ] a (마감 2026-12-03, 지남)",
        )

    def test_old_items_without_due(self):
        # due 가 없는 기존 저장 파일도 그대로 동작한다.
        Path("todos.json").write_text(
            '[{"text": "a", "done": false}, {"text": "b"}]', encoding="utf-8"
        )
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "1. [ ] a\n2. [ ] b")
        self.assertEqual(self.run_cli("done", "1")[0], 0)
        self.assertEqual(self.run_cli("edit", "2", "비")[0], 0)
        self.assertEqual(self.run_cli("add", "c", "--due", "2026-12-10")[0], 0)
        self.assertEqual(
            self.read_data(),
            [
                {"text": "a", "done": True},
                {"text": "비"},
                {"text": "c", "done": False, "due": "2026-12-10"},
            ],
        )

    def test_load_invalid_due(self):
        for value in ('"2026-02-30"', '"2026/12/31"', '"내일"', "20261231", "null"):
            with self.subTest(due=value):
                Path("todos.json").write_text(
                    '[{"text": "a", "done": false}, {"text": "b", "due": %s}]' % value,
                    encoding="utf-8",
                )
                for argv in (("list",), ("done", "1"), ("add", "x")):
                    code, _, err = self.run_cli(*argv)
                    self.assertEqual(code, 1, argv)
                    self.assertIn("2번 항목의 due", err)

    def add_sample(self):
        """원래 순서: 1 다음달, 2 지난것, 3 이번달."""
        self.run_cli("add", "다음달", "--due", "2027-01-10")
        self.run_cli("add", "지난것", "--due", "2026-12-01")
        self.run_cli("add", "이번달", "--due", "2026-12-20")

    def test_list_sort_due(self):
        self.add_sample()
        code, out, _ = self.run_cli("list", "--sort", "due")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(),
            "2. [ ] 지난것 (마감 2026-12-01, 지남)\n"
            "3. [ ] 이번달 (마감 2026-12-20)\n"
            "1. [ ] 다음달 (마감 2027-01-10)",
        )

    def test_list_sort_due_then_done_by_shown_number(self):
        # 정렬된 화면에서 보이는 번호로 done 하면 화면의 그 항목이 완료된다.
        self.add_sample()
        _, out, _ = self.run_cli("list", "--sort", "due")
        first_line = out.strip().splitlines()[0]
        shown_number = first_line.split(".", 1)[0]
        self.assertEqual(shown_number, "2")
        code, out, _ = self.run_cli("done", shown_number)
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "완료했습니다: 2. 지난것")
        self.assertEqual(
            [item["done"] for item in self.read_data()], [False, True, False]
        )

    def test_list_sort_due_missing_due_last(self):
        self.run_cli("add", "없음1")
        self.run_cli("add", "나중", "--due", "2026-12-30")
        self.run_cli("add", "없음2")
        self.run_cli("add", "먼저", "--due", "2026-12-05")
        self.run_cli("add", "나중2", "--due", "2026-12-30")
        code, out, _ = self.run_cli("list", "--sort", "due")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(),
            "4. [ ] 먼저 (마감 2026-12-05)\n"
            "2. [ ] 나중 (마감 2026-12-30)\n"
            "5. [ ] 나중2 (마감 2026-12-30)\n"
            "1. [ ] 없음1\n"
            "3. [ ] 없음2",
        )

    def test_list_sort_due_all_missing_due(self):
        self.run_cli("add", "하나")
        self.run_cli("add", "둘")
        code, out, _ = self.run_cli("list", "--sort", "due")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "1. [ ] 하나\n2. [ ] 둘")

    def test_list_sort_due_hidden_footer_last(self):
        self.run_cli("add", "없음")
        self.run_cli("add", "나중", "--due", "2026-12-30")
        self.run_cli("add", "완료", "--due", "2026-12-01")
        self.run_cli("add", "먼저", "--due", "2026-12-05")
        self.run_cli("done", "3")
        _, out, _ = self.run_cli("list", "--sort", "due")
        self.assertEqual(
            out.strip(),
            "4. [ ] 먼저 (마감 2026-12-05)\n"
            "2. [ ] 나중 (마감 2026-12-30)\n"
            "1. [ ] 없음\n"
            "(완료한 할 일 1개 숨김, 전부 보려면 list --all)",
        )

    def test_list_without_sort_keeps_order(self):
        self.add_sample()
        _, out, _ = self.run_cli("list")
        self.assertEqual(
            out.strip(),
            "1. [ ] 다음달 (마감 2027-01-10)\n"
            "2. [ ] 지난것 (마감 2026-12-01, 지남)\n"
            "3. [ ] 이번달 (마감 2026-12-20)",
        )

    def test_list_sort_due_with_all(self):
        self.run_cli("add", "나중", "--due", "2026-12-30")
        self.run_cli("add", "먼저", "--due", "2026-12-05")
        self.run_cli("add", "없음")
        self.run_cli("done", "2")
        _, out, _ = self.run_cli("list", "--all", "--sort", "due")
        self.assertEqual(
            out.strip(),
            "2. [x] 먼저 (마감 2026-12-05)\n"
            "1. [ ] 나중 (마감 2026-12-30)\n"
            "3. [ ] 없음",
        )

    def test_list_sort_due_empty(self):
        code, out, _ = self.run_cli("list", "--sort", "due")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "할 일이 없습니다.")

    def test_list_sort_unknown_key(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                todo.main(["list", "--sort", "text"], today=self.TODAY)
        self.assertEqual(cm.exception.code, 2)

    def test_update_todo_logic(self):
        todos = [{"text": "a", "done": True, "due": "2026-12-01"}]
        self.assertEqual(
            todo.update_todo(todos, 1, due="2026-12-31"),
            {"due": ("2026-12-01", "2026-12-31")},
        )
        self.assertEqual(
            todo.update_todo(todos, 1, text="b", clear_due=True),
            {"text": ("a", "b"), "due": ("2026-12-31", None)},
        )
        self.assertEqual(todos, [{"text": "b", "done": True}])
        with self.assertRaisesRegex(ValueError, "함께 쓸 수 없습니다"):
            todo.update_todo(todos, 1, due="2026-12-31", clear_due=True)
        with self.assertRaisesRegex(ValueError, "바꿀 내용이나 마감일이 없습니다"):
            todo.update_todo(todos, 1)
        with self.assertRaisesRegex(ValueError, r"^바뀌는 것이 없습니다\.$"):
            todo.update_todo(todos, 1, text="b", clear_due=True)
        self.assertEqual(todos, [{"text": "b", "done": True}])

    def test_edit_due_only(self):
        self.run_cli("add", "보고서", "--due", "2026-12-10")
        self.run_cli("done", "1")
        code, out, _ = self.run_cli("edit", "1", "--due", "2026-12-31")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(), "수정했습니다: 1. 보고서 (마감 2026-12-10 -> 2026-12-31)"
        )
        self.assertEqual(
            self.read_data(), [{"text": "보고서", "done": True, "due": "2026-12-31"}]
        )

    def test_edit_add_due_to_item_without_due(self):
        self.run_cli("add", "보고서")
        code, out, _ = self.run_cli("edit", "1", "--due", "2026-12-31")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "수정했습니다: 1. 보고서 (마감 없음 -> 2026-12-31)")

    def test_edit_text_and_due(self):
        self.run_cli("add", "보고서", "--due", "2026-12-10")
        code, out, _ = self.run_cli("edit", "1", "최종", "보고서", "--due", "2026-12-31")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(),
            "수정했습니다: 1. 보고서 -> 최종 보고서 (마감 2026-12-10 -> 2026-12-31)",
        )
        self.assertEqual(
            self.read_data(),
            [{"text": "최종 보고서", "done": False, "due": "2026-12-31"}],
        )

    def test_edit_text_only_keeps_due(self):
        self.run_cli("add", "보고서", "--due", "2026-12-10")
        code, out, _ = self.run_cli("edit", "1", "최종")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "수정했습니다: 1. 보고서 -> 최종")
        self.assertEqual(self.read_data()[0]["due"], "2026-12-10")

    def test_edit_no_due(self):
        self.run_cli("add", "보고서", "--due", "2026-12-10")
        code, out, _ = self.run_cli("edit", "1", "--no-due")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "수정했습니다: 1. 보고서 (마감 2026-12-10 -> 없음)")
        self.assertEqual(self.read_data(), [{"text": "보고서", "done": False}])
        _, out, _ = self.run_cli("list")
        self.assertEqual(out.strip(), "1. [ ] 보고서")

    def test_edit_due_and_no_due_together(self):
        self.run_cli("add", "보고서", "--due", "2026-12-10")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as cm:
                todo.main(
                    ["edit", "1", "--due", "2026-12-31", "--no-due"], today=self.TODAY
                )
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("not allowed with argument", err.getvalue())
        self.assertEqual(self.read_data()[0]["due"], "2026-12-10")

    def test_edit_nothing_to_change(self):
        self.run_cli("add", "보고서")
        code, _, err = self.run_cli("edit", "1")
        self.assertEqual(code, 1)
        self.assertIn("바꿀 내용이나 마감일이 없습니다", err)
        self.assertEqual(self.read_data(), [{"text": "보고서", "done": False}])

    def test_edit_invalid_number_checked_first(self):
        # 번호가 틀리면 바꿀 것이 없어도 번호 오류가 먼저 난다.
        self.run_cli("add", "보고서")
        code, _, err = self.run_cli("edit", "5")
        self.assertEqual(code, 1)
        self.assertIn("5번 할 일이 없습니다", err)
        self.assertNotIn("바꿀 내용이나 마감일이 없습니다", err)
        with self.assertRaisesRegex(ValueError, r"^5번 할 일이 없습니다\.$"):
            todo.update_todo([{"text": "a"}], 5)

    def test_edit_same_result_is_error(self):
        self.run_cli("add", "체중")
        self.run_cli("add", "보고서", "--due", "2026-12-31")
        before = self.read_data()
        for argv in (
            ("edit", "1", "--no-due"),  # 마감일 없는 항목에 --no-due
            ("edit", "1", "체중"),  # 같은 내용
            ("edit", "1", "  체중 "),  # 앞뒤 공백만 다른 같은 내용
            ("edit", "2", "--due", "2026-12-31"),  # 같은 마감일
            ("edit", "2", "보고서", "--due", "2026-12-31"),  # 내용, 마감일 모두 같음
        ):
            with self.subTest(argv=argv):
                code, out, err = self.run_cli(*argv)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                self.assertIn("바뀌는 것이 없습니다", err)
        self.assertEqual(self.read_data(), before)

    def test_edit_shows_only_changed_part(self):
        # 내용은 같고 마감일만 다르면 마감일만 바뀐 것으로 보여 준다.
        self.run_cli("add", "보고서", "--due", "2026-12-10")
        code, out, _ = self.run_cli("edit", "1", "보고서", "--due", "2026-12-31")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(), "수정했습니다: 1. 보고서 (마감 2026-12-10 -> 2026-12-31)"
        )
        # 마감일은 같고 내용만 다르면 내용만 보여 준다.
        code, out, _ = self.run_cli("edit", "1", "최종", "--due", "2026-12-31")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "수정했습니다: 1. 보고서 -> 최종")

    def test_edit_invalid_due(self):
        self.run_cli("add", "보고서", "--due", "2026-12-10")
        for bad, message in (
            ("2026-02-30", "없는 날짜입니다: 2026-02-30"),
            ("2026/12/31", "마감일 형식이 올바르지 않습니다"),
        ):
            with self.subTest(due=bad):
                code, _, err = self.run_cli("edit", "1", "새것", "--due", bad)
                self.assertEqual(code, 1)
                self.assertIn(message, err)
        # 날짜가 틀리면 함께 준 내용도 바뀌지 않는다.
        self.assertEqual(
            self.read_data(), [{"text": "보고서", "done": False, "due": "2026-12-10"}]
        )

    def test_edit_due_invalid_number(self):
        self.run_cli("add", "보고서")
        for argv in (("edit", "2", "--due", "2026-12-31"), ("edit", "0", "--no-due")):
            with self.subTest(argv=argv):
                code, _, err = self.run_cli(*argv)
                self.assertEqual(code, 1)
                self.assertIn(f"{argv[1]}번 할 일이 없습니다", err)
        self.assertEqual(self.read_data(), [{"text": "보고서", "done": False}])

    def add_search_sample(self):
        """1 우유 사기(12-20), 2 Milk tea(12-05), 3 빵 사기, 4 우유 버리기(완료, 12-01)."""
        self.run_cli("add", "우유", "사기", "--due", "2026-12-20")
        self.run_cli("add", "Milk", "tea", "--due", "2026-12-05")
        self.run_cli("add", "빵", "사기")
        self.run_cli("add", "우유", "버리기", "--due", "2026-12-01")
        self.run_cli("done", "4")

    def test_list_search_match(self):
        self.add_search_sample()
        code, out, _ = self.run_cli("list", "--search", "사기")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(), "1. [ ] 우유 사기 (마감 2026-12-20)\n3. [ ] 빵 사기"
        )

    def test_list_search_ignores_case(self):
        self.add_search_sample()
        for word in ("milk", "MILK", "mIlK", "Tea"):
            with self.subTest(word=word):
                code, out, _ = self.run_cli("list", "--search", word)
                self.assertEqual(code, 0)
                self.assertEqual(out.strip(), "2. [ ] Milk tea (마감 2026-12-05)")

    def test_list_search_no_match(self):
        self.add_search_sample()
        code, out, _ = self.run_cli("list", "--search", "커피")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), '검색 "커피": 맞는 할 일이 없습니다.')
        # --all 이어도 같다.
        _, out, _ = self.run_cli("list", "--all", "--search", "커피")
        self.assertEqual(out.strip(), '검색 "커피": 맞는 할 일이 없습니다.')

    def test_list_search_on_empty_list(self):
        code, out, _ = self.run_cli("list", "--search", "우유")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "할 일이 없습니다.")

    def test_list_search_with_hidden(self):
        # 찾은 것 가운데 완료한 것만 숨기고, 숨긴 개수도 찾은 것 안에서 센다.
        self.add_search_sample()
        _, out, _ = self.run_cli("list", "--search", "우유")
        self.assertEqual(
            out.strip(),
            "1. [ ] 우유 사기 (마감 2026-12-20)\n"
            "(완료한 할 일 1개 숨김, 전부 보려면 list --all)",
        )

    def test_list_search_all_matches_hidden(self):
        self.add_search_sample()
        code, out, _ = self.run_cli("list", "--search", "버리기")
        self.assertEqual(code, 0)
        self.assertEqual(
            out.strip(),
            '검색 "버리기": 맞는 남은 할 일이 없습니다.\n'
            "(완료한 할 일 1개 숨김, 전부 보려면 list --all)",
        )

    def test_list_search_with_all(self):
        self.add_search_sample()
        _, out, _ = self.run_cli("list", "--all", "--search", "우유")
        self.assertEqual(
            out.strip(),
            "1. [ ] 우유 사기 (마감 2026-12-20)\n4. [x] 우유 버리기 (마감 2026-12-01)",
        )

    def test_list_search_with_sort_due_keeps_numbers(self):
        self.add_search_sample()
        self.run_cli("add", "우유", "주문", "--due", "2026-12-10")
        _, out, _ = self.run_cli("list", "--all", "--sort", "due", "--search", "우유")
        self.assertEqual(
            out.strip(),
            "4. [x] 우유 버리기 (마감 2026-12-01)\n"
            "5. [ ] 우유 주문 (마감 2026-12-10)\n"
            "1. [ ] 우유 사기 (마감 2026-12-20)",
        )
        # 보이는 번호 그대로 done 하면 그 항목이 완료된다.
        self.assertEqual(self.run_cli("done", "5")[1].strip(), "완료했습니다: 5. 우유 주문")

    def test_list_search_empty_word(self):
        self.add_search_sample()
        for word in ("", "   "):
            with self.subTest(word=word):
                code, out, err = self.run_cli("list", "--search", word)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                self.assertIn("검색어가 비어 있습니다", err)
        # 할 일이 없어도 빈 검색어는 오류다.
        Path("todos.json").unlink()
        code, _, err = self.run_cli("list", "--search", " ")
        self.assertEqual(code, 1)
        self.assertIn("검색어가 비어 있습니다", err)

    def test_list_search_strips_word(self):
        self.add_search_sample()
        _, out, _ = self.run_cli("list", "--search", "  빵 ")
        self.assertEqual(out.strip(), "3. [ ] 빵 사기")

    def test_edit_and_done_keep_due(self):
        self.run_cli("add", "하나", "--due", "2026-12-31")
        self.run_cli("edit", "1", "일")
        self.run_cli("done", "1")
        self.assertEqual(
            self.read_data(), [{"text": "일", "done": True, "due": "2026-12-31"}]
        )


if __name__ == "__main__":
    unittest.main()
