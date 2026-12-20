import SwiftUI

struct WorkspaceView: View {
    @EnvironmentObject private var model: Workspace
    @Environment(\.openWindow) private var openWindow
    @Environment(\.scenePhase) private var phase
    @LocalState private var narrow = false
    @LocalState private var dropping = false

    var body: some View {
        Group {
            if let template = model.sample {
                if narrow { compact(template) } else { regular(template) }
            } else if let notice = model.notice {
                ContentUnavailableView {
                    Label("暂时无法载入模板", systemImage: "exclamationmark.triangle")
                } description: {
                    Text(notice.detail).textSelection(.enabled)
                } actions: { Button("重试", action: model.load) }
            } else { ProgressView("正在载入模板…").frame(maxWidth: .infinity, maxHeight: .infinity) }
        }
        .environment(\.interfaceSize, model.textScale)
        .frame(minWidth: 390, minHeight: 448)
        .background {
            WindowObserver { window in
                model.window = window
                model.openMainWindow = { openWindow(id: "workspace") }
                model.openPageWindow = { openWindow(id: "onemorepage") }
            }
            GeometryReader { proxy in
                Color.clear.onChange(of: proxy.size.width, initial: true) { _, width in
                    narrow = width < 735
                }
            }
        }
        .onChange(of: phase) { _, phase in if phase == .active { model.refresh() } }
        .sheet(isPresented: $model.showDraft) {
            MarkdownEditor().environmentObject(model).environment(\.interfaceSize, model.textScale)
        }
        .alert("\(model.change?.rawValue ?? "")？", isPresented: Binding(
            get: { model.change != nil }, set: { if !$0 { model.change = nil } }
        ), presenting: model.change) { change in
            Button("取消", role: .cancel) {}
            Button(change.rawValue, role: .destructive) { model.apply(change) }
        } message: { change in Text(change.message) }
        .dropDestination(for: URL.self) { urls, _ in
            guard model.canExport, urls.count == 1, let url = urls.first else { return false }
            model.importFile(url)
            return true
        } isTargeted: { dropping = $0 }
        .overlay {
            if dropping && model.canExport {
                Label("导入文字或优化 Word 页数", systemImage: "square.and.arrow.down")
                    .font(.title3).padding(24).background(.regularMaterial, in: .rect(cornerRadius: 20))
                    .allowsHitTesting(false)
            }
        }
    }

    @ViewBuilder private var options: some View {
        if let template = model.editing {
            // SwiftUI can refresh child bindings while dismissing the editor.
            TemplateEditor(template: Binding(get: { model.editing ?? template }, set: { value in
                if model.editing != nil { model.editing = value }
            }))
        } else {
            Controls(compact: narrow)
        }
    }

    private func regular(_ t: Template) -> some View {
        NavigationSplitView(columnVisibility: $model.columns) {
            options
                .navigationSplitViewColumnWidth(min: 255, ideal: 288, max: 410)
        } detail: {
            VStack(spacing: 0) {
                ResultBar()
                PreviewCanvas(template: t)
            }
            .background(Color.canvas.ignoresSafeArea())
            .navigationTitle(t.label)
            .navigationSubtitle("A4 版式示例")
            .toolbar {
                ToolbarItemGroup(placement: .automatic) { ZoomControls() }
                ToolbarItemGroup(placement: .primaryAction) {
                    Button(action: model.editTemplate) {
                        Label("编辑模板", systemImage: "slider.horizontal.3").labelStyle(.titleAndIcon)
                    }.help("编辑当前模板").disabled(model.editing != nil)
                    FolderMenu()
                }
            }
        }
        .navigationSplitViewStyle(.balanced)
    }

