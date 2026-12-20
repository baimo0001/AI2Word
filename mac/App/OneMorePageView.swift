import SwiftUI
import PDFKit

struct OneMorePageView: View {
    @EnvironmentObject private var model: Workspace
    @ObservedObject var tool: PageTool
    @LocalState private var compactTab = 0
    @LocalState private var dropping = false

    var body: some View {
        GeometryReader { proxy in
            Group {
                if let input = tool.input {
                    if proxy.size.width < 740 || model.textScale > 1.35 {
                        VStack(spacing: 0) {
                            Picker("视图", selection: $compactTab) {
                                Text(tool.result?.verified == true ? "结果" : "调整").tag(0)
                                Text("分页预览").tag(1)
                            }.pickerStyle(.segmented).labelsHidden().fixedSize().padding(.vertical, 9)
                            if compactTab == 0 { controls(input) } else { preview(input) }
                        }
                    } else {
                        HStack(spacing: 0) {
                            controls(input).frame(width: min(proxy.size.width * 0.54, 390 * model.textScale))
                            Divider()
                            preview(input)
                        }
                    }
                } else { start }
            }.frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .frame(minWidth: 420, minHeight: 455)
        .navigationTitle("就差两行")
        .navigationSubtitle(tool.source?.lastPathComponent ?? "OneMorePage")
        .environment(\.interfaceSize, model.textScale)
        .dropDestination(for: URL.self) { urls, _ in
            guard !tool.busy, urls.count == 1, let url = urls.first else { return false }
            tool.inspect(url)
            return true
        } isTargeted: { dropping = $0 }
        .overlay {
            if dropping && !tool.busy {
                RoundedRectangle(cornerRadius: 14).stroke(Color.accentColor, lineWidth: 3)
                    .padding(7).allowsHitTesting(false)
            }
        }
        .onChange(of: tool.source) { _, _ in compactTab = 0 }
        .onChange(of: tool.result?.status) { _, value in if value != nil { compactTab = 0 } }
        .onDisappear { tool.stop() }
    }

    private var start: some View {
        VStack(spacing: 15) {
            PageMark()
            if let activity = tool.activity {
                Text(activity).type(18, .semibold)
                Text(tool.source?.lastPathComponent ?? "").lineLimit(1).truncationMode(.middle)
                progress
            } else {
                Text("拖入一份 Word 文档").type(21, .semibold)
                Text("设定目标页数和可调范围，逐次渲染检查分页。\n校验通过后，在原文旁另存一份 DOCX。")
                    .type(14).lineSpacing(4).foregroundStyle(Color.captionInk)
                Button("选择 Word 文档…", action: tool.choose)
                    .buttonStyle(.borderedProminent).controlSize(.large).keyboardShortcut(.defaultAction)
                if let file = model.lastFile ?? model.collection.map({ URL(fileURLWithPath: $0.file) }) {
                    Button { tool.inspect(file) } label: {
                        Text("使用「\(file.lastPathComponent)」").lineLimit(1).truncationMode(.middle)
                    }.buttonStyle(.borderless).help(file.path)
                }
                errorText
            }
        }
        .frame(maxWidth: 490).padding(24)
        .multilineTextAlignment(.center)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color.canvas)
    }

