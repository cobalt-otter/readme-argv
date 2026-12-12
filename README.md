# readme-argv

[简体中文](README.zh-CN.md) · [How it works and related tools](APPROACH.md) · [MIT](LICENSE)

Catch an outdated port, flag or filename in a translated README. Give each command a stable ID. The two files can teach the examples in different orders.

The checker reads local UTF-8 files, splits each marked command into literal arguments and shows the mismatched positions. It never runs the commands, opens the paths they mention, contacts a service or translates prose.

## Quick start

From the unpacked repository, use Python 3.9 or later. The single file [readme_argv.py](readme_argv.py) uses only the standard library. No package install or network access is required.

**1. Find the three mistakes.** Compare the English source with a deliberately outdated Chinese example. This check exits with `1`.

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

**2. Check the corrected version.** In [zh.md](examples/zh.md), the export flag is `--output`, the filename is `./out/report.txt` and the port is `8080`. Export still comes first. This exits with `0` and reports `2 paired, 0 exceptions applied, 0 problems`.

<!-- argv:check-fix -->

```sh
python3 readme_argv.py examples/en.md examples/zh.md
```

**3. Mark your own examples.** Put the same standalone comment above the corresponding command in each README. Pick a different ID for every purpose. Each marked block contains one command.

````markdown
<!-- argv:serve -->

```sh
demo serve --port 8080 --config './settings/dev file.json'
```
````

Run this on the two READMEs in this repository, or substitute your own paths. The first file supplies the expected values.

<!-- argv:check-guides -->

```sh
python3 readme_argv.py README.md README.zh-CN.md
```

## Allow one platform difference

The Windows example starts with `./demo.cmd`. Without a policy it differs from `./demo.sh`. [windows.json](examples/windows.json) accepts only this change at index `0` of `serve`. The check still catches a different port or an unexpected change in `export`.

<!-- argv:check-platform -->

```sh
python3 readme_argv.py examples/en.md examples/platform.md --policy examples/windows.json
```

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

All fields are required. Supply one rule per ID and index, two distinct nonblank literals, a platform label and a reason. The label documents intent. It never selects the host OS or a shell. Reversing the files, changing either value or removing the difference makes the rule stale and fails the check. There are no wildcard rules.

## Comparison rules

- Use top-level markers like `<!-- argv:serve -->` followed by optional blank lines and a closed `sh`, `bash` or `shell` fence. Use at least three backticks or tildes and up to three leading spaces. IDs are case-sensitive and match `[A-Za-z0-9][A-Za-z0-9_.-]*`. Untagged fences and prose are skipped. Keep markers outside lists, blockquotes and raw HTML containers. The scanner handles a line-based Markdown subset.
- A leading `$ ` prompt, blank lines, whole-line comments and unquoted backslash continuations are supported. Use POSIX-style quoting. Put URLs with query strings and literal special characters in single quotes. Omit inline comments, output, environment assignments, shell expansions, globs, pipelines, redirections and multiline quotes. PowerShell and cmd.exe syntax are outside this grammar.
- The executable is `argv[0]`. Argument order, repetitions, case, empty quoted arguments and path spelling matter. Locations point to the first command line. Inserting a word can change several subsequent positions. Diagnostics show argument values, so use synthetic values for secrets.
- By default `--port=8080` differs from `--port 8080`. Add `--value-option=--port` only if your CLI accepts both. Repeat it for other long options. The checker splits declared options at the first `=` before a standalone `--`, across all marked examples. Policy indices refer to the resulting positions. The checker cannot validate your program's option semantics.

| Exit | Meaning |
| --- | --- |
| `0` | All marked commands agree after any declared exceptions. |
| `1` | Arguments differ, an ID occurs on only one side, or a rule is stale. |
| `2` | Usage or input error, including a duplicate ID, unsupported marked command, invalid policy or no examples in either file. |

## Tests

<!-- argv:tests -->

```sh
python3 -B -m unittest discover -s tests -v
```

Verified on macOS 27.2.1 (arm64) with CPython 3.9.6. The Windows launcher is synthetic test data. No Windows shell is required or tested.
