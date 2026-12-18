import SwiftUI

struct TemplateEditor: View {
    @Binding var template: Template
    @EnvironmentObject private var model: Workspace

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Text("编辑模板").type(17, .semibold)
                    Spacer()
                    Button("恢复默认") {
                        if let preset = model.presets.first(where: { $0.key == template.key }) {
                            template = preset
                            model.editError = nil
                        }
                    }.buttonStyle(.borderless)
                }
                Divider()
                fontField("正文", $template.font)
                fontField("标题", $template.heading)
                fontField("西文", $template.latin)
                Divider()
                number("字号", $template.size, 8...26, 0.5, "磅")
                number("行距", $template.spacing, 1...3, 0.05, "倍")
                Toggle("独立公式连续编号", isOn: $template.numbers)
                    .toggleStyle(.switch).controlSize(.small)
                Divider()
                Text("页边距").type(14, .semibold)
                number("上", $template.top, 8...50, 0.5, "mm")
                number("下", $template.bottom, 8...50, 0.5, "mm")
                number("左", $template.left, 8...50, 0.5, "mm")
                number("右", $template.right, 8...50, 0.5, "mm")
                if let error = model.editError {
                    Text(error).type(12).foregroundStyle(Color.warningInk)
                }
                HStack {
                    Spacer()
                    Button("取消") {
                        model.editing = nil
                        model.compactPage = 0
                    }.keyboardShortcut(.cancelAction)
                    Button("保存") {
                        NSApp.keyWindow?.makeFirstResponder(nil)
                        model.saveTemplate()
                    }.buttonStyle(.borderedProminent).keyboardShortcut(.defaultAction)
                }.controlSize(.large).padding(.top, 4)
            }
            .padding(.horizontal, 22).padding(.vertical, 12)
            .disabled(model.saving)
        }
    }

    func fontField(_ label: String, _ name: Binding<String>) -> some View {
        HStack {
            Text(label).frame(width: 38, alignment: .leading)
            TextField(label, text: name).labelsHidden().textFieldStyle(.roundedBorder)
            Menu {
                ForEach(["宋体", "黑体", "仿宋", "楷体", "Songti SC", "PingFang SC", "Times New Roman", "Arial", "Calibri"], id: \.self) { font in
                    Button(font) { name.wrappedValue = font }
                }
            } label: { Label("选择\(label)字体", systemImage: "chevron.up.chevron.down").labelStyle(.iconOnly) }
                .menuIndicator(.hidden).fixedSize().help("选择字体，也可直接输入")
        }
    }

    func number(_ name: String, _ value: Binding<Double>, _ range: ClosedRange<Double>,
                _ step: Double, _ unit: String) -> some View {
        HStack(spacing: 7) {
            Text(name)
            Spacer()
            TextField(name, value: Binding(get: { value.wrappedValue }, set: { v in
                if v.isFinite { value.wrappedValue = min(range.upperBound, max(range.lowerBound, v)) }
            }), format: .number.precision(.fractionLength(0...2)))
                .multilineTextAlignment(.trailing).textFieldStyle(.roundedBorder)
                .monospacedDigit().frame(width: 74).labelsHidden()
            Text(unit).foregroundStyle(Color.captionInk).frame(width: 25, alignment: .leading)
            Stepper(name, value: value, in: range, step: step).labelsHidden()
        }
    }
}

struct MarkdownEditor: View {
    @EnvironmentObject private var model: Workspace
    @FocusState private var focused: Bool
    @Environment(\.interfaceSize) var scale
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text(model.draft.file?.lastPathComponent ?? "编辑 Markdown")
                    .font(.title2.weight(.semibold)).lineLimit(1).truncationMode(.middle)
                Spacer()
                Button("导入文件…") { model.importFile() }
            }
            TextEditor(text: $model.draft.text)
                .font(.system(size: 14 * scale, design: .monospaced))
                .scrollContentBackground(.hidden).padding(10)
                .background(Color(nsColor: .textBackgroundColor), in: .rect(cornerRadius: 12))
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(.quaternary))
                .overlay(alignment: .topLeading) {
                    if model.draft.text.isEmpty {
                        Text("在这里粘贴或输入回答…").type(14).foregroundStyle(Color.captionInk)
                            .padding(.leading, 15).padding(.top, 11).allowsHitTesting(false)
                    }
                }
                .accessibilityLabel("Markdown 内容")
                .focused($focused)
                .onAppear { focused = true }
            if let error = model.draftError {
                Text(error).foregroundStyle(Color.warningInk).lineLimit(4).textSelection(.enabled)
            }
            HStack {
                Text(model.current?.label ?? "").foregroundStyle(Color.captionInk)
                if model.draft.file != nil {
                    Text("· 从源文件目录读取配图").foregroundStyle(Color.captionInk)
                }
                Spacer()
                Text("\(model.draft.text.count) 字符").foregroundStyle(Color.captionInk)
            }.font(.callout)
            HStack {
                Button("取消") { model.showDraft = false }.keyboardShortcut(.cancelAction)
                Spacer()
                if model.exporting > 0 { ProgressView().controlSize(.small) }
                Button("追加到合集") { model.export(.append, draft: model.draft) }
                    .disabled(model.draft.isEmpty)
                Button("导出 Word") { model.export(.export, draft: model.draft) }
                    .buttonStyle(.borderedProminent).keyboardShortcut(.return, modifiers: .command)
                    .disabled(model.draft.isEmpty)
            }.controlSize(.large)
        }
        .disabled(model.exporting > 0)
        .interactiveDismissDisabled(model.exporting > 0)
        .padding(22)
        .frame(minWidth: 380, idealWidth: 620, minHeight: 350, idealHeight: 465)
    }
}
