// A single, isolated WebKit window/tab. Only the local synthetic document is exposed.
import AppKit
import WebKit

@MainActor final class TestWindow: NSObject, WKWebExtensionControllerDelegate, WKWebExtensionWindow {
    let tab = TestTab()
    func webExtensionController(_ controller: WKWebExtensionController,
        openWindowsFor context: WKWebExtensionContext) -> [any WKWebExtensionWindow] { [self] }
    func webExtensionController(_ controller: WKWebExtensionController,
        focusedWindowFor context: WKWebExtensionContext) -> (any WKWebExtensionWindow)? { self }
    func tabs(for context: WKWebExtensionContext) -> [any WKWebExtensionTab] { [tab] }
    func activeTab(for context: WKWebExtensionContext) -> (any WKWebExtensionTab)? { tab }
}

@MainActor final class TestTab: NSObject, WKWebExtensionTab {
    weak var owner: TestWindow?
    var view: WKWebView!
    func window(for context: WKWebExtensionContext) -> (any WKWebExtensionWindow)? { owner }
    func webView(for context: WKWebExtensionContext) -> WKWebView? { view }
}

@MainActor final class ExportProbe: NSObject, WKNavigationDelegate, WKDownloadDelegate {
    let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".docx")
    var complete = false

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void) {
        decisionHandler(navigationAction.shouldPerformDownload ? .download : .allow)
    }
    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }
    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse,
                  suggestedFilename: String, completionHandler: @escaping @MainActor (URL?) -> Void) {
        print("Download", suggestedFilename)
        completionHandler(suggestedFilename.hasSuffix(".docx") ? url : nil)
    }
    func downloadDidFinish(_ download: WKDownload) { complete = true }
}

@main struct BrowserTest {
    @MainActor static func main() async throws {
        _ = NSApplication.shared
        let folder = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true).absoluteURL
        let ext: WKWebExtension
        if folder.pathExtension == "appex", let bundle = Bundle(url: folder) {
            ext = try await WKWebExtension(appExtensionBundle: bundle)
        } else {
            ext = try await WKWebExtension(resourceBaseURL: folder)
        }
        print("Manifest", ext.manifestVersion, ext.requestedPermissions, ext.errors)
        guard ext.errors.isEmpty, ext.manifestVersion == 3 else { exit(1) }

        let controller = WKWebExtensionController(configuration: .nonPersistent())
        let host = TestWindow()
        controller.delegate = host
        let config = WKWebViewConfiguration()
        config.webExtensionController = controller
        let tab = host.tab
        tab.owner = host
        tab.view = WKWebView(frame: NSRect(x: 0, y: 0, width: 750, height: 560), configuration: config)
        let context = WKWebExtensionContext(for: ext)
        for p in ext.requestedPermissions { context.setPermissionStatus(.grantedExplicitly, for: p) }
        try controller.load(context)
        tab.view.loadHTMLString("""
        <article data-message-author-role="assistant"><h1>例题</h1><p>答案是 $x=5$</p><button>忽略</button></article>
        """, baseURL: URL(string: "https://chatgpt.com/example")!)
        for _ in 0..<100 where tab.view.isLoading { try await Task.sleep(for: .milliseconds(50)) }
        context.userGesturePerformed(in: tab)
        guard let popup = context.action(for: tab)?.popupWebView else { print("No popup"); exit(1) }
        popup.frame = NSRect(x: 0, y: 0, width: 416, height: 540)
        for _ in 0..<100 {
            if let ready = try? await popup.evaluateJavaScript("document.body?.dataset.ready === 'true'") as? Bool, ready { break }
            try await Task.sleep(for: .milliseconds(50))
        }
        print("WebKit extension", context.errors, "tab", tab.view.url?.absoluteString ?? "-", "popup", popup.url?.absoluteString ?? "-")
        let captured = try await popup.evaluateJavaScript("document.getElementById('editor').value") as? String
        print("Captured", captured ?? "")
        guard captured == "# 例题\n\n答案是 $x=5$" else {
            print(try await popup.evaluateJavaScript("document.body.innerText") as? String ?? "")
            exit(1)
        }
        _ = try await popup.evaluateJavaScript("document.querySelector('#add').click(); true")
        for _ in 0..<50 {
            if try await popup.evaluateJavaScript("document.querySelector('#count').textContent") as? String == "1" { break }
            try await Task.sleep(for: .milliseconds(50))
        }
        let result = try await popup.evaluateJavaScript("""
        document.querySelector('#switch').click();
        [document.querySelector('#count').textContent, document.querySelectorAll('math').length].join(',')
        """) as? String
        print("Saved, previewed:", result ?? "")
        guard result == "1,1", context.errors.isEmpty else { exit(1) }
        let probe = ExportProbe()
        popup.navigationDelegate = probe
        _ = try await popup.evaluateJavaScript("document.querySelector('#download').click(); true")
        for _ in 0..<100 where !probe.complete { try await Task.sleep(for: .milliseconds(50)) }
        guard probe.complete else { print("Missing DOCX"); exit(1) }
        defer { try? FileManager.default.removeItem(at: probe.url) }
        let unzip = Process()
        unzip.executableURL = URL(fileURLWithPath: "/usr/bin/unzip")
        unzip.arguments = ["-p", probe.url.path, "word/document.xml"]
        let pipe = Pipe()
        unzip.standardOutput = pipe
        try unzip.run()
        let xml = String(decoding: pipe.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
        guard xml.contains("<m:oMath "), xml.contains("例题") else { exit(1) }
        try controller.unload(context)
        withExtendedLifetime(host) {}
    }
}
