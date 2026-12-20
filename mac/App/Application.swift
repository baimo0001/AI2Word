import SwiftUI
import Carbon.HIToolbox

/// Only the two registered shortcuts are delivered. No input monitoring is needed.
@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate {
    let model = Workspace()
    private var registered = [EventHotKeyRef]()
    private var listener: EventHandlerRef?

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApplication.shared.setActivationPolicy(.regular)
        #if UI_TESTING
        Task { await InterfaceTest.run(model) }
        #else
        registerShortcuts()
        #endif
        model.load()
        NSApplication.shared.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { false }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        model.prepareToQuit()
    }

    func applicationWillTerminate(_ notification: Notification) {
        registered.forEach { UnregisterEventHotKey($0) }
        if let listener { RemoveEventHandler(listener) }
    }

    private func registerShortcuts() {
        var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        let target = GetApplicationEventTarget()
        let result = InstallEventHandler(target, { _, event, context in
            guard let event, let context else { return OSStatus(eventNotHandledErr) }
            var key = EventHotKeyID()
            let code = GetEventParameter(event, EventParamName(kEventParamDirectObject),
                                         EventParamType(typeEventHotKeyID), nil,
                                         MemoryLayout<EventHotKeyID>.size, nil, &key)
            guard code == noErr, key.signature == 0x41493257, (1...2).contains(key.id) else {
                return OSStatus(eventNotHandledErr)
            }
            let action: ClipboardAction = key.id == 1 ? .export : .append
            let model = Unmanaged<Workspace>.fromOpaque(context).takeUnretainedValue()
            DispatchQueue.main.async { model.fromClipboard(action) }
            return noErr
        }, 1, &spec, Unmanaged.passUnretained(model).toOpaque(), &listener)

        for (i, action) in ClipboardAction.allCases.enumerated() {
            let key = UInt32(action == .export ? kVK_ANSI_W : kVK_ANSI_A)
            let identifier = EventHotKeyID(signature: 0x41493257, id: UInt32(i + 1))
            var reference: EventHotKeyRef?
            if result == noErr, RegisterEventHotKey(key, UInt32(controlKey | optionKey),
                                                   identifier, target, 0, &reference) == noErr,
               let reference { registered.append(reference) }
            else { model.unavailable.insert(action) }
        }
    }
}

@main
struct AI2Word: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate

    init() {
        let args = CommandLine.arguments.dropFirst().filter { !$0.hasPrefix("-psn_") }
        if let first = args.first, first != "gui", !first.hasPrefix("-NS"), !first.hasPrefix("-Apple") {
            Engine.runCLI(Array(args))
        }
    }

    var body: some Scene {
        Window("文档排版", id: "workspace") {
            WorkspaceView().environmentObject(delegate.model)
        }
        .defaultSize(width: 864, height: 658)
        .windowResizability(.contentMinSize)
        .commands { AppCommands(model: delegate.model) }

        Window("就差两行", id: "onemorepage") {
            OneMorePageView(tool: delegate.model.pageTool).environmentObject(delegate.model)
        }
        .defaultSize(width: 880, height: 650)
        .windowResizability(.contentMinSize)

        MenuBarExtra {
            StatusMenu().environmentObject(delegate.model)
        } label: {
            Label("AI2Word", systemImage: "w.square")
        }
        .menuBarExtraStyle(.menu)
    }
}

struct TemplateCommands: View {
    @ObservedObject var model: Workspace
    var body: some View {
        ForEach(model.presets) { item in
            Button { model.select(item.key) } label: {
                if item.key == model.current?.key {
                    Label(item.label, systemImage: "checkmark")
                } else { Text(item.label) }
            }
        }
        Divider()
        Button("编辑当前模板…", action: model.editTemplate)
    }
}

struct ExportCommands: View {
    @ObservedObject var model: Workspace
    var body: some View {
        ForEach(ClipboardAction.allCases, id: \.self) { action in
            let shortcut = model.unavailable.contains(action) ? "" : "    \(action.shortcut)"
            Button("从剪贴板\(action.title)\(shortcut)") { model.fromClipboard(action) }
        }
        .disabled(!model.canExport)
    }
}

struct StatusMenu: View {
    @EnvironmentObject var model: Workspace
    var body: some View {
        Button("打开 AI2Word", action: model.reveal)
        Divider()
        ExportCommands(model: model)
        Button("粘贴编辑…", action: model.manual).disabled(!model.canExport)
        Button("导入文件…") { model.importFile() }.disabled(!model.canExport)
        Button("就差两行…") { model.oneMorePage() }
        Menu("排版模板") { TemplateCommands(model: model) }.disabled(!model.canExport)
        Divider()
        if let collection = model.collection {
            Button("打开当前合集（\(collection.count) 条）") { model.open(URL(fileURLWithPath: collection.file)) }
        }
        if let file = model.lastFile { Button("打开最近导出的文档") { model.open(file) } }
        Button("打开保存文件夹", action: model.openFolder)
        Divider()
        Button("退出 AI2Word") { NSApp.terminate(nil) }.keyboardShortcut("q")
    }
}

struct AppCommands: Commands {
    @ObservedObject var model: Workspace
    var body: some Commands {
        CommandGroup(replacing: .newItem) {
            Button("粘贴编辑…", action: model.manual).keyboardShortcut("n").disabled(!model.canExport)
            Button("导入文件…") { model.importFile() }.keyboardShortcut("o").disabled(!model.canExport)
            Button("就差两行…") { model.oneMorePage() }.keyboardShortcut("o", modifiers: [.command, .shift])
            Divider()
            ExportCommands(model: model)
            Button("打开最近导出的文档") { model.open(model.lastFile) }.disabled(model.lastFile == nil)
            Button("在访达中显示") {
                if let file = model.lastFile { NSWorkspace.shared.activateFileViewerSelecting([file]) }
            }.disabled(model.lastFile == nil)
            Divider()
            Button("打开保存文件夹", action: model.openFolder)
            Button("更改保存位置…", action: model.chooseFolder).disabled(!model.canExport)
        }
        CommandMenu("模板") {
            TemplateCommands(model: model).disabled(!model.canExport)
        }
        CommandMenu("合集") {
            Button("打开当前合集") {
                if let info = model.collection { model.open(URL(fileURLWithPath: info.file)) }
            }.disabled(model.collection == nil)
            Button("按当前模板重排合集", action: model.rebuild).disabled(!model.canManage)
            Button("撤销最后一条…") { model.confirm(.undo) }
                .disabled(!model.canManage || (model.collection?.count ?? 0) < 2)
            Divider()
            Button("结束合集…") { model.confirm(.finish) }.disabled(!model.canManage)
        }
        SidebarCommands()
        CommandGroup(after: .toolbar) {
            Button("放大预览") { model.adjustZoom(1) }.keyboardShortcut("+")
            Button("缩小预览") { model.adjustZoom(-1) }.keyboardShortcut("-")
            Button("显示整页") { model.zoom = nil }.keyboardShortcut("0")
            Divider()
            Button("放大界面文字") { model.textScale += 0.25 }
                .disabled(model.textScale >= 2)
            Button("缩小界面文字") { model.textScale -= 0.25 }
                .disabled(model.textScale <= 1)
            Button("恢复默认文字大小") { model.textScale = 1 }
        }
        CommandGroup(before: .windowArrangement) {
            Button("显示排版窗口", action: model.reveal)
        }
    }
}
