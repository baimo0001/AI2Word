import SwiftUI
import UniformTypeIdentifiers

enum ClipboardAction: String, CaseIterable {
    case export, append
    var title: String { self == .export ? "导出 Word" : "追加到合集" }
    var symbol: String { self == .export ? "square.and.arrow.down" : "plus.square.on.square" }
    var shortcut: String { self == .export ? "⌃⌥W" : "⌃⌥A" }
}

struct Notice: Identifiable {
    enum Kind { case success, warning, failure }
    let id = UUID()
    var title: String
    var detail = ""
    var kind = Kind.success
    var file: URL?
}

enum CollectionChange: String, Identifiable {
    case finish = "结束合集"
    case undo = "撤销最后一条"
    var id: Self { self }
    var message: String {
        self == .finish ? "保留 Word 文档，清除本机的追加记录。下次追加会创建新合集。"
                        : "最后追加的回答将从合集中移除，Word 文档也会更新。"
    }
}

struct Draft {
    var text = ""
    var file: URL?
    var isEmpty: Bool { text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
}

/// One serial queue preserves event order, including rapid hotkeys, format and folder changes.
@MainActor
final class Workspace: ObservableObject {
    @Published private(set) var settings: Settings?
    @Published private(set) var presets: [Template] = []
    @Published private(set) var collection: CollectionInfo?
    @Published private(set) var lastFile: URL?
    @Published private(set) var exporting = 0
    @Published private(set) var saving = false
    @Published var notice: Notice?
    @Published var editing: Template?
    @Published var editError: String?
    @Published var draft = Draft()
    @Published var showDraft = false
    @Published var draftError: String?
    @Published var change: CollectionChange?
    @Published var unavailable: Set<ClipboardAction> = []
    @Published var zoom: CGFloat? = nil
    @Published var compactPage = 0
    @Published var columns: NavigationSplitViewVisibility = .all
    @Published var textScale: CGFloat = 1

    weak var window: NSWindow?
    var openMainWindow: (() -> Void)?
    var openPageWindow: (() -> Void)?
    lazy var pageTool = PageTool(workspace: self)
    var fitScale: CGFloat = 0.65
    func adjustZoom(_ direction: Int) {
        let levels: [CGFloat] = [0.25, 0.33, 0.50, 0.67, 0.75, 1, 1.25, 1.5, 2, 2.5, 3]
        let base = zoom ?? fitScale
        let target = direction > 0 ? levels.first { $0 > base + 0.01 } : levels.last { $0 < base - 0.01 }
        if let target { zoom = target }
    }
    private let work = DispatchQueue(label: "com.ai2word.local.engine", qos: .userInitiated)
    private var pending = 0
    private var quitting = false
    private var loading = false
    private let popup = FeedbackPanel()

    var current: Template? { settings.flatMap { $0.templates[$0.mode] } }
    var sample: Template? { editing ?? current }
    var ready: Bool { settings != nil && !quitting }
    var canExport: Bool { ready && editing == nil && !showDraft && change == nil }
    var canManage: Bool { canExport && exporting == 0 && collection != nil }
    var outputURL: URL? { settings.map { URL(fileURLWithPath: $0.output, isDirectory: true) } }

    func load() {
        guard !loading else { return }
        loading = true
        perform(Request("load")) { reply in
            self.loading = false
            guard let reply else { return }
            self.settings = reply.settings
            self.presets = reply.presets ?? []
            self.syncCollection(reply)
        }
    }

    func refresh() {
        guard ready && !loading && pending == 0 else { return }
        perform(Request("status")) { if let reply = $0 { self.syncCollection(reply) } }
    }

    private func syncCollection(_ reply: Reply) {
        collection = reply.collection
        if let error = reply.collectionError { warn(error) }
    }

