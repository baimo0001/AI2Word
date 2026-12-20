import SwiftUI

struct Controls: View {
    @EnvironmentObject var model: Workspace
    @Environment(\.interfaceSize) private var scale
    var compact: Bool

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                HStack {
                    Text("排版模板").type(17, .semibold)
                    Spacer()
                    if compact {
                        Button("编辑…") { model.editTemplate() }
                            .frame(minHeight: 28)
                    }
                }
                .padding(.horizontal, 10).padding(.bottom, 13)
                VStack(spacing: 4) {
                    ForEach(model.presets) { preset in
                        if let template = model.settings?.templates[preset.key] {
                            templateRow(template, preset: preset)
                        }
                    }
                }
                .accessibilityElement(children: .contain)
                .accessibilityLabel("排版模板")
                Divider().padding(.horizontal, 8).padding(.vertical, 20)
                VStack(alignment: .leading, spacing: 10) {
                    Text("从剪贴板导出").type(15, .semibold).padding(.bottom, 4)
                    ActionButton(action: .export)
                        .buttonStyle(.borderedProminent)
                    ActionButton(action: .append)
                        .buttonStyle(.bordered)
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 16) { inputActions }
                        VStack(alignment: .leading, spacing: 2) { inputActions }
                    }
                    .buttonStyle(.borderless)
                    .foregroundStyle(Color.actionInk)
                    .type()
                    .frame(maxWidth: .infinity)
                    .padding(.top, 3)
                    if !model.unavailable.isEmpty {
                        let keys = ClipboardAction.allCases.filter { model.unavailable.contains($0) }
                        Label("\(keys.map(\.shortcut).joined(separator: "、")) 已被占用，可直接点按钮。", systemImage: "keyboard")
                            .foregroundStyle(Color.warningInk).type(12)
                    }
                }
                .padding(.horizontal, 9)
                Divider().padding(.horizontal, 8).padding(.vertical, 13)
                Button { model.oneMorePage() } label: {
                    HStack(spacing: 12) {
                        Image(systemName: "doc.text.magnifyingglass").type(21)
                            .foregroundStyle(Color.actionInk).frame(width: 32)
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 3) {
                            Text("就差两行").type(14, .semibold)
                            Text("调整 Word 文档页数").type(12).foregroundStyle(Color.captionInk)
                        }
                        Spacer(minLength: 0)
                        Image(systemName: "chevron.right").foregroundStyle(.secondary).accessibilityHidden(true)
                    }.padding(.horizontal, 11).padding(.vertical, 8)
                }.buttonStyle(RowStyle()).help("打开「就差两行」，按目标页数优化已有 DOCX")
                if let info = model.collection {
                    Divider().padding(.horizontal, 8).padding(.vertical, 16)
                    CollectionRow(info: info).padding(.horizontal, 8)
                }
                if compact { FolderMenu(labeled: true).padding(.top, 18).padding(.horizontal, 8) }
            }
            .padding(.horizontal, compact ? 24 : 14)
            .padding(.top, compact ? 12 : 8)
            .padding(.bottom, 22)
            .frame(maxWidth: compact ? 500 : .infinity)
            .frame(maxWidth: .infinity)
        }
        .scrollBounceBehavior(.basedOnSize)
    }

    @ViewBuilder var inputActions: some View {
        Button(action: model.manual) {
            Label(model.draft.isEmpty ? "粘贴编辑" : "继续编辑", systemImage: "square.and.pencil")
                .frame(minHeight: 28).fixedSize(horizontal: true, vertical: false)
        }
        .help("先粘贴或编辑 Markdown，再导出文档")
        Button(action: { model.importFile() }) {
            Label("导入文件", systemImage: "doc.badge.plus")
                .frame(minHeight: 28).fixedSize(horizontal: true, vertical: false)
        }
        .help("打开本机的 Markdown 或文本文件，也可以拖到窗口中")
    }

    func templateRow(_ t: Template, preset: Template) -> some View {
        let selected = model.current?.key == t.key
        return Button { model.select(t.key) } label: {
            HStack(spacing: 12) {
                TemplateIcon(template: t)
                VStack(alignment: .leading, spacing: 4) {
                    Text(t.label).type(14, .semibold).foregroundStyle(Color.ink)
                    Text(t == preset ? t.hint : t.summary).type(12).foregroundStyle(Color.captionInk)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                if selected {
                    Image(systemName: "checkmark.circle.fill").type(16, .semibold)
                        .foregroundStyle(Color.accentColor)
                        .accessibilityHidden(true)
                }
            }
            .padding(.horizontal, 11).padding(.vertical, 11)
        }
        .buttonStyle(RowStyle(selected: selected))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(t.label).accessibilityValue(t.summary)
        .accessibilityAddTraits(selected ? .isSelected : [])
        .help("\(t.label) · \(t.summary)")
        .contextMenu {
            Button("编辑「\(t.label)」…") {
                model.select(t.key)
                model.editTemplate()
            }
        }
    }
}

