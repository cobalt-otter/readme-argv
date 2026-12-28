# readme-argv

[简体中文](README.zh-CN.md) · [How it works and related tools](APPROACH.md) · [MITNC-1.0](LICENSE)

Catch an outdated port, flag or filename in a translated README. Give each command a stable ID. The two files can teach the examples in different orders.

The checker reads local UTF-8 files, splits each marked command into literal arguments and shows the mismatched positions. It never runs the commands, opens the paths they mention, contacts a service or translates prose.

## Quick start

Run these commands from the repository root with Python 3.9 or later. The checker uses only the standard library and works offline.

**Check a matching pair.** [en.md](examples/en.md) starts with `serve` and [zh.md](examples/zh.md) starts with `export`. Both IDs match.

<!-- argv:check-fix -->

```sh
python3 readme_argv.py examples/en.md examples/zh.md
```

Expect `2 paired, 0 exceptions applied, 0 problems` and exit code `0`.

**Try a mismatch (optional).** [drift.md](examples/drift.md) contains three deliberate mistakes. Run this separately from CI because it exits with `1`.

<!-- argv:find-drift -->

```sh
python3 readme_argv.py examples/en.md examples/drift.md
```

```text
drift [export] argv[2] examples/en.md:16 expected '--output', examples/drift.md:8 actual '--out'
drift [export] argv[3] examples/en.md:16 expected './out/report.txt', examples/drift.md:8 actual './out/reports.txt'
drift [serve] argv[3] examples/en.md:8 expected '8080', examples/drift.md:15 actual '8081'
2 paired, 0 exceptions applied, 3 problems
```

The last `drift` points to the `serve` command on source line 8 and translation line 15. Counting the launcher as `argv[0]`, the port is `argv[3]`. The source expects `8080` but the translation says `8081`. The first check uses the corrected [zh.md](examples/zh.md), which also restores `--output` and `./out/report.txt`.

## Use it in your project

Copy just [readme_argv.py](readme_argv.py) to your project root. Paste this Markdown into both READMEs, including the comment and the `sh` fence. Use one ID per purpose and one command per block. Replace the demo command with your own in both files.

````markdown
<!-- argv:serve -->

```sh
demo serve --port 8080 --config './settings/dev file.json'
```
````

Run from your project root, with the source file first and its translation second. Change the paths to match your filenames.

<!-- argv:check-guides -->

```sh
python3 readme_argv.py README.md README.zh-CN.md
```

With just the example above, expect `1 paired`. Running this in readme-argv itself gives `5 paired`. You can use the same command in CI and fail the job on any nonzero exit.

## Allow one platform difference

The Windows example starts with `./demo.cmd`. Without a policy it differs from `./demo.sh`. [windows.json](examples/windows.json) accepts only this change at index `0` of `serve`. The check still catches a different port or an unexpected change in `export`.

<!-- argv:check-platform -->

```sh
python3 readme_argv.py examples/en.md examples/platform.md --policy examples/windows.json
```

With the policy below, the summary is `2 paired, 1 exception applied, 0 problems`.

```json
{
  "exceptions": [
    {
      "id": "serve",
      "index": 0,
      "left": "./demo.sh",
      "right": "./demo.cmd",
      "platform": "windows",
      "reason": "Use the Windows launcher suffix."
    }
  ]
}
```

Pass `--policy` once. Put all rules in one `exceptions` array, with at most one rule per ID and index. All fields are required. Use distinct nonblank literals for `left` and `right`. The platform label documents intent and never selects the OS or shell. Reversing the files, changing either value or removing the difference makes the rule stale and fails the check. There are no wildcards.

## Comparison rules

- Use top-level markers like `<!-- argv:serve -->` followed by optional blank lines and a closed `sh`, `bash` or `shell` fence. Use at least three backticks or tildes and up to three leading spaces. IDs are case-sensitive and match `[A-Za-z0-9][A-Za-z0-9_.-]*`. Untagged fences and prose are skipped. When showing a literal marked example, use a longer outer fence. An unclosed or ambiguous fence that hides a marker can cause an input error. Keep markers outside lists, blockquotes and raw HTML containers. The scanner handles a line-based Markdown subset.
- A leading `$ ` prompt, blank lines, whole-line comments and unquoted backslash continuations are supported. Use POSIX-style quoting. Put URLs with query strings and literal special characters in single quotes. Omit inline comments, output, environment assignments, shell expansions, globs, pipelines, redirections and multiline quotes. PowerShell and cmd.exe syntax are outside this grammar.
- The executable is `argv[0]`. Argument order, repetitions, case, empty quoted arguments and path spelling matter. Each `drift` points to the start of the command. Inserting a word can change several subsequent positions. Diagnostics show argument values, so use synthetic values for secrets.
- By default `--port=8080` differs from `--port 8080`. If your CLI accepts both, append `--value-option=--port` to the check. Keep the `=` and repeat the option for other long names as needed. The checker splits declared options at the first `=` before a standalone `--`, across all marked examples. Policy indices refer to the resulting positions. The checker cannot validate your program's option semantics.

## Troubleshooting

Run `python3 readme_argv.py --help` for usage and examples.

| Exit | What to check |
| --- | --- |
| `0` | All pairs match after allowed exceptions. If the count looks low, check for missing markers in both files. |
| `1` | For `drift`, fix the first differing argument and rerun. For `missing in`, check the ID spelling and case. For `stale exception`, check file order and remove obsolete rules. |
| `2` | Invalid input or usage. Check paths, UTF-8 encoding and policy JSON. Put markers above opening fences, use unique IDs per file and split multiple commands into separate marked blocks. |

## Tests

<!-- argv:tests -->

```sh
python3 -B -m unittest discover -s tests -v
```

Verified on macOS 27.2.1 (arm64) with CPython 3.9.6. The Windows launcher is synthetic test data. No Windows shell is required or tested.

本分支中本项目有权授权的原创材料使用 [MITNC-1.0](LICENSE)。已发布的旧版、第三方组件和单独标注许可的快照，均保留各自的原许可。


## JSON output and input bounds (1.1.0)

Pass `--format json` to emit a single JSON object on stdout (`paired`, `exceptions_applied`, `problems`, and non-matching `items`). Exit codes remain `0`/`1`/`2`; input errors still go to stderr with empty stdout. Default `--format text` output is byte-for-byte unchanged. Bounds: Markdown files up to 16 MiB, policy JSON up to 1 MiB, and at most 4,096 argv tokens per command; exceeding a bound exits `2` as an input error.
