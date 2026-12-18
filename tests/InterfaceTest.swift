import SwiftUI
import ScreenCaptureKit
@MainActor
enum InterfaceTest {
    static func pause(_ ms: Int = 600) async { try? await Task.sleep(for: .milliseconds(ms)) }
    static func run(_ model: Workspace) async {
        for _ in 0..<50 { if model.current != nil && model.window != nil { break }; await pause(100) }
        guard let w = model.window else { print("NO WINDOW"); exit(1) }
        let dest = URL(fileURLWithPath: ProcessInfo.processInfo.environment["SHOT_DIR"]!)
        func shot(_ name: String, tries: Int = 2) async {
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
                   print("capture failed", name); if tries > 0 { await shot(name, tries: tries - 1) }; return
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
