# AI2Word 浏览器扩展

在网页中选中一段回答，打开工具栏里的 AI2Word，选择模板后点击 **导出 Word**。文档保存在浏览器的下载位置。单篇导出不保留回答历史。扩展独立运行，无需桌面程序、后台服务或 API 密钥。

## 安装

从 [GitHub Releases](https://github.com/baimo0001/AI2Word/releases/latest) 下载 **AI2Word-WebExtension.zip**。这是已经构建好的 Manifest V3 扩展。GitHub 自动生成的 Source code 压缩包需要先按下文构建。

| 浏览器 | 安装步骤 |
| --- | --- |
| [Chrome](https://developer.chrome.com/docs/extensions/get-started/tutorial/hello-world#load-unpacked) | 解压到固定目录。打开 `chrome://extensions`，开启“开发者模式”，点“加载已解压的扩展程序”，选择含 `manifest.json` 的文件夹。 |
| [Edge](https://learn.microsoft.com/microsoft-edge/extensions-chromium/getting-started/extension-sideloading) | 解压到固定目录。打开 `edge://extensions`，开启“开发人员模式”，点“加载解压缩的扩展”，选择含 `manifest.json` 的文件夹。 |
| [macOS Safari 临时安装](https://developer.apple.com/documentation/safariservices/running-your-safari-web-extension) | 在 Safari 的“设置 → 高级”打开网页开发者功能，再到“开发者 → 添加临时扩展”，选择 ZIP 或解压后的文件夹，按照 Safari 提示授权。在“扩展”中启用 AI2Word。**退出 Safari 或满 24 小时后需重新加载**。 |

**Safari 用于开发的 Mac 应用**　也可以在 Apple 芯片 Mac 上下载 `AI2Word-Safari-macOS-arm64.zip`，解压后打开 `AI2Word for Safari.app`，在 Safari 扩展设置中启用。请保留应用。这个开发包只做了本地签名，未经 Apple 公证，需 Safari 允许未签名的扩展，重启 Safari 可能需要重新授权。如果系统不接受该应用，可在支持临时安装的 Safari 中使用通用 ZIP。本项目没有在浏览器商店或 App Store 上架，未提供 iPhone 或 iPad 安装包。

## 使用

- 打开扩展时优先读取当前页的选区。没有选区时，尝试在 ChatGPT、Claude、Gemini、DeepSeek 网页中提取最新回答。建议先等待回答生成完毕，再检查编辑区。网站改版、跨域框架、访问受限页面或站点授权设置都可能影响识别。可选中需要的部分后重新打开，或从网站复制 Markdown 再手动粘贴。
- 点击 **导入** 可读取本地 UTF-8 的 `.md`、`.markdown`、`.txt` 文件。**预览** 展示当前内容的大致版式，**编辑模板** 可调整字体、字号、行距、四边页边距及独立公式编号。快捷键为 Ctrl + Enter，Mac 也可用 ⌘ + Enter。
- 要整理多段内容，先逐条点 **加入合集**，最后切到 **合集**，选择模板并点 **导出合集**。支持撤销、移除和清空，连续重复内容会跳过。浏览器会为每次导出生成独立的文件。想更换版式，只要选择新模板再导出一次即可。
- 关闭弹窗会丢弃尚未加入合集的编辑内容。合集原文和模板偏好保存在本浏览器的 `storage.local`，与桌面版互相独立。清空合集不会删除下载的文件。卸载、切换浏览器配置、临时扩展到期或重装可能使已保存的内容不可用，请及时导出。存储配额不足时请先导出并分批整理。
- 支持 Markdown 标题、列表、表格、代码、粗斜体、普通网页链接、`$…$`、`$$…$$`、`\(…\)`、`\[…\]`。支持的数学表达式写入可编辑的 Word OMML。无法转换的 LaTeX 保留源码并提示。公式若只剩截图或纯文字，无法还原原有结构。可识别部分 KaTeX 和 MathML 容器中的 TeX 源。超长公式、复杂宏、跨行合并单元格和嵌套列表建议复核。
- 只尝试嵌入 Markdown 中的 Base64 PNG、JPEG、GIF（单图不超过 10 MiB 和 5,000 万像素）。未嵌入的图片会用文字标明。网页提取不会读取本地文件或下载外链图片。

## 权限与数据

| 权限 | 用途 |
| --- | --- |
| `activeTab` | 用户打开扩展时获得当前页的临时访问权限。 |
| `scripting` | 在当前标签页主框架中按需运行提取函数。 |
| `storage` | 在本机保存模板偏好和用户主动收集的回答。 |

没有常驻网页脚本、后台服务器、远程执行代码或剪贴板读取权限。不上传对话或发送统计。生成的 Word 文件可以包含普通超链接，打开链接会访问相应网站。合集内容以可读形式保存，处理敏感材料后请及时清空。

## 开发

需要 Node.js 22 以上和 Python 3.10 以上。构建脚本从 [桌面版模板](../ai2word/config.py) 读取默认值，只使用 Python 标准库。扩展在浏览器内使用 Marked、QuireKit 和 fflate 生成 DOCX。桌面版使用 Pandoc 和 python-docx，两者的公式覆盖、换行和分页可能不同。

```sh
cd extension
npm ci --ignore-scripts
npm run build
npm test
npx playwright install chromium webkit
npm run test:browser
```

加载 `extension/dist/AI2Word`，或使用 `extension/dist/AI2Word-WebExtension.zip`。可设置 `PYTHON` 指定构建使用的解释器。设置 `EDGE_PATH` 为 Microsoft Edge 可执行文件路径后，浏览器测试也会在 Edge 中运行。自动化浏览器使用临时配置，测试站点全部由内存中的合成页面提供。

在装有 macOS 命令行工具的 Mac 上，可运行下列命令构建开发版容器，或用系统的 WKWebExtension 验证扩展（测试需 macOS 15.4 及以上和相应 SDK）。

```sh
cd extension
bash safari/build.sh
swiftc -parse-as-library -target "$(uname -m)-apple-macos15.4" tests/WebExtensionTest.swift -o dist/test-webkit
dist/test-webkit "$PWD/dist/AI2Word"
```

要制作使用自己签名的应用，可在装有完整 Xcode 的 Mac 上执行 `xcrun safari-web-extension-packager "$PWD/dist/AI2Word" --macos-only --copy-resources --swift`，按 [Apple 的打包说明](https://developer.apple.com/documentation/safariservices/packaging-a-web-extension-for-safari) 配置自己的标识符与签名。

扩展发行包内含 `LICENSES.txt`，收录 AI2Word 和随包分发的依赖许可。
