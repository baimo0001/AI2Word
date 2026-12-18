import SwiftUI

// Explicitly use the property wrapper on toolchains without the SwiftUI macro plug-in.
typealias LocalState<T> = SwiftUI.State<T>

extension Color {
    init(rgb: UInt32) {
        self.init(.sRGB, red: Double(rgb >> 16) / 255, green: Double((rgb >> 8) & 255) / 255,
                  blue: Double(rgb & 255) / 255)
    }

    static func adaptive(_ light: UInt32, _ dark: UInt32, contrast: Bool = false) -> Color {
        Color(nsColor: NSColor(name: nil) { appearance in
            let darkMode = appearance.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua
            if contrast && [.accessibilityHighContrastAqua, .accessibilityHighContrastDarkAqua,
                            .accessibilityHighContrastVibrantLight, .accessibilityHighContrastVibrantDark]
                .contains(appearance.name) { return darkMode ? .white : .black }
            let value = darkMode ? dark : light
            return NSColor(srgbRed: CGFloat(value >> 16) / 255, green: CGFloat((value >> 8) & 255) / 255,
                           blue: CGFloat(value & 255) / 255, alpha: 1)
        })
    }

    static let canvas = adaptive(0xf4f5f8, 0x242527)
    static let ink = adaptive(0x1d1d1f, 0xf2f2f7, contrast: true)
    static let captionInk = adaptive(0x575b65, 0xc0c2c8, contrast: true)
    static let actionInk = adaptive(0x0062d6, 0x74b7ff, contrast: true)
    static let positive = adaptive(0x1d7547, 0x67d69d, contrast: true)
    static let warningInk = adaptive(0xad390b, 0xffa684, contrast: true)
}

struct InterfaceSize: EnvironmentKey {
    static let defaultValue: CGFloat = 1
}

extension EnvironmentValues {
    var interfaceSize: CGFloat {
        get { self[InterfaceSize.self] }
        set { self[InterfaceSize.self] = newValue }
    }
}

struct InterfaceFont: ViewModifier {
    let points: CGFloat
    let weight: Font.Weight
    @Environment(\.interfaceSize) var scale
    func body(content: Content) -> some View {
        content.font(.system(size: points * scale, weight: weight))
    }
}

extension View {
    func type(_ points: CGFloat = 13, _ weight: Font.Weight = .regular) -> some View {
        modifier(InterfaceFont(points: points, weight: weight))
    }
}

extension Template {
    var symbol: String {
        switch key {
        case "exam": return "book.fill"
        case "paper": return "graduationcap.fill"
        case "finance": return "chart.bar.fill"
        default: return "doc.text.fill"
        }
    }
    var tint: Color {
        switch key {
        case "exam": return Color(rgb: 0xec841c)
        case "paper": return Color(rgb: 0x8260dc)
        case "finance": return Color(rgb: 0x099568)
        default: return Color(rgb: 0x1676eb)
        }
    }
    var hint: String {
        switch key {
        case "exam": return "五号字，窄页边距"
        case "paper": return "公式编号，三线表"
        case "finance": return "黑白排版，简洁表格"
        default: return "小四字，1.5 倍行距"
        }
    }
}

struct TemplateIcon: View {
    let template: Template
    @Environment(\.interfaceSize) private var scale
    var body: some View {
        let side = 32 * min(1.4, scale)
        let outline = RoundedRectangle(cornerRadius: side * 0.24, style: .continuous)
        Image(systemName: template.symbol)
            .font(.system(size: side * 0.51, weight: .medium))
            .foregroundStyle(.white)
            .frame(width: side, height: side)
            .background(template.tint.gradient, in: outline)
            .overlay(outline.strokeBorder(.black.opacity(0.06), lineWidth: 0.6))
            .accessibilityHidden(true)
    }
}

struct RowStyle: ButtonStyle {
    var selected = false
    @LocalState private var hover = false
    @Environment(\.colorSchemeContrast) private var contrast
    @Environment(\.isEnabled) private var enabled
    func makeBody(configuration: Configuration) -> some View {
        let shape = RoundedRectangle(cornerRadius: 12, style: .continuous)
        configuration.label
            .contentShape(shape)
            .background {
                if selected { shape.fill(Color.accentColor.opacity(0.13)) }
                if configuration.isPressed || hover && enabled {
                    shape.fill(.primary.opacity(configuration.isPressed ? 0.10 : 0.055))
                }
                if selected && contrast == .increased { shape.strokeBorder(.primary, lineWidth: 1.5) }
            }
            .onHover { hover = $0 }
            .opacity(enabled ? 1 : 0.55)
    }
}

extension Notice {
    var symbol: String {
        switch kind {
        case .success: return "checkmark.circle.fill"
        case .warning: return "exclamationmark.triangle.fill"
        case .failure: return "exclamationmark.circle.fill"
        }
    }
    var color: Color { kind == .success ? .positive : .warningInk }
}

@MainActor
final class FeedbackPanel {
    private var panel: NSPanel?
    private var hide: Timer?
    func show(_ message: Notice) {
        guard let screen = NSScreen.main?.visibleFrame else { return }
        hide?.invalidate()
        panel?.orderOut(nil)
        let view = NSHostingView(rootView: HStack(alignment: .top, spacing: 11) {
            Image(systemName: message.symbol).font(.title2).foregroundStyle(message.color)
            VStack(alignment: .leading, spacing: 3) {
                Text(message.title).font(.headline)
                if !message.detail.isEmpty {
                    Text(message.detail).foregroundStyle(Color.captionInk).lineLimit(3).truncationMode(.middle)
                }
            }
        }.frame(width: 282, alignment: .leading).padding(16).background(.regularMaterial, in:
            RoundedRectangle(cornerRadius: 20, style: .continuous)))
        let size = view.fittingSize
        let rect = NSRect(x: screen.maxX - size.width - 16, y: screen.maxY - size.height - 12,
                          width: size.width, height: size.height)
        let window = NSPanel(contentRect: rect, styleMask: [.nonactivatingPanel, .borderless],
                             backing: .buffered, defer: false)
        window.isOpaque = false
        window.backgroundColor = .clear
        window.hasShadow = true
        window.level = .floating
        window.hidesOnDeactivate = false
        window.ignoresMouseEvents = true
        window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .transient]
        window.contentView = view
        window.orderFrontRegardless()
        panel = window
        hide = Timer.scheduledTimer(withTimeInterval: message.kind == .success ? 3 : 6, repeats: false) { _ in
            MainActor.assumeIsolated { window.orderOut(nil) }
        }
    }
}
