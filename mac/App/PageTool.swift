import SwiftUI
import PDFKit
import UniformTypeIdentifiers

struct PageJob: Encodable {
    let source, preview: String
    let target: Int?
    let ranges: [String: [Double]]?
    let expected_hash: String?
}

struct PageProgress: Decodable {
    let trials, pages: Int
}

struct PageReport: Decodable {
    let status, message, source_hash, renderer: String
    let original_pages, pages, trials: Int
    let original, final: [String: String]
    let suggested: [String: [Double]]
    let enabled, hints: [String]
    let file: String?
    let verified: Bool
}

struct PageRange: Identifiable {
    let id, name, unit: String
    var enabled: Bool
    var low, high: String

    static let labels = [("line", "行距", "倍"), ("before", "段前", "磅"), ("after", "段后", "磅"),
                         ("margin", "页边距", "cm"), ("size", "字号", "磅")]

    var pair: [Double]? {
        func number(_ text: String) -> Double? {
            Double(text.trimmingCharacters(in: .whitespaces).replacingOccurrences(of: ",", with: "."))
        }
        guard let a = number(low), let b = number(high), a.isFinite, b.isFinite, a <= b else { return nil }
        return [a, b]
    }
}

@MainActor
final class PageTool: ObservableObject {
    unowned let workspace: Workspace
    @Published var source: URL?
    @Published var input: PageReport?
    @Published var result: PageReport?
    @Published var originalPDF: PDFDocument?
    @Published var finalPDF: PDFDocument?
    @Published var showResult = false
    @Published var target = ""
    @Published var rows: [PageRange] = []
    @Published var error: String?
    @Published var activity: String?
    @Published var stopping = false
    private var directory: URL?

    init(workspace: Workspace) { self.workspace = workspace }

    var busy: Bool { activity != nil }
    var document: PDFDocument? { showResult ? finalPDF : originalPDF }
    var validation: String? {
        guard let value = Int(target), (1...9999).contains(value) else { return "请输入 1 到 9999 的整数页数。" }
        if let row = rows.first(where: { $0.enabled && $0.pair == nil }) {
            return "\(row.name)需要两个数字，下限不能大于上限。"
        }
        if !rows.contains(where: \.enabled) && value != input?.pages { return "请至少勾选一个允许调整的参数。" }
        return nil
    }

    func choose() {
        guard !busy else { return }
        let panel = NSOpenPanel()
        panel.title = "选择要调整页数的 Word 文档"
        panel.allowedContentTypes = [UTType(filenameExtension: "docx") ?? .data]
        if panel.runModal() == .OK, let url = panel.url { inspect(url) }
    }

    func inspect(_ url: URL) {
        guard !busy else { return }
        guard url.isFileURL, url.pathExtension.lowercased() == "docx" else {
            error = "请拖入一份 .docx 文档。"
            return
        }
        source = url
        input = nil
        originalPDF = nil
        resetResult()
        run(url, target: nil, ranges: nil)
    }

    func resetResult() {
        error = nil
        showResult = false
        result = nil
        finalPDF = nil
    }

    func loadRanges() {
        guard let input else { return }
        rows = PageRange.labels.compactMap { key, name, unit in
            guard let bounds = input.suggested[key], bounds.count == 2 else { return nil }
            return PageRange(id: key, name: name, unit: unit, enabled: input.enabled.contains(key),
                             low: bounds[0].short, high: bounds[1].short)
        }
    }

    func optimize() {
        guard !busy, input != nil, let url = source, let goal = Int(target), validation == nil else { return }
        resetResult()
        var ranges: [String: [Double]] = [:]
        for row in rows where row.enabled { ranges[row.id] = row.pair }
        run(url, target: goal, ranges: ranges)
    }

    func stop() {
        guard busy, let directory else { return }
        do {
            try Data().write(to: directory.appendingPathComponent("cancel"))
            stopping = true
            activity = "正在停止…"
        } catch { self.error = error.localizedDescription }
    }

    private func run(_ url: URL, target goal: Int?, ranges: [String: [Double]]?) {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("AI2Word-\(UUID())")
        do {
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: false,
                                                     attributes: [.posixPermissions: 0o700])
        } catch {
            self.error = error.localizedDescription
            return
        }
        directory = dir
        stopping = false
        activity = goal == nil ? "正在渲染原文…" : "正在核对原文页数…"
        var request = Request("optimize")
        request.pageJob = PageJob(source: url.path, preview: dir.path, target: goal,
                                  ranges: ranges, expected_hash: input?.source_hash)
        workspace.perform(request, failure: { self.error = $0 }, progress: { event in
            guard !self.stopping else { return }
            self.activity = event.trials == 1 ? "原文 \(event.pages) 页，正在试排…"
                : "第 \(event.trials - 1) 次试排 · \(event.pages) 页"
        }) { reply in
            defer {
                self.activity = nil
                self.stopping = false
                self.directory = nil
                try? FileManager.default.removeItem(at: dir)
            }
            guard let report = reply?.pagination else { return }
            func pdf(_ name: String) -> PDFDocument? {
                guard let data = try? Data(contentsOf: dir.appendingPathComponent(name)) else { return nil }
                return PDFDocument(data: data)
            }
            if goal == nil {
                self.input = report
                self.target = String(max(1, report.pages - 1))
                self.originalPDF = pdf("original.pdf")
                self.loadRanges()
            } else if let file = report.file, report.verified {
                self.result = report
                self.finalPDF = pdf("result.pdf")
                self.showResult = true
                self.workspace.rememberCopy(URL(fileURLWithPath: file))
            } else {
                self.result = report
            }
            NSAccessibility.post(element: NSApplication.shared, notification: .announcementRequested,
                                 userInfo: [.announcement: report.message,
                                            .priority: NSAccessibilityPriorityLevel.high.rawValue])
        }
    }
}