    private func controls(_ input: PageReport) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                HStack(spacing: 9) {
                    Image(systemName: "doc.text").type(20).foregroundStyle(Color.actionInk).accessibilityHidden(true)
                    Text(tool.source?.lastPathComponent ?? "原文").type(14, .semibold)
                        .lineLimit(1).truncationMode(.middle).help(tool.source?.path ?? "")
                    Spacer()
                    Button("更换…", action: tool.choose).disabled(tool.busy)
                }
                Divider()
                if let result = tool.result, result.verified, let file = result.file {
                    comparison(result, URL(fileURLWithPath: file))
                } else {
                    options(input).disabled(tool.busy)
                    if let activity = tool.activity {
                        HStack { Text(activity).type(13, .medium).monospacedDigit(); Spacer() }
                        progress
                    } else {
                        if let result = tool.result {
                            Text(result.message).type().foregroundStyle(result.status == "unchanged"
                                                                       ? Color.captionInk : Color.warningInk)
                        }
                        if let validation = tool.validation {
                            Text(validation).type(12).foregroundStyle(Color.warningInk)
                        }
                        Button(action: tool.optimize) {
                            Text("优化并另存副本").type(14, .semibold).frame(maxWidth: .infinity, minHeight: 26)
                        }.buttonStyle(.borderedProminent).controlSize(.large)
                            .keyboardShortcut(.defaultAction).disabled(tool.validation != nil)
                    }
                    VStack(alignment: .leading, spacing: 6) {
                        Text("副本保存在原文旁。仅修改勾选项，保留标题、表格与公式的格式。")
                        ForEach(input.hints, id: \.self) { Text($0) }
                    }.type(12).foregroundStyle(Color.captionInk).fixedSize(horizontal: false, vertical: true)
                }
                errorText
            }.padding(22)
        }
        .scrollBounceBehavior(.basedOnSize)
    }

    private func options(_ input: PageReport) -> some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Text("目标页数").type(16, .semibold)
                Spacer()
                Text("原文 \(input.pages) 页").type(13).foregroundStyle(Color.captionInk)
                Image(systemName: "arrow.right").foregroundStyle(.secondary).accessibilityHidden(true)
                TextField("页数", text: $tool.target).labelsHidden().accessibilityLabel("目标页数")
                    .frame(width: 54).multilineTextAlignment(.center).textFieldStyle(.roundedBorder)
                Stepper("目标页数", value: Binding(
                    get: { Int(tool.target) ?? 1 }, set: { tool.target = String($0) }
                ), in: 1...9999).labelsHidden()
            }
            HStack {
                Text("允许调整的范围").type(14, .semibold)
                Spacer()
                Button("恢复建议值", action: tool.loadRanges).buttonStyle(.borderless)
            }
            Grid(alignment: .leading, horizontalSpacing: 8, verticalSpacing: 11) {
                GridRow {
                    Text("参数")
                    Text("原文").gridColumnAlignment(.trailing)
                    Text("下限").gridColumnAlignment(.trailing)
                    Text("上限").gridColumnAlignment(.trailing)
                    Text("单位")
                }.type(12).foregroundStyle(Color.captionInk)
                ForEach($tool.rows) { $row in
                    GridRow {
                        Toggle(row.name, isOn: $row.enabled).toggleStyle(.checkbox).fixedSize()
                        Text(input.original[row.id] ?? "—").type(12)
                            .foregroundStyle(Color.captionInk).multilineTextAlignment(.trailing)
                            .frame(maxWidth: .infinity, alignment: .trailing)
                        rangeField(row, "下限", $row.low)
                        rangeField(row, "上限", $row.high)
                        Text(row.unit).type(12).foregroundStyle(Color.captionInk)
                    }
                }
            }.monospacedDigit()
            Text("下限和上限相同即可固定数值。字号以 0.5 磅为单位，页边距范围适用于每一边。")
                .type(12).foregroundStyle(Color.captionInk).fixedSize(horizontal: false, vertical: true)
        }
    }

    private func rangeField(_ row: PageRange, _ label: String, _ value: Binding<String>) -> some View {
        TextField(row.name + label, text: value)
            .labelsHidden().textFieldStyle(.roundedBorder)
            .multilineTextAlignment(.trailing).frame(width: 56)
            .disabled(!row.enabled)
            .accessibilityLabel("\(row.name)\(label)，\(row.unit)")
    }

    private func comparison(_ result: PageReport, _ file: URL) -> some View {
        VStack(alignment: .leading, spacing: 19) {
            HStack(spacing: 10) {
                Text("\(result.original_pages) 页")
                Image(systemName: "arrow.right").font(.title3).accessibilityHidden(true)
                Text("\(result.pages) 页").foregroundStyle(Color.positive)
            }.type(25, .semibold).monospacedDigit()
            Label("正文完整性检查通过", systemImage: "checkmark.seal.fill")
                .type(14, .medium).foregroundStyle(Color.positive)
            Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 10) {
                GridRow {
                    Text("参数").frame(maxWidth: .infinity, alignment: .leading)
                    Text("原文").gridColumnAlignment(.trailing)
                    Text("副本").gridColumnAlignment(.trailing)
                }.foregroundStyle(Color.captionInk)
                ForEach(PageRange.labels, id: \.0) { key, title, _ in
                    GridRow {
                        Text(title)
                        Text(result.original[key] ?? "—")
                        Text(result.final[key] ?? "—").fontWeight(
                            result.original[key] != result.final[key] ? .semibold : .regular)
                    }
                }
            }.monospacedDigit().type()
            Divider()
            VStack(alignment: .leading, spacing: 5) {
                Text("已另存副本 · 共渲染 \(result.trials) 次").type(13, .medium)
                Text(file.lastPathComponent).type(12).foregroundStyle(Color.captionInk).textSelection(.enabled)
            }.help(file.path)
            HStack {
                Button("打开副本") { model.open(file) }.buttonStyle(.borderedProminent)
                Button("在访达中显示") { NSWorkspace.shared.activateFileViewerSelecting([file]) }
            }.controlSize(.large)
            Button("重新调整原文", action: tool.resetResult).buttonStyle(.borderless)
        }
    }

    private func preview(_ input: PageReport) -> some View {
        VStack(spacing: 10) {
            if let result = tool.result, result.verified {
                Picker("分页预览", selection: $tool.showResult) {
                    Text("原文 · \(input.pages) 页").tag(false)
                    Text("副本 · \(result.pages) 页").tag(true)
                }.pickerStyle(.segmented).fixedSize().labelsHidden()
            } else {
                Text("原文预览").type(14, .medium)
            }
            if let pdf = tool.document {
                RenderedPages(document: pdf).id(ObjectIdentifier(pdf))
            } else {
                ContentUnavailableView("无法显示预览", systemImage: "doc.questionmark")
            }
            Text("\(input.renderer) 实测分页，Word 中的结果可能略有差异。")
                .type(12).foregroundStyle(Color.captionInk).multilineTextAlignment(.center)
        }
        .padding(15).frame(maxWidth: .infinity, maxHeight: .infinity).background(Color.canvas)
    }

    @ViewBuilder private var errorText: some View {
        if let error = tool.error {
            Label(error, systemImage: "exclamationmark.circle").type(13)
                .foregroundStyle(Color.warningInk).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
        }
    }

    private var progress: some View {
        HStack(spacing: 14) {
            ProgressView().controlSize(.small)
            Button("停止", action: tool.stop).keyboardShortcut(.cancelAction).disabled(tool.stopping)
        }
    }
}