    func perform(_ request: Request, failure: ((String) -> Void)? = nil,
                 progress: ((PageProgress) -> Void)? = nil, finish: @escaping (Reply?) -> Void) {
        pending += 1
        // Independent page jobs never own the collection lock or block clipboard exports.
        let queue = request.pageJob == nil ? work : DispatchQueue.global(qos: .userInitiated)
        queue.async {
            let response = Result { try Engine.call(request) { event in
                DispatchQueue.main.async { progress?(event) }
            } }
            DispatchQueue.main.async {
                self.pending -= 1
                switch response {
                case .success(let reply): finish(reply)
                case .failure(let error):
                    if let failure { failure(error.localizedDescription) }
                    else { self.warn(error.localizedDescription) }
                    finish(nil)
                }
                if self.quitting && self.pending == 0 {
                    NSApp.reply(toApplicationShouldTerminate: true)
                }
            }
        }
    }

    func prepareToQuit() -> NSApplication.TerminateReply {
        pageTool.stop()
        guard pending > 0 else { return .terminateNow }
        quitting = true
        return .terminateLater
    }

    func select(_ key: String) {
        guard settings?.mode != key, editing == nil, settings?.templates[key] != nil else { return }
        settings?.mode = key
        perform(Request("save", mode: key)) { reply in
            if reply == nil && self.settings?.mode == key { self.load() }
        }
    }

    func editTemplate() {
        guard canExport else { return }
        reveal()
        columns = .all
        compactPage = 0
        editError = nil
        editing = current
    }

    func saveTemplate() {
        guard var value = editing, !saving else { return }
        for path in [\Template.font, \.heading, \.latin] {
            value[keyPath: path] = value[keyPath: path].trimmingCharacters(in: .whitespaces)
        }
        saving = true
        perform(Request("save", template: value), failure: { self.editError = $0 }) { reply in
            self.saving = false
            if reply != nil {
                self.settings?.templates[value.key] = value
                self.editing = nil
                self.compactPage = 0
            }
        }
    }

    func fromClipboard(_ action: ClipboardAction) {
        guard canExport, NSApp.modalWindow == nil, window?.attachedSheet == nil else {
            popup.show(Notice(title: "请先完成当前编辑或关闭对话框", kind: .warning))
            return
        }
        let text = Self.pasteboardText()
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            warn("剪贴板中没有文字。请先复制回答，或导入 Markdown 文件。")
            return
        }
        export(action, draft: Draft(text: text))
    }

    static func pasteboardText() -> String {
        let board = NSPasteboard.general
        for name in ["net.daringfireball.markdown", "org.commonmark.markdown", "text/markdown",
                     "public.markdown", "com.trolltech.anymime.text--markdown"] {
            if let data = board.data(forType: .init(name)), let value = String(data: data, encoding: .utf8),
               !value.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { return value }
        }
        return board.string(forType: .string) ?? ""
    }

    func export(_ action: ClipboardAction, draft: Draft) {
        guard !draft.isEmpty else { return }
        let manual = showDraft
        let request = Request(action.rawValue, mode: action == .export ? current?.key : nil,
                              text: draft.text, base: draft.file?.deletingLastPathComponent().path)
        if manual { draftError = nil }
        run(request, manual: manual)
    }

    func rebuild() { if canManage { run(Request("rebuild", mode: current?.key)) } }

    func confirm(_ operation: CollectionChange) {
        guard canManage else { return }
        reveal()
        change = operation
    }

    func apply(_ operation: CollectionChange) {
        change = nil
        guard canManage else { return }
        run(Request(operation == .finish ? "finish" : "undo"))
    }

    private func run(_ request: Request, manual: Bool = false) {
        guard ready else { return }
        notice = nil
        exporting += 1
        let background = !NSApp.isActive || window?.isVisible != true
        perform(request, failure: { error in
            if manual { self.draftError = error }
            else { self.warn(error, background: background) }
        }) { reply in
            self.exporting -= 1
            guard let reply else { return }
            if manual {
                self.showDraft = false
                self.draft = Draft()
            }
            self.collection = reply.collection
            guard let path = reply.result?.file ?? reply.finished else { return }
            let file = URL(fileURLWithPath: path)
            self.lastFile = file
            let count = reply.result?.count ?? 0
            let title: String
            switch request.action {
            case "finish": title = "合集已结束，文档已保留"
            case "undo": title = "已撤销，剩余 \(count) 条"
            case "rebuild": title = "已重排合集"
            case "append": title = "已追加到合集，共 \(count) 条"
            default: title = "已导出 Word"
            }
            var warnings = reply.result?.warnings ?? []
            if let error = reply.collectionError { warnings.append(error) }
            let detail = warnings.isEmpty ? file.lastPathComponent : warnings.joined(separator: "\n")
            self.notify(Notice(title: title, detail: detail, kind: warnings.isEmpty ? .success : .warning,
                               file: file), background: background)
        }
    }

