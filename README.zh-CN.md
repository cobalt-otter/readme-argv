# readme-argv

[English](README.md) · [设计取舍与同类工具](APPROACH.md) · [MIT 许可](LICENSE)

英文 README 已把端口改成 `8080`，中文版还写着 `8081`？给用途相同的命令标上同一个 ID，即使两篇文档的讲解顺序不同，也能查出端口、选项和文件名的变化。

工具只读取指定的本地 UTF-8 文件，逐个核对标记命令的参数。它不会运行示例命令、打开命令中提到的路径、联网或翻译正文。

## 快速开始

在解压后的项目根目录运行。只需 Python 3.9 或更高版本。[readme_argv.py](readme_argv.py) 是一个独立脚本，仅用标准库，离线即可运行。

**1. 找出三处错误。** 用英文原稿核对一份刻意保留了旧参数的中文示例。这一步会返回退出码 `1`。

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

**2. 复核修正版。** [zh.md](examples/zh.md) 已把导出选项改回 `--output`，文件名改回 `./out/report.txt`，端口改回 `8080`。中文版仍然先讲导出。下面的命令返回 `0`，输出 `2 paired, 0 exceptions applied, 0 problems`。

<!-- argv:check-fix -->

```sh
python3 readme_argv.py examples/en.md examples/zh.md
```

**3. 标记自己的示例。** 在两份 README 的对应命令上方各放一行相同的注释。每种用途分配一个独立 ID，每个标记代码块只放一条命令。

````markdown
<!-- argv:serve -->

```sh
demo serve --port 8080 --config './settings/dev file.json'
```
````

下面的命令可以直接核对本项目的两份 README。换成自己的路径即可检查其他文档，左边文件提供预期值。

<!-- argv:check-guides -->

```sh
python3 readme_argv.py README.md README.zh-CN.md
```

## 允许一处平台差异

Windows 示例的启动文件为 `./demo.cmd`，默认会与 `./demo.sh` 判为不同。[windows.json](examples/windows.json) 只允许 `serve` 的第 `0` 项发生这一处变化。如果端口也变了，或 `export` 出现其他差异，工具仍会报错。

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

所有字段必填。每个 ID 的每个位置只可声明一条规则。左右值必须非空且不同，还要写明平台和理由。平台标签只用于说明意图，不会切换解析语法或自动判断当前系统。调换文件、改动任一端的值，或原本的差异消失，都会使规则过期，检查失败。规则不支持通配符。

## 核对规则

- 在文档顶层单独写 `<!-- argv:serve -->`，允许空行，随后放置明确闭合、语言为 `sh`、`bash` 或 `shell` 的代码块。围栏至少使用三个反引号或波浪号，行首最多三个空格。ID 区分大小写，格式为 `[A-Za-z0-9][A-Za-z0-9_.-]*`。跳过未标记的代码块和正文。解析器只识别逐行标记，请把标记放在列表、引用和原始 HTML 容器之外。
- 支持开头的 `$ ` 提示符、空行、整行注释，以及引号外的反斜杠续行。使用 POSIX 风格的引号。带查询参数的网址和特殊字符建议用单引号包住。请移除行尾注释、输出、环境变量赋值、动态展开、通配表达式、管道、重定向和跨行引号。不解析 PowerShell 或 cmd.exe 语法。
- `argv[0]` 是可执行文件。参数顺序、重复项、大小写、引号中的空参数和路径拼写都会参与比较。行号指向命令首行。中间插入一个参数可能使后续多个位置都报差异。诊断会显示参数值，请用虚构数据替代密钥等敏感值。
- 默认区分 `--port=8080` 和 `--port 8080`。确认所写程序接受两种形式后，可追加 `--value-option=--port`。多个长选项可重复指定。工具会对所有标记示例生效，仅在独立的 `--` 之前按第一个 `=` 拆分已声明的选项。例外规则的位置以拆分后为准。工具无法判断目标程序如何解释参数。

| 退出码 | 含义 |
| --- | --- |
| `0` | 应用声明的例外后，所有标记命令一致。 |
| `1` | 参数有差异、某个 ID 只出现在一侧，或例外规则过期。 |
| `2` | 用法或输入有误，例如 ID 重复、标记命令超出支持范围、策略无效，或两边都没有标记示例。 |

## 测试

<!-- argv:tests -->

```sh
python3 -B -m unittest discover -s tests -v
```

验证环境为 macOS 27.2.1（arm64）和 CPython 3.9.6。Windows 启动文件名仅用作合成测试数据，未在 Windows 上运行。
