import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from readme_argv import parse_command, read_examples, read_policy


ROOT = Path(__file__).resolve().parents[1]
RULE = dict(id="a", index=1, left="en", right="zh", platform="test", reason="test path")


def block(command, name="a"):
    return f"<!-- argv:{name} -->\n```sh\n{command}\n```\n"


class Files(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.left = self.folder / "en.md"
        self.right = self.folder / "zh.md"
        self.policy = self.folder / "policy.json"

    def write(self, left, right, rules=None):
        self.left.write_text(left, encoding="utf-8")
        self.right.write_text(right, encoding="utf-8")
        if rules is not None:
            self.policy.write_text(json.dumps({"exceptions": rules}), encoding="utf-8")

    def cli(self, code, *args, env=None):
        result = subprocess.run(
            [sys.executable, ROOT / "readme_argv.py", *args],
            capture_output=True, text=True, cwd=ROOT, timeout=10, env=env,
        )
        self.assertEqual(code, result.returncode, result)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout if code != 2 else result.stderr

    def test_ascii_output_preserves_drift_and_policy_exit_codes(self):
        self.write(block("demo en"), block("demo 中文"), [dict(RULE, right="中文")])
        for args, code in [((), 1), (("--policy", self.policy), 0)]:
            with self.subTest(code=code):
                output = self.cli(code, self.left, self.right, *args,
                                  env=dict(os.environ, PYTHONIOENCODING="ascii"))
                self.assertIn(r"actual '\u4e2d\u6587'", output)
                self.assertIn("1 paired", output)

    def test_help(self):
        output = self.cli(0, "--help")
        for text in ["python3 readme_argv.py examples/en.md examples/zh.md",
                     "0  Match", "1  Drift", "2  Invalid input"]:
            self.assertIn(text, output)

    def test_first_run_shows_how_to_mark_and_check_an_example(self):
        for output in [self.cli(2), self.cli(0, "--help")]:
            self.assertIn("<!-- argv:serve -->", output)
            self.assertIn("python3 readme_argv.py examples/en.md examples/zh.md", output)
            self.assertIn("--value-option=--port", output)
        self.write("# Setup", "# 安装")
        self.assertIn("<!-- argv:serve -->", self.cli(2, self.left, self.right))

    def test_wrong_value_option_separator_points_to_valid_form(self):
        self.write(block("demo --port=80"), block("demo --port 80"))
        error = self.cli(2, self.left, self.right, "--value-option", "--port")
        self.assertIn("--value-option=--port", error)
        self.cli(0, self.left, self.right, "--value-option=--port")

    def test_examples(self):
        en = "examples/en.md"
        self.assertIn("2 paired", self.cli(0, en, "examples/zh.md"))
        drift = self.cli(1, en, "examples/drift.md")
        for text in ["[serve] argv[3]", "en.md:8", "drift.md:15", "expected '8080'",
                     "actual '8081'", "--out", "./out/reports.txt", "3 problems"]:
            self.assertIn(text, drift)
        platform = "examples/platform.md"
        self.cli(1, en, platform)
        output = self.cli(0, en, platform, "--policy", "examples/windows.json")
        self.assertIn("1 exception applied, 0 problems", output)

    def test_markers_and_fences(self):
        outer = "````markdown\n" + block("ignored") + "````\n"
        example = "   <!-- argv:X_1.2-A -->\n\n   ~~~~ bash\n\n# 中文\n$ demo\n  ~~~~~\n"
        self.left.write_bytes(("\ufeff" + outer + example).replace("\n", "\r\n").encode())
        examples = read_examples(self.left)
        self.assertEqual(list(examples), ["X_1.2-A"])
        self.assertEqual(examples["X_1.2-A"].argv, ["demo"])

    def test_fence_indent_removed_before_joining(self):
        text = "<!-- argv:a -->\n  ~~~sh\n  demo ./re\\\n  port.txt\\\n   second\n  ~~~"
        self.left.write_text(text, encoding="utf-8")
        self.assertEqual(read_examples(self.left)["a"].argv, ["demo", "./report.txt", "second"])

    def test_invalid_examples(self):
        marker = "<!-- argv:a -->\n"
        for text in [
            marker, marker + "description\n" + block("demo"), block("a") + block("b"),
            block("demo", ""), block("demo", "需"), block("demo", "_test"), block("demo", "a b"),
            "<!-- argv :test -->", "<!-- argv:a --> extra", block(""), block("# comment"),
            block("demo 'a\x00b'"), block("# \x00\ndemo"),
            marker + "~~~\ndemo\n~~~", marker + "~~~js\ndemo\n~~~",
            marker + "~~~~sh\ndemo\n~~~", marker + "```sh\ndemo\n~~~",
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.left.write_text(text, encoding="utf-8")
                read_examples(self.left)

    def test_command_literals(self):
        lines = ["", "# skip", "$ demo --url 'https://example.invalid:83/?a&b' \\",
                 r''' "a b" '' c\ d '\$' '$HOME' '|' ''', "# end"]
        self.assertEqual(parse_command(lines, 9, ()), (11, [
            "demo", "--url", "https://example.invalid:83/?a&b", "a b", "", "c d", r"\$", "$HOME", "|"
        ]))
        self.assertEqual(parse_command(["demo te\\", "st"], 1, ())[1], ["demo", "test"])

    def test_unsupported_commands(self):
        for command in [
            "a|b", "a&&b", "a; b", "a > file", "a <input", "a `b`", "a $(b)", 'a "$HOME"',
            "a *", "a ~", "a {1,2}", "a # trailing", "x=foo demo", "if true", "a '",
            "a\nb", "a\\", "a \\\n# continued", 'a "one\\\ntwo"', "$ ", "'' a",
        ]:
            with self.subTest(command=command), self.assertRaises(ValueError):
                parse_command(command.split("\n"), 1, ())

    def test_never_invokes_examples(self):
        target = self.folder / "should-not-exist"
        for command, code in [(f"touch '{target}'", 0), (f"demo $(touch '{target}')", 2)]:
            self.write(block(command), block(command))
            self.cli(code, self.left, self.right)
            self.assertFalse(target.exists())

    def test_no_examples_and_missing_ids(self):
        self.write("plain", "普通文本")
        self.cli(2, self.left, self.right)
        self.write(block("demo"), "")
        self.cli(1, self.left, self.right)
        self.write(block("demo"), block("demo", "A"))
        output = self.cli(1, self.left, self.right)
        self.assertIn("[a]", output)
        self.assertIn("[A]", output)
        self.assertIn("0 paired", output)

    def test_option_splitting(self):
        self.write(block('demo --a=x=y --b='), block("demo --a x=y --b ''"))
        self.cli(1, self.left, self.right)
        opts = ["--value-option=--a", "--value-option=--b"]
        self.cli(0, self.left, self.right, *opts)
        self.cli(2, self.left, self.right, "--value-option=-a")
        self.write(block("demo -- --a=x"), block("demo -- --a x"))
        self.cli(1, self.left, self.right, *opts)

    def test_order_and_missing_argument(self):
        self.write(block("demo -x 1 -x 2 ''"), block("demo -x 2 -x 1"))
        output = self.cli(1, self.left, self.right)
        self.assertIn("3 problems", output)
        self.assertIn("<missing>", output)

    def test_rule_scope_and_staleness(self):
        args = ["--policy", self.policy]
        self.write(block("demo en en"), block("demo zh zh"), [RULE])
        output = self.cli(1, self.left, self.right, *args)
        self.assertTrue(output.rstrip().endswith("1 exception applied, 1 problem"), output)
        self.assertIn("stale exception", self.cli(1, self.right, self.left, *args))
        self.assertIn("stale exception", self.cli(1, self.left, self.left, *args))
        self.write(block("demo --opt=x en"), block("demo --opt x zh"), [dict(RULE, index=3)])
        self.cli(0, self.left, self.right, "--value-option=--opt", *args)
        self.write(block("demo en"), block("demo zh"), [dict(RULE, left="*")])
        self.cli(1, self.left, self.right, *args)

    def test_repeated_policy_cannot_silently_replace_a_rule_set(self):
        args = ["examples/en.md", "examples/platform.md"]
        self.policy.write_text('{"exceptions":[]}', encoding="utf-8")
        error = self.cli(2, *args, "--policy", self.policy, "--policy", "examples/windows.json")
        self.assertIn("--policy", error)
        self.assertIn("exceptions", error)

    def test_stale_rule_identifies_its_file_and_array_entry(self):
        self.write(block("demo en"), block("demo zh"), [RULE, dict(RULE, id="removed")])
        output = self.cli(1, self.left, self.right, "--policy", self.policy)
        self.assertIn("stale exception [removed]", output)
        self.assertIn("policy.json", output)
        self.assertIn("exceptions[1]", output)

    def test_policy_schema(self):
        for change in [dict(index=True), dict(index=-1), dict(index=1.0), dict(reason=" "),
                       dict(platform=None), dict(id="*"), dict(left="zh"), dict(extra="bad")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.write("", "", [dict(RULE, **change)])
                read_policy(self.policy)
        for raw in ["{", "[]", '{"exceptions":{} }', '{"exceptions":[{}]}',
                    '{"exceptions":[],"exceptions":[]}', json.dumps({"exceptions": [RULE, RULE]})]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.policy.write_text(raw, encoding="utf-8")
                read_policy(self.policy)

    def test_missing_or_invalid_file(self):
        self.cli(2, self.left, self.right)
        self.left.write_bytes(b"\xff")
        self.right.write_text(block("demo"), encoding="utf-8")
        message = self.cli(2, self.right, self.left)
        self.assertIn(str(self.left), message)
        self.assertIn("UTF-8", message)
        self.policy.write_bytes(b"\xff")
        message = self.cli(2, self.right, self.right, "--policy", self.policy)
        self.assertIn(str(self.policy), message)
        self.assertIn("UTF-8", message)


if __name__ == "__main__":
    unittest.main()
