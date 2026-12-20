# AI2Word

将 AI 回答、网页选区或 Markdown 文件排成可编辑的 Word 文档。支持中文字体、分级标题、公式、表格、代码块和多条回答合集。浏览器扩展和桌面版都在本机转换，可以独立使用。桌面版还可以对现有 DOCX 使用「就差两行」，按指定页数重新试排并另存副本。

[下载桌面版 v1.1.0](https://github.com/baimo0001/AI2Word/releases/tag/v1.1.0) · [插件安装与使用](extension/README.md) · [试用 Markdown 示例](examples/一元线性回归.md) · [v1.0.0 验证记录](docs/验证记录.md) · [MIT 许可](LICENSE)

| 选择适合你的版本 | 下载与使用 |
| --- | --- |
| Chrome、Edge | [通用扩展 ZIP](https://github.com/baimo0001/AI2Word/releases/download/v1.0.0/AI2Word-WebExtension.zip) 解压后，在扩展管理页开启开发者模式，加载包含 `manifest.json` 的目录。 |
| Mac 上的 Safari | 在 Safari 开发者设置中临时添加上述通用 ZIP，或下载 [Safari 开发版容器](https://github.com/baimo0001/AI2Word/releases/download/v1.0.0/AI2Word-Safari-macOS-arm64.zip)（Apple 芯片，本地签名）。[安装条件与时限](extension/README.md#安装) |
| Apple 芯片 Mac 桌面版 | [桌面版 ZIP](https://github.com/baimo0001/AI2Word/releases/download/v1.1.0/AI2Word-macOS-arm64.zip) 解压后打开 AI2Word.app，支持全局快捷键、持续追加到同一份文档和「就差两行」。 |
| Windows、Linux 及其他源码用户 | 从下文的 [Python 运行说明](#用-python-运行) 开始。 |

<p align="center"><img src="docs/images/extension.png" width="29%" alt="插件中的单篇预览和四种模板"> <img src="docs/images/mac.png" width="69%" alt="桌面版 A4 模板预览和导出操作"></p>

## 就差两行 · OneMorePage

报告多出几行、实验记录的末页只剩一两条数据，或材料需要排到指定页数时，可以打开已有的 DOCX，让 AI2Word 在你设定的范围内试排。刚从 AI2Word 导出的文档和其他编辑器保存的 DOCX 都可以用。

### 从打开文档到保存副本

1. **准备排版环境。** 安装本机版 LibreOffice 和文档使用的字体。Mac 版会在系统或用户的「应用程序」目录中查找 LibreOffice。也可以设定 `AI2WORD_SOFFICE` 指向 `soffice` 的完整路径。[下载 LibreOffice](https://www.libreoffice.org/download/)
2. **打开 DOCX。** Mac 版从侧栏选「就差两行」，也可以按 **⌘⇧O** 或把单个 DOCX 拖进主窗口。Windows 和 Linux 的 Qt 界面从主窗口上方打开，也可以调入最近一次导出的文档。
3. **查看原文并输入目标。** 程序先渲染原文，显示实测页数、原有排版参数和可调整的范围。Mac 预览默认定位到原文末页。目标页数填写 `1` 到 `9999` 中的整数。
4. **设定范围。** 每行的勾选框控制该参数是否参与试排。学校要求沿用原始字号或页边距时，取消勾选对应选项。需要统一为固定值时，把上下限设成同一个数。
5. **点「优化并另存副本」。** 运行中会显示试排进度，可以随时停止。成功后可查看调整前后的参数，打开副本，并在 Mac 上切换原文和副本逐页对照。副本默认保存在原文旁，文件名加上 `_就差两行`，遇到同名文件会加序号。

### 可调整的参数

| 参数 | 可填写范围 | 输入步长 | 说明 |
| --- | --- | --- | --- |
| 行距 | 1–3 倍 | 0.01 倍 | 调整参与试排的正文段落的倍数行距。 |
| 段前、段后 | 各 0–72 磅 | 0.05 磅 | 两项可以分别勾选和设定。 |
| 页边距 | 0.8–5 厘米 | 0.01 厘米 | 同一范围分别应用于各节的四边。 |
| 正文字号 | 8–26 磅 | 0.5 磅 | 建议范围默认锁定字号，勾选后可调整。 |

AI2Word 使用本机 LibreOffice 把原文和每次试排的 DOCX 渲染成 PDF，以实际渲染页数来搜索排版方案。命中目标后，程序比对正文和 DOCX 各部件，再次渲染复核页数，通过后保存可继续编辑的 Word 副本。程序保护已识别的标题、表格内部格式、公式和手动分页。原文已经满足页数和所选范围时，可以直接使用原文。目标未命中时，结果区会显示本轮搜索最接近的页数，便于按文档要求调整范围后重试。

### 实测样例

用发布版试排一份传热实验记录。原文第 3 页有两条记录，副本把这两条排进了第 2 页。

| 项目 | 原文 | 副本 |
| --- | ---: | ---: |
| LibreOffice 渲染页数 | 3 | 2 |
| 正文字号 | 12 磅 | 12 磅 |
| 行距 | 1.50 倍 | 1.45 倍 |
| 段前 | 0 磅 | 0 磅 |
| 段后 | 6 磅 | 4.9 磅 |
| 页边距 | 2.54 厘米 | 2.54 厘米 |

准备提交 Word 文档时，可以直接用提交环境的 Word 和字体打开副本，检查末页和页数。关于分节、表格、分页符和校验规则的说明见[就差两行使用手册](docs/就差两行.md)。

## 在浏览器中使用

1. 选中网页内容后点击工具栏中的 AI2Word。要读取 ChatGPT、Claude、Gemini、DeepSeek 的最新回答，直接打开插件即可发起提取。
2. 检查文本，选择模板，点 **导出 Word**。插件也支持粘贴 Markdown 或导入文本文件。
3. 整理多段回答时，逐条点 **加入合集**，最后到 **合集** 一次导出。浏览器每次下载一个新的 DOCX。合集和模板保存在当前浏览器中，桌面版另行保存。

插件可独立安装。想保留弹窗中正在编辑的内容，可以先加入合集或导出。Safari 临时扩展可使用到浏览器退出或安装满 24 小时。[浏览器扩展文档](extension/README.md)

## 在 Mac 上使用

解压桌面版 ZIP，打开 **AI2Word.app**。应用面向 Apple 芯片 Mac（macOS 14 或更高版本），使用 SwiftUI 和 AppKit，内置 Python、Pandoc 和 python-docx。换版时先退出旧版，让新版接管快捷键和菜单栏入口。导出和合集可离线运行。

下载包采用本地签名，发行页附 `SHA256SUMS.txt`，可用 `shasum -a 256 AI2Word-macOS-arm64.zip` 核对。遇到 macOS 的开发者验证提示时，核对发行包后可按 Apple 的步骤完成单次授权。首次保存时，可按提示授权访问「下载」文件夹，或在 AI2Word 右上角更改保存位置。[Apple 的打开 App 说明](https://support.apple.com/zh-cn/102445)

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

**整理完合集后再到 Word 里精修。** 追加和重排会依据已收集的回答重新生成文档。原文件经过手动编辑或带有占用标记时，程序会另存基于已收集回答的「续编」，带有手动修改的原文件保留。移走了合集的 Word 文件时，可以在结束合集前用「重排合集」恢复。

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
- 用 Markdown 源码保留可编辑的数学和表格结构。遇到 Pandoc 转换不了的 LaTeX 命令，导出时会保留对应原文并显示提示。打印前可以检查自定义宏、超长公式和超宽表格的分页。
- 文字和图片均在本机处理。导入文件可包含同目录及子目录下的相对路径 PNG、JPEG、GIF，每张最多 10 MiB。剪贴板支持内嵌的同类图片。网页链接由本机默认程序打开。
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

Windows 可在 PowerShell 中运行以下命令。桌面界面可注册 **Ctrl + Alt + W** 和 **Ctrl + Alt + A**。Linux 桌面可以使用窗口按钮，也可以通过命令行导出。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.venv\Scripts\python.exe main.py
```

只使用脚本时，安装 `requirements.txt` 即可处理 Markdown 文件和标准输入。macOS 命令行通过系统 `pbpaste` 读取剪贴板。其他系统的剪贴板读取需要桌面依赖。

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

`export` 和 `append` 省略输入时读取剪贴板，输入位置用 `-` 表示从标准输入读取。用 `-o` 为新文件指定可用路径。`append --allow-repeat` 允许连续追加相同内容。模式名为 `homework`、`exam`、`paper` 和 `finance`。`python main.py settings` 可查看配置路径与当前值。命令行和桌面版默认共用活动合集和模板。可用环境变量 `AI2WORD_HOME` 指定独立的配置目录，用 `AI2WORD_PANDOC` 指定源码版的 Pandoc 可执行文件。

### 用命令行检查和试排 DOCX

准备好 LibreOffice 后，可以先检查原文，再按建议范围试排，也可以明确指定参数和输出路径。

```sh
python main.py optimize 报告.docx
python main.py optimize 报告.docx --pages 2
python main.py optimize 报告.docx --pages 2 --line 1.30 1.50 --after 2 6 -o 报告_两页.docx
```

`--pages` 指定目标页数。`--line`、`--before`、`--after`、`--margin` 和 `--size` 接收下限与上限。命令指定范围时，试排按列出的参数执行。结果以 JSON 返回，包含原文页数、结果页数、参数、状态和副本路径。各状态、退出码和参数单位见[命令行说明](docs/就差两行.md#命令行)。

## 开发和复验

```sh
python -m unittest discover -s tests -v
AI2WORD_TEST_COUNT=50 python -m unittest discover -s tests -v
```

测试使用临时目录和隔离的虚拟剪贴板。v1.1.0 在 Apple 芯片 Mac 上通过 25 项 Python 和 Qt 自动化测试，覆盖 50 条连续追加、重启恢复、手工修改保护、公式和表格结构、实际分页和副本校验。SwiftUI 界面测试覆盖打开 DOCX、试排、停止以及切换原文和副本预览。实例 Markdown 位于 `examples`。

重建 Mac 应用时，安装桌面依赖和 PyInstaller。Apple 芯片 Mac 请使用原生 arm64 的 Pandoc 可执行文件，部分 Python 包附带的 Pandoc 可能为 Intel 架构。本次构建使用 Pandoc 3.9、PyInstaller 6.22.3 与 PySide6 Essentials 6.10.3。

```sh
python -m pip install PyInstaller==6.22.3
AI2WORD_PANDOC=/path/to/pandoc PYTHON="$VIRTUAL_ENV/bin/python" bash mac/build.sh
```

生成的应用和 ZIP 位于 `build/dist/`。构建脚本还会在临时目录内校验签名并执行一次实际导出。浏览器扩展的构建与验证命令见 [扩展开发说明](extension/README.md#开发)。

## 开源许可

AI2Word 自有代码采用 [MIT 许可证](LICENSE)。第三方组件保留各自的许可。桌面版说明见 [mac/notices](mac/notices/NOTICE.txt)，随包分发的独立 Pandoc 3.9 可执行文件对应的[上游源码](https://github.com/baimo0001/AI2Word/releases/download/v1.1.0/pandoc-3.9-source.tar.gz)也随版本提供。浏览器扩展的依赖声明收录于压缩包中的 `LICENSES.txt`。
