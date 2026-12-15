from pathlib import Path
import tempfile
import unittest

from readme_argv import parse_command, read_examples


FIRST = "<!-- argv:first -->\n```sh\ndemo\n```\n"
SERVE = "<!-- argv:serve -->\n\n```sh\ndemo --port 8080\n```\n"


class Parsing(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "zh.md"

    def read(self, text):
        self.path.write_text(text, encoding="utf-8")
        return read_examples(self.path)

    def rejected(self, text, *details):
        with self.assertRaises(ValueError) as caught:
            self.read(text)
        for detail in details:
            self.assertIn(detail, str(caught.exception))

    def test_fence_hiding_marked_command(self):
        for opening, example in [
            ("~~~~text", SERVE),  # missing closing fence
            ("```js", SERVE),  # next command would close the earlier block
            ("   ~~~", SERVE.replace("```", "~~~~")),
        ]:
            with self.subTest(opening=opening):
                self.rejected(FIRST + opening + "\n" + example,
                              "zh.md:5", "zh.md:6", "[serve]", "fence")

    def test_untagged_examples_remain_literal(self):
        for body in [
            "````md\n" + SERVE + "````\n",
            "~~~md\n" + SERVE + "~~~\n",
            "```text\n<!-- argv:serve -->\n```\n",
            "```text\n<!-- argv:serve -->\nexplanation\n```sh\n```\n",
            "```text\nordinary untagged text",
        ]:
            with self.subTest(body=body):
                self.assertEqual(list(self.read(FIRST + body)), ["first"])

    def test_duplicate_id_points_to_both_markers(self):
        self.rejected(SERVE + SERVE, "zh.md:1", "zh.md:6", "duplicate", "[serve]")

    def test_command_error_points_to_offending_physical_line(self):
        for command, number, problem in [
            ("$ demo \\\n --port $PORT", 6, "expansion"),
            ("demo\nother", 6, "multiple commands"),
            ("demo \\", 5, "unfinished"),
            ("demo '", 5, "quote"),
            ("PORT=80 demo", 5, "assignment"),
            ("$ ", 5, "prompt"),
            ("demo\n# bad\x00", 6, "NUL"),
        ]:
            with self.subTest(command=command):
                self.rejected(f"<!-- argv:run -->\n```sh\n\n# 示例\n{command}\n```",
                              f"zh.md:{number}", "[run]", problem)

    def test_hash_after_escaped_space_is_part_of_filename(self):
        for space in [" ", "\t"]:
            command = "demo ./Report\\" + space + "#1.txt"
            with self.subTest(space=space):
                self.assertEqual(parse_command([command], 1, ())[1],
                                 ["demo", "./Report" + space + "#1.txt"])
                with self.assertRaises(ValueError):
                    parse_command(["demo ./Report\\\\" + space + "#1.txt"], 1, ())