    private func compact(_ t: Template) -> some View {
        VStack(spacing: 0) {
            ResultBar()
            if model.compactPage == 0 { options }
            else {
                PreviewCanvas(template: t)
                    .background(Color.canvas)
            }
        }
        .navigationTitle(model.editing == nil ? "文档排版" : "编辑模板")
        .toolbar {
            ToolbarItem(placement: .principal) {
                Picker("视图", selection: $model.compactPage) {
                    Text(model.editing == nil ? "导出" : "设置").tag(0)
                    Text("预览").tag(1)
                }.labelsHidden().pickerStyle(.segmented).fixedSize()
            }
            ToolbarItem(placement: .primaryAction) {
                if model.compactPage == 1 {
                    Menu { ZoomControls() } label: { Label("缩放", systemImage: "plus.magnifyingglass") }
                }
            }
        }
    }
}

private struct WindowObserver: NSViewRepresentable {
    var receive: (NSWindow) -> Void
    func makeNSView(context: Context) -> Reader {
        let view = Reader()
        view.receive = receive
        return view
    }
    func updateNSView(_ nsView: Reader, context: Context) { nsView.receive = receive }
    final class Reader: NSView {
        var receive: ((NSWindow) -> Void)?
        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            if let window { DispatchQueue.main.async { self.receive?(window) } }
        }
    }
}

private struct ZoomControls: View {
    @EnvironmentObject private var model: Workspace
    var body: some View {
        Button { model.adjustZoom(-1) } label: { Label("缩小", systemImage: "minus.magnifyingglass") }
            .help("缩小预览").disabled((model.zoom ?? 1) <= 0.25)
        Button { model.zoom = nil } label: {
            Label("显示整页", systemImage: "arrow.up.left.and.down.right.magnifyingglass")
        }.help("显示整页")
        Button { model.adjustZoom(1) } label: { Label("放大", systemImage: "plus.magnifyingglass") }
            .help("放大预览").disabled((model.zoom ?? 1) >= 3)
    }
}

struct PreviewCanvas: View {
    let template: Template
    @EnvironmentObject var model: Workspace
    @Environment(\.colorScheme) private var scheme
    @Environment(\.colorSchemeContrast) private var contrast
    @GestureState private var pinch: CGFloat = 1
    private let paperSize = CGSize(width: 595.28, height: 841.89)

    var body: some View {
        VStack(spacing: 0) {
            GeometryReader { box in
                let fit = max(0.1, min((box.size.height - 38) / paperSize.height,
                                       (box.size.width - 54) / paperSize.width))
                let ratio = max(0.1, min(3, (model.zoom ?? fit) * pinch))
                let w = paperSize.width * ratio, h = paperSize.height * ratio
                ScrollView([.horizontal, .vertical]) {
                    Paper(template: template, guides: model.editing != nil)
                        .frame(width: w, height: h)
                        .background {
                            Rectangle().fill(scheme == .dark ? Color(rgb: 0xe3e4e7) : .white)
                                .shadow(color: .black.opacity(0.09), radius: 2.5, y: 1)
                                .shadow(color: .black.opacity(0.09), radius: 11, y: 5)
                        }
                        .overlay(Rectangle().strokeBorder(.black.opacity(contrast == .increased ? 0.48 : 0.08),
                                                          lineWidth: 0.7))
                        .accessibilityElement(children: .ignore)
                        .accessibilityLabel("\(template.label) A4 版式示例，\(template.summary)")
                        .accessibilityHint("示例不包含剪贴板内容。可以在显示菜单中缩放预览。")
                        .padding(.vertical, 18)
                        .padding(.horizontal, 22)
                        .frame(minWidth: box.size.width, minHeight: box.size.height)
                }
                .scrollBounceBehavior(.basedOnSize)
                .defaultScrollAnchor(.center)
                .onTapGesture(count: 2) { model.zoom = model.zoom == nil ? max(1, fit * 1.4) : nil }
                .simultaneousGesture(MagnifyGesture()
                    .updating($pinch) { value, state, _ in state = value.magnification }
                    .onEnded { v in model.zoom = min(3, max(0.25, (model.zoom ?? fit) * v.magnification)) })
                .onChange(of: fit, initial: true) { _, value in model.fitScale = value }
            }
            Text(template.summary).type(12).foregroundStyle(Color.captionInk)
                .multilineTextAlignment(.center)
                .padding(.horizontal).padding(.bottom, 19)
        }
    }
}
