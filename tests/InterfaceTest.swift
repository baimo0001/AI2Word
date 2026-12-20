import SwiftUI
import ScreenCaptureKit
@MainActor
enum InterfaceTest {
    static func pause(_ ms: Int = 600) async { try? await Task.sleep(for: .milliseconds(ms)) }
    static func run(_ model: Workspace) async {
        for _ in 0..<50 { if model.current != nil && model.window != nil { break }; await pause(100) }
        guard let w = model.window else { print("NO WINDOW"); exit(1) }
        let dest = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SHOT_DIR"]!)
        func shot(_ name: String, window: NSWindow? = nil, tries: Int = 2) async {
            let w = window ?? w
            await pause()
            if #available(macOS 14.4, *), let windows = try? await SCShareableContent.currentProcess.windows,
               let owned = windows.first(where: { $0.windowID == w.windowNumber }) {
                let cfg = SCStreamConfiguration()
                cfg.width = Int(w.frame.width * w.backingScaleFactor)
                cfg.height = Int(w.frame.height * w.backingScaleFactor)
                cfg.showsCursor = false
                cfg.ignoreShadowsSingleWindow = true
                cfg.captureResolution = .best
                let filter = SCContentFilter(desktopIndependentWindow: owned)
                guard let picture = try? await SCScreenshotManager.captureImage(contentFilter: filter, configuration: cfg) else {
                   print("capture failed", name); if tries > 0 { await shot(name, window: w, tries: tries - 1) }; return
                }
                let bmp = NSBitmapImageRep(cgImage: picture)
                try! bmp.representation(using: .png, properties: [:])!.write(to: dest.appendingPathComponent(name + ".png"))
                print(w.windowNumber, name, w.frame)
            }
        }
        func size(_ width: CGFloat, _ height: CGFloat) {
            w.setFrame(CGRect(x: w.frame.minX, y: w.frame.maxY - height, width: width, height: height),
                       display: true, animate: false)
            w.center()
        }
        print("Loaded",model.current?.key ?? "-", model.notice?.detail ?? "-")
        NSApp.appearance = NSAppearance(named: .aqua)
        size(864,670)
        model.select("homework")
        await shot("home")
        model.select("paper")
        NSApp.appearance = NSAppearance(named: .darkAqua)
        await shot("dark")
        NSApp.appearance = NSAppearance(named: .aqua)
        model.editTemplate()
        await shot("editor")
        model.editing = nil
        model.select("exam")
        await shot("exam")
        model.select("finance")
        await shot("finance")
        model.select("homework")
        model.export(.append, draft: Draft(text:"# 第一题\n\n说明 $x^2$"))
        await pause()
        await shot("result")
        model.notice = nil
        if let fixture = ProcessInfo.processInfo.environment["AI2WORD_PAGE_FIXTURE"] {
            let url = dest.appendingPathComponent("传热实验记录-\(UUID().uuidString.prefix(4)).docx")
            try! FileManager.default.copyItem(at: URL(fileURLWithPath: fixture), to: url)
            model.oneMorePage()
            await pause()
            guard let window = NSApp.windows.first(where: { $0.title.contains("就差两行") })
            else { print("NO PAGINATION WINDOW"); exit(1) }
            window.setContentSize(.init(width: 880, height: 630))
            window.center()
            await shot("pages-open", window: window)
            model.importFile(url)
            let tool = model.pageTool
            for _ in 0..<300 { if !tool.busy { break }; await pause(100) }
            guard let info = tool.input, info.pages > 1, tool.originalPDF?.pageCount == info.pages
            else { print("INSPECT FAILED", tool.error ?? ""); exit(1) }
            await shot("pages-options", window: window)
            tool.optimize()
            await pause(1200)
            await shot("pages-running", window: window)
            for _ in 0..<1200 { if !tool.busy { break }; await pause(100) }
            guard let report = tool.result, report.verified, report.pages == info.pages - 1,
                  tool.finalPDF?.pageCount == report.pages, let file = report.file,
                  FileManager.default.fileExists(atPath: file)
            else { print("OPTIMIZE FAILED", tool.error ?? tool.result?.message ?? ""); exit(1) }
            await shot("pages-result", window: window)
            tool.showResult = false
            NSApp.appearance = NSAppearance(named: .darkAqua)
            await shot("pages-dark", window: window)
            NSApp.appearance = NSAppearance(named: .aqua)
            window.setContentSize(.init(width: 440, height: 540))
            tool.resetResult()
            await shot("pages-compact", window: window)
            tool.optimize()
            await pause(180)
            tool.stop()
            for _ in 0..<100 { if !tool.busy { break }; await pause(100) }
            guard !tool.busy, tool.error?.contains("停止") == true else { print("CANCEL FAILED"); exit(1) }
            window.close()
        }
        size(410,615)
        await shot("compact")
        model.compactPage = 1
        await shot("smallPreview")
        model.compactPage = 0
        model.textScale = 2
        await shot("large")
        NSApp.terminate(nil)
    }
}
