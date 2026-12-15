from pathlib import Path
import subprocess
import sys
import unittest

from readme_argv import read_examples


ROOT = Path(__file__).resolve().parents[1]
GUIDES = ("README.md", "README.zh-CN.md")


class Guides(unittest.TestCase):
    def check_pair(self, left, right):
        result = subprocess.run(
            [sys.executable, "-B", "readme_argv.py", left, right],
            cwd=ROOT, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result)
        return result.stdout

    def test_first_check_succeeds_in_both_guides(self):
        for guide in GUIDES:
            with self.subTest(guide=guide):
                first = next(iter(read_examples(ROOT / guide).values())).argv
                # Only pass known sample paths to the checker. Never run arbitrary Markdown.
                self.assertEqual(first[:3], ["python3", "readme_argv.py", "examples/en.md"])
                self.assertIn(first[3:], (["examples/zh.md"], ["examples/drift.md"]))
                self.assertRegex(self.check_pair(*first[2:]), r"^2 paired\b")

    def test_guides_agree_on_all_five_commands(self):
        self.assertRegex(self.check_pair(*GUIDES), r"^5 paired\b")
