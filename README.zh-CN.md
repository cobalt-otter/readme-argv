# readme-argv

[English](README.md) · [设计取舍与同类工具](APPROACH.md) · [MITNC-1.0 许可证](LICENSE)

英文 README 已把端口改成 `8080`，中文版还写着 `8081`？给用途相同的命令标上同一个 ID，即使两篇文档的讲解顺序不同，也能查出端口、选项和文件名的变化。

工具只读取指定的本地 UTF-8 文件，逐个核对标记命令的参数。它不会运行示例命令、打开命令中提到的路径、联网或翻译正文。

## 快速开始

在项目根目录用 Python 3.9 或更高版本运行以下命令。检查工具只用标准库，离线即可运行。

**先核对一组正确的示例。** [en.md](examples/en.md) 先讲 `serve`，[zh.md](examples/zh.md) 先讲 `export`。按 ID 配对后，两条命令都能对上。

<!-- argv:check-fix -->

```sh
python3 readme_argv.py examples/en.md examples/zh.md
```

预期输出为 `2 paired, 0 exceptions applied, 0 problems`，退出码为 `0`。

**试着找出差异（可选）。** [drift.md](examples/drift.md) 刻意保留了三处错误。下面这条命令会返回 `1`，请单独运行，以免中断 CI。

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

最后一条 `drift` 指向原文第 8 行和译文第 15 行的 `serve` 命令。从启动程序 `argv[0]` 数起，端口是 `argv[3]`。原文写的是 `8080`，译文却是 `8081`。第一步使用的 [zh.md](examples/zh.md) 已修正端口，也把选项和文件名改回了 `--output` 和 `./out/report.txt`。

## 在自己的项目里使用

只需把 [readme_argv.py](readme_argv.py) 复制到项目根目录。将下面的 Markdown 连同注释和 `sh` 代码块一起粘贴到两份 README 中，再把两边的命令换成自己的示例。每种用途分配一个独立 ID，每个标记代码块只放一条命令。

````markdown
<!-- argv:serve -->

```sh
demo serve --port 8080 --config './settings/dev file.json'
```
````

在项目根目录运行下面的命令，按实际文件名替换路径。第一个文件是原文，提供预期值，第二个文件是译文。

<!-- argv:check-guides -->

```sh
python3 readme_argv.py README.md README.zh-CN.md
```

如果只标记了上面的示例，应看到 `1 paired`。在 readme-argv 仓库里运行则会看到 `5 paired`。在 CI 里也可以运行同一条命令，退出码非零时让任务失败。

## 允许一处平台差异

Windows 示例的启动文件为 `./demo.cmd`，默认会与 `./demo.sh` 判为不同。[windows.json](examples/windows.json) 只允许 `serve` 的第 `0` 项发生这一处变化。如果端口也变了，或 `export` 出现其他差异，工具仍会报错。

<!-- argv:check-platform -->

```sh
python3 readme_argv.py examples/en.md examples/platform.md --policy examples/windows.json
```

使用下面的策略后，输出的最后一行应为 `2 paired, 1 exception applied, 0 problems`。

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

`--policy` 只传一次，把全部规则放在同一个 `exceptions` 数组中。每个 ID 的每个位置只可声明一条规则。所有字段必填，`left` 和 `right` 必须非空且不同。平台标签只用于说明意图，不会切换解析语法或自动判断当前系统。调换文件、改动任一端的值，或原本的差异消失，都会使规则过期，检查失败。规则不支持通配符。

## 核对规则

- 在文档顶层单独写 `<!-- argv:serve -->`，允许空行，随后放置明确闭合、语言为 `sh`、`bash` 或 `shell` 的代码块。围栏至少使用三个反引号或波浪号，行首最多三个空格。ID 区分大小写，格式为 `[A-Za-z0-9][A-Za-z0-9_.-]*`。跳过未标记的代码块和正文。展示标记语法时请用更长的外层围栏。未闭合或有歧义的围栏遮住标记时，工具可能报输入错误。解析器只识别逐行标记，请把标记放在列表、引用和原始 HTML 容器之外。
- 支持开头的 `$ ` 提示符、空行、整行注释，以及引号外的反斜杠续行。使用 POSIX 风格的引号。带查询参数的网址和特殊字符建议用单引号包住。请移除行尾注释、输出、环境变量赋值、动态展开、通配表达式、管道、重定向和跨行引号。不解析 PowerShell 或 cmd.exe 语法。
- `argv[0]` 是可执行文件。参数顺序、重复项、大小写、引号中的空参数和路径拼写都会参与比较。`drift` 的行号指向命令首行。中间插入一个参数可能使后续多个位置都报差异。诊断会显示参数值，请用虚构数据替代密钥等敏感值。
- 默认区分 `--port=8080` 和 `--port 8080`。确认程序接受两种形式后，可在检查命令后追加 `--value-option=--port`。请保留等号，有多个长选项时可重复指定。工具会对所有标记示例生效，仅在独立的 `--` 之前按第一个 `=` 拆分已声明的选项。例外规则的位置以拆分后为准。工具无法判断目标程序如何解释参数。

## 按退出码排查

运行 `python3 readme_argv.py --help` 可查看用法和示例。

| 退出码 | 排查方法 |
| --- | --- |
| `0` | 应用例外后所有配对都一致。如果配对数偏少，请检查两边是否都漏了标记。 |
| `1` | 看到 `drift`，先修正第一处参数差异再复查。看到 `missing in`，核对 ID 的拼写和大小写。看到 `stale exception`，确认文件顺序并删除已过期的规则。 |
| `2` | 用法或输入有误。检查路径、UTF-8 编码和策略 JSON。标记应写在代码块起始行上方，每个 ID 在同一份文件中只用一次，多条命令要拆成单独标记的代码块。 |

## 测试

<!-- argv:tests -->

```sh
python3 -B -m unittest discover -s tests -v
```

验证环境为 macOS 27.2.1（arm64）和 CPython 3.9.6。Windows 启动文件名仅用作合成测试数据，未在 Windows 上运行。


## JSON 输出与输入上限（1.1.0）

加 `--format json` 可让 stdout 只输出一个 JSON 对象（含 `paired`、`exceptions_applied`、`problems` 和非匹配项 `items`），退出码仍为 `0`/`1`/`2`；输入错误仍为 stderr 且 stdout 为空。默认 `--format text` 的文本输出逐字节保持原格式。资源上限：单个 Markdown 文件最大 16 MiB，policy JSON 最大 1 MiB，单条命令参数最多 4096 个；超限按输入错误返回 2。
