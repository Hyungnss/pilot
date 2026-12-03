import contextlib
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
            with self.assertRaises(ValueError):
                todo.mark_done(todos, n)

    def test_format_empty(self):
        self.assertEqual(todo.format_todos([]), "할 일이 없습니다.")

    def test_format_items(self):
        todos = [{"text": "a", "done": True}, {"text": "b", "done": False}]
        self.assertEqual(todo.format_todos(todos), "1. [x] a\n2. [ ] b")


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
        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "1. [x] 책 읽기\n2. [ ] 운동")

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


if __name__ == "__main__":
    unittest.main()
