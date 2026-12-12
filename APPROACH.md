# Choosing a check for translated commands

[English quick start](README.md) · [中文快速开始](README.zh-CN.md)

Suppose both READMEs contain `serve` and `export`. One translation teaches export first. The port in `serve` should still match, even if the launcher differs by platform. That is the case this tool targets. The comparison below covers the documented workflows reviewed on 2026-12-12. Custom extensions can change what these tools do.

| Existing workflow | When to use it | What would still need to be added for this case |
| --- | --- | --- |
| [DocDrift Guard](https://github.com/liadmark/docdrift-guard/blob/b219e6a0f3351e965663c65bbe29b5e20506de65/README.md#limitations) | Check headings, links, long flags and normalized fenced blocks across translations offline. | Its documented alignment uses block order. Stable command IDs and an exact exception for just one argument let authors reorder examples without excluding an entire language. |
| [markdownlint in VS Code](https://marketplace.visualstudio.com/items?itemName=DavidAnson.vscode-markdownlint) and [MD040](https://github.com/DavidAnson/markdownlint/blob/main/doc/Rules.md#md040---fenced-code-blocks-should-have-a-language-specified) | Find formatting issues and missing fence languages in the editor. | Pair examples from a second file and check their argument values. A correctly labeled block can still use the wrong port. |
| [Shell Doctest](https://github.com/vaab/docshtest) and [trycmd](https://docs.rs/trycmd/latest/trycmd/) | Run documented commands and verify output or snapshots when the environment is available. | Compare the documented invocations without installing or launching the program. Two different invocations can print the same output. |
| [Docusaurus i18n](https://docusaurus.io/docs/i18n/tutorial#translate-the-docs) | Organize translated Markdown in locale and version directories. | Add a separate check for matching example IDs and arguments in two files. |
| [readme-lies](https://github.com/beausome/readme-lies) | Statically check references to files and scripts against repository contents. | Compare two translations even when both filenames exist, or neither demo file exists. |

## How the comparison works

1. Mark a single purpose with the same ID in both files. The standalone HTML comment keeps the fence language plain. This works with [GitHub's language labels](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-and-highlighting-code-blocks) and avoids adding metadata to a fence subject to MD040's `language_only` setting.
2. Read a narrow subset of [CommonMark fences](https://spec.commonmark.org/0.31.2/#fenced-code-blocks). A longer outer fence can show literal Markdown without activating the tags inside it. A marked fence must close explicitly so a typo cannot swallow later examples unnoticed.
3. Handle a leading prompt and unquoted backslash continuations. [Google's documentation style guide](https://developers.google.com/style/code-syntax) illustrates how prompts and wrapping vary by environment. [Bash](https://www.gnu.org/software/bash/manual/bash.pdf#page=12) removes a continued newline. [PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing#handling-special-characters) uses different escaping rules. A platform label never switches the tokenizer.
4. Split the supported literal syntax with [Python shlex](https://docs.python.org/3/library/shlex.html#shlex.split) in POSIX mode. Compare ordered arguments. Some parsers, including [argparse](https://docs.python.org/3/library/argparse.html#option-value-syntax), accept both `--name=value` and `--name value`. Only opt in when that is true for the documented command.
5. Treat each allowed change as a directional pair of literal values at one index. An unused rule is a finding. This makes platform assumptions reviewable when a command changes.

## 范围与取舍

最接近的 DocDrift Guard 已能离线比较代码块和长选项，但文档说明它按代码块出现顺序配对。若英文先讲启动，中文先讲导出，按用途 ID 配对就能单独检查启动端口。平台规则只允许某个位置从一个指定值变成另一个指定值，其他参数继续核对。规则过期也会报错。

markdownlint 适合查 Markdown 写法，CLI doctest 适合实际运行示例并验证输出，Docusaurus i18n 负责组织各语言文档。需要验证文件在仓库中是否存在时，可以考虑 readme-lies。上表链接可直接查阅各工具的适用范围。