struct ActionButton: View {
    @EnvironmentObject private var model: Workspace
    let action: ClipboardAction

    var body: some View {
        Button { model.fromClipboard(action) } label: {
            HStack(spacing: 8) {
                Label(action.title, systemImage: action.symbol).type(14, .semibold).fixedSize()
                Spacer(minLength: 0)
                if !model.unavailable.contains(action) {
                    ViewThatFits {
                        Text(action.shortcut).type(13, .medium).fixedSize().accessibilityHidden(true)
                        Color.clear.frame(width: 0, height: 0)
                    }
                }
            }
            .padding(.horizontal, 5)
            .frame(maxWidth: .infinity, minHeight: 29)
            .contentShape(Rectangle())
        }
        .controlSize(.large)
        .disabled(!model.canExport)
        .accessibilityLabel("从剪贴板\(action.title)")
        .help(description)
    }

    var description: String {
        if action == .export { return "将剪贴板中的文字另存为新的 Word 文档" }
        if let info = model.collection { return "追加到「\(info.template.label)」合集，保留原有版式" }
        return "首次追加会新建一个合集，之后的回答都保存在同一份文档中"
    }
}

struct CollectionRow: View {
    @EnvironmentObject private var model: Workspace
    let info: CollectionInfo
    var body: some View {
        let url = URL(fileURLWithPath: info.file)
        HStack(spacing: 9) {
            Image(systemName: "square.stack.3d.up").type(18)
                .foregroundStyle(Color.captionInk).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 4) {
                Text("当前合集 · \(info.count) 条").type(13, .semibold)
                Text("沿用\(info.template.label)").type(12).foregroundStyle(Color.captionInk)
            }
            Spacer(minLength: 0)
            Button("打开") { model.open(url) }.buttonStyle(.borderless).frame(minHeight: 28)
            Menu {
                Button("按「\(model.current?.label ?? "")」重排合集", action: model.rebuild)
                Button("撤销最后一条…") { model.confirm(.undo) }.disabled(info.count < 2)
                Divider()
                Button("结束合集…", role: .destructive) { model.confirm(.finish) }
            } label: {
                Label("合集选项", systemImage: "ellipsis.circle").labelStyle(.iconOnly)
                    .frame(width: 28, height: 28)
            }
            .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize()
            .disabled(!model.canManage)
            .help("重排、撤销或结束合集")
        }
        .help(url.path)
    }
}

struct FolderMenu: View {
    @EnvironmentObject private var model: Workspace
    var labeled = false
    var body: some View {
        Menu {
            if let path = model.outputURL?.path {
                Text((path as NSString).abbreviatingWithTildeInPath)
            }
            Button("打开保存文件夹", action: model.openFolder)
            Button("更改保存位置…", action: model.chooseFolder)
        } label: {
            if labeled {
                Label("保存到「\(model.outputURL?.lastPathComponent ?? "")」", systemImage: "folder")
                    .truncationMode(.middle).lineLimit(1)
            } else {
                Label("保存位置", systemImage: "folder")
            }
        }
        .help("保存位置　\(model.outputURL?.path ?? "")")
    }
}

struct ResultBar: View {
    @EnvironmentObject var model: Workspace
    var body: some View {
        if model.exporting > 0 {
            HStack(spacing: 8) {
                ProgressView().controlSize(.small)
                Text(model.exporting > 1 ? "正在排版，还有 \(model.exporting - 1) 项等待处理" : "正在本机排版…")
                    .type()
            }
            .padding(.vertical, 9)
        } else if let value = model.notice {
            HStack(spacing: 10) {
                Image(systemName: value.symbol).type(17).foregroundStyle(value.color)
                VStack(alignment: .leading, spacing: 3) {
                    Text(value.title).type(13, .semibold)
                    if !value.detail.isEmpty {
                        Text(value.detail).type(12).foregroundStyle(Color.captionInk)
                            .truncationMode(.middle).lineLimit(value.kind == .success ? 1 : 3)
                            .textSelection(.enabled)
                    }
                }.frame(maxWidth: .infinity, alignment: .leading)
                if let url = value.file {
                    Button("打开文档") { model.open(url) }
                    Button {
                        NSWorkspace.shared.activateFileViewerSelecting([url])
                    } label: {
                        Label("在访达中显示", systemImage: "magnifyingglass").labelStyle(.iconOnly)
                            .frame(width: 28, height: 28)
                    }.buttonStyle(.borderless).help("在访达中显示")
                }
                Button { model.notice = nil } label: {
                    Label("关闭提示", systemImage: "xmark.circle.fill").labelStyle(.iconOnly)
                        .frame(width: 28, height: 28)
                }.buttonStyle(.plain).foregroundStyle(.secondary).help("关闭提示")
            }
            .help(value.detail)
            .padding(.horizontal, 12).padding(.vertical, 9)
            .background(.background, in: RoundedRectangle(cornerRadius: 14))
            .padding(.horizontal, 18).padding(.top, 4)
        }
    }
}
