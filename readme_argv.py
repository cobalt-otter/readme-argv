"""Compare tagged literal command examples without invoking a shell."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shlex
import sys
from typing import Dict, List


ID = r"[A-Za-z0-9][A-Za-z0-9_.-]*"
MARKER = re.compile(r" {0,3}<!--[ \t]*argv:(" + ID + r")[ \t]*-->[ \t]*")
RESERVED = re.compile(r"[ \t]*<!--[ \t]*argv\b", re.IGNORECASE)
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
SHELLS = {"sh", "bash", "shell"}
OPTION = re.compile(r"--[a-zA-Z0-9][a-zA-Z0-9_-]*")
KEYWORDS = set("if then else elif fi for do done while until case esac in function select time coproc !".split())


@dataclass
class Example:
    location: str
    argv: List[str]


def read_utf8(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path}: invalid UTF-8 ({error.reason}). Save this file as UTF-8.") from error


def check_line(line: str) -> bool:
    """Validate one physical line. Return whether its last backslash joins lines."""
    quote = None
    word_start = True
    i = 0
    while i < len(line):
        ch = line[i]
        if quote == ch:
            quote = None
        elif quote == "'":
            pass
        elif ch == "\\":
            i += 1
            if i == len(line):
                if quote:
                    raise ValueError("line continuation must be unquoted")
                return True
            if quote and line[i] in "$`":
                raise ValueError("use single quotes for literal $ or backticks")
        elif ch in "$`":
            raise ValueError("shell expansion unsupported; single-quote literal text")
        elif not quote:
            if ch in "'\"":
                quote = ch
            elif ch in "|&;<>(){}*?[]~!" or (ch == "#" and word_start):
                raise ValueError(f"unsupported shell syntax {ch!r}; quote literal arguments")
        # For an escaped space, ch is the backslash and the word continues.
        word_start = not quote and ch in " \t"
        i += 1
    if quote:
        raise ValueError("unterminated quote; multiline quotes unsupported")
    return False


def normalize(argv, options):
    result = [argv[0]]
    for index, arg in enumerate(argv[1:], 1):
        if arg == "--":
            result.extend(argv[index:])
            break
        name, sep, value = arg.partition("=")
        if sep and name in options:
            result.extend([name, value])
        else:
            result.append(arg)
    return result


class CommandError(ValueError):
    def __init__(self, line, message):
        super().__init__(message)
        self.line = line


def parse_command(lines, first, options):
    start = None
    parts = []
    joining = False
    for number, line in enumerate(lines, first):
        if "\x00" in line:
            raise CommandError(number, "NUL is not valid in a command block")
        stripped = line.lstrip(" \t")
        if not stripped or stripped.startswith("#"):
            if joining or (stripped.startswith("#") and line.endswith("\\")):
                raise CommandError(number, "blank or comment line in continuation")
            continue
        if start is None:
            start = number
            line = re.sub(r"^\$[ \t]+", "", stripped)
            if not line or line.startswith("#"):
                raise CommandError(number, "expected a command after the prompt")
        elif not joining:
            raise CommandError(number, "multiple commands; use one marker per command")
        try:
            joining = check_line(line)
        except ValueError as error:
            raise CommandError(number, str(error)) from error
        parts.append(line[:-1] if joining else line)
    if joining:
        raise CommandError(number, "unfinished line continuation")
    argv = shlex.split("".join(parts), comments=False, posix=True)
    if not argv or not argv[0]:
        raise CommandError(start or first, "expected one nonempty command")
    if argv[0] in KEYWORDS or re.match(r"[a-zA-Z_][a-zA-Z0-9_]*\+?=", argv[0]):
        raise CommandError(start, "shell keywords and leading assignments unsupported")
    return start, normalize(argv, options)


def fence_end(lines, opening, run, path, tagged):
    """Find the closing line without silently losing a tag to a damaged fence."""
    close = re.compile(r" {0,3}" + run[0] + "{" + str(len(run)) + r",}[ \t]*")
    hidden = awaiting = nested = None
    for i in range(opening, len(lines)):
        line = lines[i]
        if close.fullmatch(line):
            if nested and line.lstrip(" ").startswith(nested[0]):
                raise ValueError(f"{path}:{opening} fence may hide {nested[1]}. "
                                 "Close it before the marker or use a longer outer fence.")
            return i
        if tagged:
            continue
        if awaiting and line.strip(" \t"):
            inner = FENCE.fullmatch(line)
            # A longer outer run or a different delimiter can safely show literal examples.
            if inner and inner[1].startswith(run) and inner[2].strip(" \t") in SHELLS:
                if not nested or len(inner[1]) < len(nested[0]):
                    nested = inner[1], awaiting
            awaiting = None
        if "<!--" in line and (marker := MARKER.fullmatch(line)):
            hidden = awaiting = f"{path}:{i + 1} [{marker[1]}]"
    if hidden:
        raise ValueError(f"{path}:{opening} unclosed fence hides {hidden}. Close it before the marker.")
    return len(lines)


def read_examples(path, options=()) -> Dict[str, Example]:
    lines = read_utf8(path).split("\n")
    examples = {}
    markers = {}
    pending = None
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if pending and not line.strip(" \t"):
            continue
        fence = FENCE.fullmatch(line)
        if fence and fence[1][0] == "`" and "`" in fence[2]:
            fence = None
        if not fence:
            if pending:
                raise ValueError(f"{path}:{markers[pending]} [{pending}] expected a fenced command")
            marker = MARKER.fullmatch(line)
            if marker:
                pending = marker[1]
                if pending in markers:
                    raise ValueError(f"{path}:{i} duplicate ID [{pending}] first marked at {path}:{markers[pending]}")
                markers[pending] = i
            elif RESERVED.match(line):
                raise ValueError(f"{path}:{i} malformed argv marker")
            continue

        run, info = fence.groups()
        opening = i
        i = fence_end(lines, opening, run, path, bool(pending))
        if pending:
            where = f"{path}:{opening} [{pending}]"
            if info.strip(" \t") not in SHELLS:
                raise ValueError(f"{where} use sh, bash or shell")
            if i == len(lines):
                raise ValueError(f"{where} unclosed fence")
            indent = fence.start(1)
            body = (row[min(indent, len(row) - len(row.lstrip(" "))):] for row in lines[opening:i])
            try:
                number, argv = parse_command(body, opening + 1, options)
            except CommandError as error:
                raise ValueError(f"{path}:{error.line} [{pending}] {error}") from error
            examples[pending] = Example(f"{path}:{number}", argv)
            pending = None
        i += 1
    if pending:
        raise ValueError(f"{path}:{markers[pending]} [{pending}] missing command fence")
    return examples


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def read_policy(path):
    source = read_utf8(path)
    try:
        data = json.loads(source, object_pairs_hook=unique_keys)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{path} invalid JSON: {error}") from error
    if not isinstance(data, dict) or set(data) != {"exceptions"} or not isinstance(data["exceptions"], list):
        raise ValueError(f"{path} expected an object containing only an exceptions array")
    rules = {}
    fields = {"id", "index", "left", "right", "platform", "reason"}
    for i, rule in enumerate(data["exceptions"]):
        where = f"{path} exceptions[{i}]"
        if not isinstance(rule, dict) or set(rule) != fields:
            raise ValueError(f"{where} expected exactly {', '.join(sorted(fields))}")
        if type(rule["index"]) is not int or rule["index"] < 0:
            raise ValueError(f"{where} index must be a nonnegative integer")
        for field in fields - {"index"}:
            value = rule[field]
            if not isinstance(value, str) or not value.strip() or re.search(r"[\ud800-\udfff]", value):
                raise ValueError(f"{where} {field} must be a nonblank Unicode string")
        if not re.fullmatch(ID, rule["id"]) or rule["left"] == rule["right"]:
            raise ValueError(f"{where} invalid ID or identical endpoints")
        key = rule["id"], rule["index"]
        if key in rules:
            raise ValueError(f"{where} duplicate exception for {key}")
        rules[key] = rule
    return rules


def compare(left_path, right_path, left, right, rules, policy_path):
    if not left and not right:
        raise ValueError(
            f"neither file contains tagged examples ({left_path}, {right_path}). "
            "Put <!-- argv:serve --> on its own line above a fenced sh command in both files."
        )
    paired = len(left.keys() & right.keys())
    used = set()
    problems = 0
    for name in sorted(left.keys() | right.keys()):
        a, b = left.get(name), right.get(name)
        if not a or not b:
            missing = right_path if a else left_path
            print(f"[{name}] present at {(a or b).location}, missing in {missing}")
            problems += 1
            continue
        for i in range(max(len(a.argv), len(b.argv))):
            x = a.argv[i] if i < len(a.argv) else None
            y = b.argv[i] if i < len(b.argv) else None
            if x == y:
                continue
            key = name, i
            rule = rules.get(key)
            details = (f"[{name}] argv[{i}] {a.location} expected {repr(x) if x is not None else '<missing>'}, "
                       f"{b.location} actual {repr(y) if y is not None else '<missing>'}")
            if rule and (x, y) == (rule["left"], rule["right"]):
                print(f"exception {details} ({rule['platform']!r}, {rule['reason']!r})")
                used.add(key)
            else:
                print(f"drift {details}")
                problems += 1
    for index, (name, i) in enumerate(rules):
        if (name, i) in used:
            continue
        print(f"stale exception [{name}] argv[{i}] in {policy_path} exceptions[{index}]. "
              "Check the index and both values, or remove the unused rule.")
        problems += 1
    exception_label = "exception" if len(used) == 1 else "exceptions"
    problem_label = "problem" if problems == 1 else "problems"
    print(f"{paired} paired, {len(used)} {exception_label} applied, {problems} {problem_label}")
    return int(problems > 0)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example\n  python3 readme_argv.py examples/en.md examples/zh.md\n\n"
               "Mark the same purpose in both files, one command per ID\n"
               "  <!-- argv:serve -->\n  ~~~sh\n  demo serve --port 8080\n  ~~~\n\n"
               "To compare --port=8080 with --port 8080, add --value-option=--port.\n\n"
               "Exit codes\n  0  Match after allowed exceptions\n"
               "  1  Drift, missing IDs or stale exceptions\n  2  Invalid input or usage",
    )
    parser.add_argument("left", metavar="LEFT.md", type=Path, help="expected examples")
    parser.add_argument("right", metavar="RIGHT.md", type=Path, help="translated examples")
    parser.add_argument("--policy", type=Path, action="append", default=[], metavar="FILE",
                        help="one JSON file with exact platform exceptions")
    parser.add_argument("--value-option", action="append", default=[], metavar="OPTION",
                        help="split a named --option=value (repeatable)")
    if len(sys.argv) == 1:
        parser.print_help(file=sys.stderr)
        return 2
    # A long option name passed as the next word would be parsed as a new flag.
    words = sys.argv[1:]
    if "--value-option" in words[:words.index("--") if "--" in words else None]:
        parser.error("join the option name with '=' as in --value-option=--port")
    args = parser.parse_args()
    if len(args.policy) > 1:
        parser.error("use --policy once. Combine the rules in one JSON exceptions array.")
    if not all(OPTION.fullmatch(opt) for opt in args.value_option):
        parser.error("use --value-option=--name for a long option")
    try:
        options = set(args.value_option)
        left = read_examples(args.left, options)
        right = read_examples(args.right, options)
        policy = args.policy[0] if args.policy else None
        rules = read_policy(policy) if policy else {}
        return compare(args.left, args.right, left, right, rules, policy)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    # A legacy output encoding must not turn a valid comparison into an input error.
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
