"""JSON format, resource limit and CRLF compatibility tests."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import readme_argv

ROOT = Path(__file__).resolve().parents[1]


def doc(cmd):
    return f"Example\n\n<!-- argv:run -->\n```sh\n{cmd}\n```\n"


class V11Tests(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = readme_argv.main(list(args))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_text_matches_subprocess_original_and_json_has_clean_stdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "en.md"
            b = Path(tmp) / "zh.md"
            a.write_text(doc("demo --port 80 extra"), encoding="utf-8")
            b.write_text(doc("demo --port 81"), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-B", str(ROOT / "readme_argv.py"), str(a), str(b)],
                capture_output=True, text=True, timeout=20,
            )
            code, out, err = self.run_main(str(a), str(b))
            self.assertEqual((code, out, err), (proc.returncode, proc.stdout, proc.stderr))

            jcode, jout, jerr = self.run_main(str(a), str(b), "--format", "json")
            self.assertEqual(jcode, 1)
            self.assertEqual(jerr, "")
            data = json.loads(jout)
            self.assertEqual(data["problems"], 2)
            self.assertEqual(len(data["items"]), 2)
            self.assertTrue(all(item["status"] == "drift" for item in data["items"]))
            self.assertNotIn("_text_lines", data)

    def test_crlf_markdown_and_match_zero_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.md"
            b = Path(tmp) / "b.md"
            a.write_bytes(doc("demo serve").encode("utf-8").replace(b"\n", b"\r\n"))
            b.write_text(doc("demo serve"), encoding="utf-8")
            code, out, err = self.run_main(str(a), str(b), "--format", "json")
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["problems"], 0)

    def test_size_and_argument_count_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "small.txt"
            p.write_bytes(b"12345")
            with self.assertRaises(ValueError):
                readme_argv.read_utf8(p, limit=4)
            big = Path(tmp) / "big-policy.json"
            big.write_bytes(b'{"exceptions": []}' + b" " * (1024 * 1024))
            with self.assertRaises(ValueError):
                readme_argv.read_policy(big)
            with self.assertRaises(ValueError):
                readme_argv.parse_command(
                    ["demo " + " ".join(f"a{i}" for i in range(4096))], 1, set()
                )

    def test_invalid_input_json_format_still_stdout_empty_exit2(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.md"
            p.write_text("no tags here", encoding="utf-8")
            q = Path(tmp) / "bad2.md"
            q.write_text("no tags here", encoding="utf-8")
            code, out, err = self.run_main(str(p), str(q), "--format", "json")
            self.assertEqual(code, 2)
            self.assertEqual(out, "")
            self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