    func manual() {
        guard canExport else { return }
        reveal()
        draftError = nil
        showDraft = true
    }

    func oneMorePage(_ file: URL? = nil) {
        openPageWindow?()
        NSApp.activate(ignoringOtherApps: true)
        if let file { pageTool.inspect(file) }
    }

    func rememberCopy(_ file: URL) { lastFile = file }

    func importFile(_ dropped: URL? = nil) {
        guard ready, editing == nil else { return }
        if let dropped, dropped.pathExtension.lowercased() == "docx" {
            oneMorePage(dropped)
            return
        }
        reveal()
        let url: URL
        if let dropped { url = dropped }
        else {
            let panel = NSOpenPanel()
            panel.title = "导入 Markdown 或文本"
            panel.allowedContentTypes = ["md", "markdown", "txt"].compactMap { UTType(filenameExtension: $0) }
            guard panel.runModal() == .OK, let path = panel.url else { return }
            url = path
        }
        do {
            guard url.isFileURL, ["md", "markdown", "txt"].contains(url.pathExtension.lowercased()) else {
                throw EngineError(message: "请使用 .md、.markdown 或 .txt 文件。")
            }
            var contents = try String(contentsOf: url, encoding: .utf8)
            if contents.first == "\u{feff}" { contents.removeFirst() }
            if !draft.isEmpty {
                let alert = NSAlert()
                alert.messageText = "替换正在编辑的内容？"
                alert.informativeText = "只会替换输入框中的文字，原文件会保留。"
                alert.addButton(withTitle: "取消")
                alert.addButton(withTitle: "替换")
                guard alert.runModal() == .alertSecondButtonReturn else { return }
            }
            draft = Draft(text: contents, file: url.resolvingSymlinksInPath())
            draftError = nil
            showDraft = true
        } catch {
            let message = "无法导入文件，请检查文件权限和 UTF-8 编码。\n\(error.localizedDescription)"
            if showDraft { draftError = message } else { warn(message) }
        }
    }

    func chooseFolder() {
        let panel = NSOpenPanel()
        panel.title = "选择新文档的保存位置"
        panel.prompt = "选择"
        panel.canChooseFiles = false
        panel.canChooseDirectories = true
        panel.canCreateDirectories = true
        panel.directoryURL = outputURL
        guard panel.runModal() == .OK, let url = panel.url else { return }
        perform(Request("save", output: url.path)) { reply in
            guard reply != nil else { return }
            self.settings?.output = url.path
            self.notify(Notice(title: "已更改保存位置", detail: self.collection == nil
                           ? url.path : "新文档保存到 \(url.path)，当前合集仍保存在原处。"))
        }
    }

    func openFolder() {
        guard let url = outputURL else { return }
        do {
            try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
            open(url)
        } catch { warn(error.localizedDescription) }
    }

    func open(_ url: URL?) {
        guard let url else { return }
        if !NSWorkspace.shared.open(url) { warn("无法打开「\(url.lastPathComponent)」，请检查文件位置。") }
    }

    func reveal() {
        if window?.isVisible != true { openMainWindow?() }
        if window?.isMiniaturized == true { window?.deminiaturize(nil) }
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    private func notify(_ value: Notice, background: Bool = false) {
        notice = value
        NSAccessibility.post(element: NSApplication.shared, notification: .announcementRequested,
                             userInfo: [.announcement: value.title, .priority: NSAccessibilityPriorityLevel.high.rawValue])
        if background || !NSApp.isActive || window?.isVisible != true { popup.show(value) }
    }

    private func warn(_ message: String, background: Bool = false) {
        notify(Notice(title: "请检查", detail: message, kind: .failure), background: background)
    }
}
