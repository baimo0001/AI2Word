// Local macOS container. Browser data stays inside the web extension.
import AppKit
import SafariServices

@main struct Host {
    @MainActor static func main() {
        let app = NSApplication.shared
        app.setActivationPolicy(.regular)
        app.activate(ignoringOtherApps: true)
        let welcome = NSAlert()
        welcome.messageText = "AI2Word for Safari"
        welcome.informativeText = """
        在 Safari 的“扩展”设置中勾选 AI2Word，选中网页内容后点击工具栏中的图标，即可导出 Word。

        此开发版使用本地签名。若列表中未显示扩展，可在 Safari 开发者设置中临时载入 AI2Word-WebExtension.zip。关闭此窗口不影响扩展运行。
        """
        welcome.addButton(withTitle: "打开 Safari 扩展设置")
        welcome.addButton(withTitle: "关闭")
        guard welcome.runModal() == .alertFirstButtonReturn else { return }
        SFSafariApplication.showPreferencesForExtension(withIdentifier: "com.github.baimo0001.ai2word.safari.extension") { error in
            DispatchQueue.main.async {
                if error != nil {
                    let info = NSAlert()
                    info.messageText = "未能打开扩展设置"
                    info.informativeText = "请打开 Safari 浏览器 → 设置 → 扩展。如果扩展未列出，可按项目说明使用通用 ZIP 临时加载。"
                    info.runModal()
                }
                NSApp.terminate(nil)
            }
        }
        app.run()
    }
}
