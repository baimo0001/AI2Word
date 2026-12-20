# AI2Word

将 AI 回答、网页选区或 Markdown 文件排成可编辑的 Word 文档。支持中文字体、分级标题、公式、表格、代码块和多条回答合集。浏览器扩展和桌面版都在本机转换，可以独立使用。

[下载桌面版 v1.1.0](https://github.com/baimo0001/AI2Word/releases/tag/v1.1.0) · [插件安装与使用](extension/README.md) · [试用 Markdown 示例](examples/一元线性回归.md) · [测试范围](docs/验证记录.md) · [MIT 许可](LICENSE)

| 选择适合你的版本 | 下载与使用 |
| --- | --- |
| Chrome、Edge | [通用扩展 ZIP](https://github.com/baimo0001/AI2Word/releases/download/v1.0.0/AI2Word-WebExtension.zip) 解压后，在扩展管理页开启开发者模式，加载包含 `manifest.json` 的目录。 |
| Mac 上的 Safari | 在 Safari 开发者设置中临时添加上述通用 ZIP，或下载 [Safari 开发版容器](https://github.com/baimo0001/AI2Word/releases/download/v1.0.0/AI2Word-Safari-macOS-arm64.zip)（Apple 芯片，本地签名）。[安装条件与时限](extension/README.md#安装) |
| Apple 芯片 Mac 桌面版 | [桌面版 ZIP](https://github.com/baimo0001/AI2Word/releases/download/v1.1.0/AI2Word-macOS-arm64.zip) 解压后打开 AI2Word.app，支持全局快捷键、持续追加到同一份文档和「就差两行」。 |
| Windows、Linux 及其他源码用户 | 从下文的 [Python 运行说明](#用-python-运行) 开始。 |

<p align="center"><img src="docs/images/extension.png" width="29%" alt="插件中的单篇预览和四种模板"> <img src="docs/images/mac.png" width="69%" alt="桌面版 A4 模板预览和导出操作"></p>

## 就差两行 · OneMorePage

已有的 Word 文档多出几行时，打开 **就差两行**，选一份 `.docx`，设置目标页数和允许调整的范围。程序在本机用 LibreOffice 逐次渲染，找到恰好符合页数的方案后，再检查正文完整性并复核分页，另存可编辑的 Word 副本。默认保留字号。

Mac 上可以把 DOCX 直接拖到 AI2Word 窗口，切换原文和副本查看实际分页。此功能需要本机可用的 LibreOffice，Word 的分页可能因字体和排版引擎而不同。[使用说明、参数与测试方法](docs/就差两行.md)

## 在浏览器中使用

1. 选中网页内容后点击工具栏中的 AI2Word。在 ChatGPT、Claude、Gemini、DeepSeek 网页上，也可以不选文字，让插件尝试提取最新回答。
2. 检查文本，选择模板，点 **导出 Word**。若网页不支持直接提取，可以粘贴 Markdown 或导入文本文件。
3. 整理多段回答时，逐条点 **加入合集**，最后到 **合集** 一次导出。浏览器每次下载一个新的 DOCX。合集和模板保存在当前浏览器中，桌面版另行保存。

插件无需安装桌面版。关闭插件弹窗会丢弃尚未收集的编辑内容。Safari 临时扩展会在退出浏览器或 24 小时后移除，请及时导出。详情见 [浏览器扩展文档](extension/README.md)。

## 在 Mac 上使用

解压桌面版 ZIP，打开 **AI2Word.app**。应用采用 SwiftUI 和 AppKit，面向 Apple 芯片 Mac（macOS 14 或更高版本）。内置 Python、Pandoc 和 python-docx。请先退出旧版，避免快捷键被占用。导出和合集功能无需联网、登录、AI API 或额外安装依赖。应用使用本地签名，未做 Apple 公证。首次保存时，如果 macOS 询问是否允许访问“下载”文件夹，可以授权或在右上角更改保存位置。

1. 在侧栏选择模板。双击右侧 A4 纸样可放大或恢复整页，使用“编辑模板”对照纸样修改设置。窄窗口在“导出”和“预览”之间切换。纸样使用示例文字。
2. 在 ChatGPT、Claude、Gemini 或 DeepSeek 中复制回答。优先使用能保留 Markdown 源码的复制按钮。
3. 在原来的窗口直接按快捷键。也可以点 AI2Word 中的按钮，或用“粘贴编辑”或“导入文件”先修改内容。
4. 看到成功提示后，点“打开文档”或“打开文件夹”。默认保存到 `~/Downloads/AI2Word`。

| 想做什么 | Mac 全局快捷键 | 结果 |
|---|---|---|
| 单独保存一份 | **Control + Option + W** | 创建新的 DOCX，按内容标题和时间命名 |
| 整理多条回答 | **Control + Option + A** | 首次创建合集，以后每次更新同一份 DOCX |

关闭窗口后，AI2Word 会留在菜单栏中。单击方框中的 W 图标可重新打开、切换模板或退出。退出后快捷键停止工作。若其他程序占用快捷键，主窗口下方会给出提示，此时可直接用窗口或菜单栏。

### 整理一门课的开卷资料

先选“开卷考试”。复制第一题答案，按 **⌃⌥A**。再复制第二题，继续按 **⌃⌥A**。每次追加都会保存整个 Word 文件，关机重开后也能继续。没有标题的回答会自动加“第 1 题”等标题。连续追加同一段内容会提示并跳过。中途按 **⌃⌥W** 可以单独导出一条，不影响合集。

合集右侧的 **…** 菜单包含三项操作。

- **重排合集** 会把当前选中的模板应用到整份合集。平时只切换模板或修改设置，已有合集继续沿用创建时的版式。
- **撤销最后一条** 会移除最近一次追加的回答，至少保留一条。
- **结束合集** 会保留生成的 Word 文档并清除本机的合集记录。下次追加时会新建合集。每次只维护一份活动合集。

**建议整理完再到 Word 里精修。** 追加和重排会依据已收集的内容重新生成文档。若检测到原文件被手动修改或有占用标记，程序会另存“续编”，保留原文件。续编只包含已收集的回答，不会合入你在 Word 中手动补写的内容。若误移走了 Word 文件，可在结束合集前用“重排合集”恢复。

## 四种模板

| 模板 | 默认正文 | 行距 | 页边距 | 细节 |
|---|---|---|---|---|
| 课程作业 | 宋体，小四 12 磅 | 1.5 倍 | 四边 25.4 mm | 一级标题居中，正文首行缩进两字 |
| 开卷考试 | 宋体，五号 10.5 磅 | 单倍 | 四边 12.7 mm | 缩小段间距和表格留白 |
| 学术论文 | 宋体，12 磅 | 1.5 倍 | 左 30、右 25、上下 25.4 mm | 分级标题、独立公式编号、图题、三线表 |
| 金融研报 | 宋体，11 磅 | 1.25 倍 | 四边 22 mm | 黑色文字、左对齐标题、简洁表格 |

在右上角的“编辑模板”内可为四个模板分别调整中文字体、西文字体、标题字体、字号、行距、四边页边距和公式编号。字号按 0.5 磅递增。“恢复默认”后点击保存即可重置当前模板。预览使用示例内容，精确分页以本机 Word 和字体为准。打印前请按课程或学校要求核对。

## 桌面版输入与转换范围

- 标题用 `#`、`##` 或 `###`，列表用 `- ` 或 `1. `。Markdown 表格应有表头及下一行分隔符。代码块会保留缩进与内容。
- 行内公式可用 `$x^2$` 或 `\(x^2\)`，独立公式可用 `$$\frac{1}{2}$$` 或 `\[\frac{1}{2}\]`。支持的公式被写成可编辑的 Word OMML。论文模式给正文独立公式添加连续编号，行内公式和表格内公式不编号。
- 如果复制出来只剩显示文字或截图，原来的数学结构或表格结构可能已经丢失。请复制 Markdown 源码再尝试。Pandoc 无法转换的 LaTeX 命令会触发提示并保留原文。自定义宏、超长公式和超宽表格建议在打印前人工核对。
- 文字和图片均在本机处理。不会下载网络图片，无法读取的图片会有提示。导入文件可包含同目录及子目录下的相对路径 PNG、JPEG、GIF，每张最多 10 MiB。剪贴板不读取本地路径，支持内嵌的同类图片。网页链接点击后会由本机默认程序打开。
- 只有触发相应操作才读取剪贴板。单独导出不留回答历史。为支持重启后继续追加，当前合集的内容和嵌入图片会以可读的中间数据保存在 `~/Library/Application Support/AI2Word/collection.json`，模板设置在同目录的 `settings.json`。结束合集时移除前者。若将输出位置选在云同步目录，文件同步由该目录的服务管理。

## 用 Python 运行

macOS 14 及以上的源码启动会用 Xcode 命令行工具编译 mac/App 中的 SwiftUI 界面，首次运行需等待编译完成。打包版无需编译器。其他平台沿用 PySide6 界面。Mac 界面通过本机标准输入传送排版任务，继续使用原有设置和合集。详见 [界面设计](docs/界面设计.md)。

已打包的 Mac 应用可以直接用。下面适用于修改源码或在其他电脑自行运行的情况。测试使用 Python 3.12，建议先创建虚拟环境。首次用 pip 安装依赖通常需要联网，之后转换均在本地完成。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-desktop.txt
python main.py
```

只使用脚本时，安装 `requirements.txt` 即可处理 Markdown 文件和标准输入。macOS 命令行读取剪贴板使用系统 pbpaste。其他系统读取剪贴板需要桌面依赖。Windows 源码包含 Ctrl + Alt + W 和 Ctrl + Alt + A 注册逻辑，尚未在 Windows 实机验证。Linux 版源码可用窗口按钮和命令行。

```sh
python main.py export -m paper examples/一元线性回归.md -o 回归示例.docx
python main.py export -m homework
python main.py append -m exam
python main.py append
python main.py status
python main.py rebuild -m paper
python main.py undo
python main.py finish
```

`export` 和 `append` 省略输入时读取剪贴板，输入位置用 `-` 表示从标准输入读取。`-o` 为新文件指定路径，不覆盖已有文件。`append --allow-repeat` 允许连续追加相同内容。模式名为 `homework`、`exam`、`paper` 和 `finance`。`python main.py settings` 可查看配置路径与当前值。命令行和桌面版默认共用活动合集和模板。可用环境变量 `AI2WORD_HOME` 指定独立的配置目录，用 `AI2WORD_PANDOC` 指定源码版的 Pandoc 可执行文件。

## 开发和复验

```sh
python -m unittest discover -s tests -v
AI2WORD_TEST_COUNT=50 python -m unittest discover -s tests -v
```

测试使用临时目录和隔离的虚拟剪贴板。交付版已测试 50 条连续追加、重启恢复、手工修改保护、撤销、重排、重复检测、公式和表格结构。示例 Markdown 位于 `examples`。

重建 Mac 应用时，安装桌面依赖和 PyInstaller。Apple 芯片 Mac 请使用原生 arm64 的 Pandoc 可执行文件，部分 Python 包附带的 Pandoc 可能为 Intel 架构。本次构建使用 Pandoc 3.9、PyInstaller 6.22.3 与 PySide6 Essentials 6.10.3。

```sh
python -m pip install PyInstaller==6.22.3
AI2WORD_PANDOC=/path/to/pandoc PYTHON="$VIRTUAL_ENV/bin/python" bash mac/build.sh
```

生成的应用和 ZIP 位于 `build/dist/`。构建脚本还会在临时目录内校验签名并执行一次实际导出。浏览器扩展的构建与验证命令见 [扩展开发说明](extension/README.md#开发)。

## 开源许可

AI2Word 自有代码采用 [MIT 许可证](LICENSE)。第三方组件保留各自的许可。桌面版说明见 [mac/notices](mac/notices/NOTICE.txt)，随包分发的独立 Pandoc 3.9 可执行文件对应的[上游源码](https://github.com/baimo0001/AI2Word/releases/download/v1.1.0/pandoc-3.9-source.tar.gz)也随版本提供。浏览器扩展的依赖声明收录于压缩包中的 `LICENSES.txt`。