private struct PageMark: View {
    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 6).fill(.background).rotationEffect(.degrees(-12)).offset(x: -8)
            VStack(alignment: .leading, spacing: 5) {
                Capsule().frame(width: 44, height: 4)
                Capsule().frame(width: 29, height: 4)
                Spacer()
            }.foregroundStyle(Color.actionInk).padding(11)
                .background(.background, in: RoundedRectangle(cornerRadius: 6))
                .overlay(RoundedRectangle(cornerRadius: 6).stroke(.quaternary))
        }.frame(width: 70, height: 90).shadow(color: .black.opacity(0.1), radius: 5, y: 3)
            .padding(.bottom, 7).accessibilityHidden(true)
    }
}

private struct RenderedPages: View {
    let document: PDFDocument
    @LocalState private var index: Int

    init(document: PDFDocument) {
        self.document = document
        _index = LocalState(initialValue: max(0, document.pageCount - 1))
    }

    var body: some View {
        VStack(spacing: 8) {
            PDFCanvas(document: document, index: $index)
            HStack(spacing: 14) {
                Button { index -= 1 } label: {
                    Label("上一页", systemImage: "chevron.left").labelStyle(.iconOnly)
                }.disabled(index == 0)
                Text("第 \(index + 1) / \(document.pageCount) 页").monospacedDigit()
                Button { index += 1 } label: {
                    Label("下一页", systemImage: "chevron.right").labelStyle(.iconOnly)
                }.disabled(index + 1 >= document.pageCount)
            }
        }
    }
}

private struct PDFCanvas: NSViewRepresentable {
    let document: PDFDocument
    @Binding var index: Int

    func makeNSView(context: Context) -> PDFView {
        let view = PDFView()
        view.backgroundColor = .clear
        view.displayMode = .singlePage
        view.document = document
        view.autoScales = true
        context.coordinator.observe(view, index: $index)
        return view
    }

    func updateNSView(_ view: PDFView, context: Context) {
        if let page = document.page(at: index), page !== view.currentPage {
            view.go(to: page)
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator() }

    final class Coordinator {
        var observer: NSObjectProtocol?
        func observe(_ view: PDFView, index: Binding<Int>) {
            observer = NotificationCenter.default.addObserver(forName: .PDFViewPageChanged, object: view,
                                                              queue: .main) { [weak view] _ in
                DispatchQueue.main.async {
                    guard let page = view?.currentPage, let i = view?.document?.index(for: page), i != NSNotFound
                    else { return }
                    if index.wrappedValue != i { index.wrappedValue = i }
                }
            }
        }
        deinit { if let observer { NotificationCenter.default.removeObserver(observer) } }
    }
}
