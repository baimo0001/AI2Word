import SwiftUI

/// A vector type specimen. It never requests clipboard access or starts Pandoc.
struct Paper: NSViewRepresentable {
    let template: Template
    var guides: Bool
    func makeNSView(context: Context) -> PageDrawing { PageDrawing() }
    func updateNSView(_ view: PageDrawing, context: Context) {
        guard template != view.template || guides != view.guides else { return }
        view.template = template
        view.guides = guides
        view.needsDisplay = true
    }
}

final class PageDrawing: NSView {
    var template: Template?
    var guides = false
    override var isFlipped: Bool { true }
    override func draw(_ dirtyRect: NSRect) {
        guard let template, let context = NSGraphicsContext.current?.cgContext else { return }
        context.saveGState()
        defer { context.restoreGState() }
        context.scaleBy(x: bounds.width / Page.width, y: bounds.height / Page.height)
        var page = Page(template)
        page.render(in: context, guides: guides)
    }
}

private struct Page {
    static let mm = 72.0 / 25.4
    static let width = 210 * mm, height = 297 * mm
    let t: Template
    let bodyRect: CGRect
    let color = NSColor(white: 0.10, alpha: 1)
    let lineColor = NSColor(white: 0.68, alpha: 1)
    let accent = NSColor(srgbRed: 0.11, green: 0.32, blue: 0.64, alpha: 1)
    var y: CGFloat
    var x: CGFloat { bodyRect.minX }
    var width: CGFloat { bodyRect.width }
    var exam: Bool { t.key == "exam" }
    var paper: Bool { t.key == "paper" }
    var finance: Bool { t.key == "finance" }

    init(_ template: Template) {
        t = template
        bodyRect = CGRect(x: template.left * Self.mm, y: template.top * Self.mm,
                          width: (210 - template.left - template.right) * Self.mm,
                          height: (297 - template.top - template.bottom) * Self.mm)
        y = bodyRect.minY
    }

    func font(_ name: String, _ size: Double, bold: Bool = false) -> NSFont {
        let aliases = ["宋体": "Songti SC", "黑体": "PingFang SC", "楷体": "Kaiti SC", "仿宋": "STFangsong"]
        let chosen = NSFont(name: aliases[name] ?? name, size: size) ?? NSFont.systemFont(ofSize: size)
        return bold ? NSFontManager.shared.convert(chosen, toHaveTrait: .boldFontMask) : chosen
    }

    @discardableResult
    func text(_ value: String, _ rect: CGRect, _ font: NSFont, align: NSTextAlignment = .left,
              indent: CGFloat = 0, leading: CGFloat = 1, ink: NSColor? = nil) -> CGFloat {
        let style = NSMutableParagraphStyle()
        style.alignment = align
        style.firstLineHeadIndent = indent
        style.lineHeightMultiple = leading
        let s = NSAttributedString(string: value, attributes: [
            .font: font, .foregroundColor: ink ?? color, .paragraphStyle: style
        ])
        let options: NSString.DrawingOptions = [.usesLineFragmentOrigin, .usesFontLeading]
        let h = ceil(s.boundingRect(with: rect.size, options: options).height)
        s.draw(with: rect, options: options)
        return h
    }

    mutating func heading(_ value: String, title: Bool = false) {
        let f = font(t.heading, t.size + (title ? (exam ? 3 : 6) : (exam ? 1.5 : 3)), bold: true)
        if !title { y += exam ? 7 : 12 }
        let rect = CGRect(x: x, y: y, width: width, height: 140)
        y += text(value, rect, f, align: title && !(exam || finance) ? .center : .left)
        y += title ? (exam ? 4 : 9) : (exam ? 3 : 6)
    }

    mutating func paragraph(_ value: String) {
        let indent = exam || finance ? 0 : t.size * 2
        let rect = CGRect(x: x, y: y, width: width, height: Self.height)
        y += text(value, rect, font(t.font, t.size), align: indent > 0 ? .justified : .left,
                  indent: indent, leading: t.spacing)
        y += exam ? 2 : 5
    }

    mutating func equation(_ value: String, number: Int = 1) {
        let rect = CGRect(x: x, y: y + 4, width: width, height: 90)
        let height = text(value, rect, font(t.latin, t.size + 3), align: .center)
        if t.numbers { text("(\(number))", rect, font(t.latin, t.size + 1), align: .right) }
        y += height + (exam ? 9 : 14)
    }

    func rule(_ start: CGPoint, _ end: CGPoint, _ weight: CGFloat, _ ink: NSColor) {
        NSGraphicsContext.saveGraphicsState()
        defer { NSGraphicsContext.restoreGraphicsState() }
        ink.setStroke()
        let path = NSBezierPath()
        path.lineWidth = weight
        path.move(to: start)
        path.line(to: end)
        path.stroke()
    }

    mutating func table(_ rows: [[String]]) {
        let h = t.size * (exam ? 1.8 : 2.18)
        let w = width / CGFloat(rows[0].count)
        let top = y
        if !paper {
            NSColor(white: finance ? 0.94 : 0.93, alpha: 1).setFill()
            NSRect(x: x, y: y, width: width, height: h).fill()
        }
        for (i, row) in rows.enumerated() {
            let f = font(i == 0 ? t.heading : t.font, t.size - (exam ? 0 : 1), bold: i == 0)
            if i < 2 || !paper {
                rule(CGPoint(x: x, y: y), CGPoint(x: x + width, y: y), i == 0 ? 1.2 : 0.65,
                     i < 2 && (paper || finance) ? color : lineColor)
            }
            for (j, cell) in row.enumerated() {
                let rect = CGRect(x: x + CGFloat(j) * w + 8, y: y + (h - f.pointSize * 1.35) / 2,
                                  width: w - 16, height: h)
                text(cell, rect, f, align: j > 0 && (paper || finance) ? .right : .left)
            }
            y += h
        }
        if !paper && !finance {
            for j in 0...rows[0].count {
                let pos = x + CGFloat(j) * w
                rule(CGPoint(x: pos, y: top), CGPoint(x: pos, y: y), 0.65, lineColor)
            }
        }
        rule(CGPoint(x: x, y: y), CGPoint(x: x + width, y: y), 1.1, paper || finance ? color : lineColor)
        y += exam ? 7 : 10
    }

    mutating func graph(regression: Bool) {
        let area = CGRect(x: x + width * 0.12, y: y + 12, width: width * 0.76, height: 131)
        let f = font(t.latin, 10)
        func point(_ a: Double, _ b: Double) -> CGPoint {
            let u = regression ? a / 3.6 : 0.5 + a / 4.9
            let v = regression ? 1 - b / 8.5 : 0.5 - b / 6.2
            return CGPoint(x: area.minX + area.width * u, y: area.minY + area.height * v)
        }
        let low = regression ? 0 : -2
        let high = regression ? 3 : 2
        for j in low...high {
            let a = point(Double(j), 0)
            let b = point(0, Double(j) * (regression ? 2 : 1))
            let shade = j == 0 ? NSColor(white: 0.32, alpha: 1) : NSColor(white: 0.87, alpha: 1)
            rule(CGPoint(x: area.minX, y: b.y), CGPoint(x: area.maxX, y: b.y), j == 0 ? 0.9 : 0.55, shade)
            rule(CGPoint(x: a.x, y: area.minY), CGPoint(x: a.x, y: area.maxY), j == 0 ? 0.9 : 0.55, shade)
            if j != 0 {
                text("\(j)", CGRect(x: a.x - 10, y: a.y + 3, width: 20, height: 14), f, align: .center)
                text("\(j * (regression ? 2 : 1))", CGRect(x: b.x - 28, y: b.y - 6, width: 22, height: 14), f, align: .right)
            }
        }
        let curve = NSBezierPath()
        curve.lineWidth = 2.1
        curve.lineCapStyle = .round
        for i in 0...180 {
            let a = regression ? 0.4 + 3.0 * Double(i) / 180 : Double(i - 90) * 2.1 / 90
            let b = regression ? 2.5 * a - 1 : a * a * a - 3 * a
            let pt = point(a, b)
            if i == 0 { curve.move(to: pt) } else { curve.line(to: pt) }
        }
        accent.setStroke()
        curve.stroke()
        let coordinates: [(Double, Double)] = regression ? [(1, 2), (2, 3), (3, 7)] : [(-1, 2), (1, -2)]
        for (a, b) in coordinates {
            let pt = point(a, b)
            let dot = NSBezierPath(ovalIn: CGRect(x: pt.x - 3.9, y: pt.y - 3.9, width: 7.8, height: 7.8))
            accent.setFill()
            dot.fill()
            NSColor.white.setStroke()
            dot.lineWidth = 1.1
            dot.stroke()
        }
        text("x", CGRect(x: area.maxX + 4, y: point(0, 0).y - 6, width: 16, height: 14), font(t.latin, 12))
        text("y", CGRect(x: point(0, 0).x - 3, y: area.minY - 15, width: 16, height: 14), font(t.latin, 12))
        y = area.maxY + (regression ? 21 : 9)
        let caption = regression ? "图 1　样本观测值与拟合直线" : "图 1　三次函数的图像与极值点"
        y += text(caption, CGRect(x: x, y: y, width: width, height: 24), font(t.font, 10.5), align: .center) + 6
    }

    mutating func render(in context: CGContext, guides: Bool) {
        context.saveGState()
        context.clip(to: bodyRect)
        switch t.key {
        case "exam": examPage()
        case "paper": paperPage()
        case "finance": reportPage()
        default: homeworkPage()
        }
        context.restoreGState()
        let footer = min(t.bottom * 0.42, 12) * Self.mm
        text("1", CGRect(x: 0, y: Self.height - footer - 10, width: Self.width, height: 14),
             font(t.latin, 9), align: .center)
        if guides {
            context.setLineDash(phase: 0, lengths: [5, 4])
            context.setLineWidth(1)
            context.setStrokeColor(accent.withAlphaComponent(0.72).cgColor)
            context.stroke(bodyRect.insetBy(dx: -2, dy: -2))
        }
    }

    mutating func homeworkPage() {
        heading("函数的极值与最值", title: true)
        heading("一、问题与方法")
        paragraph("设函数在闭区间上连续，求它的最大值与最小值。以三次函数为例，先求出区间内的驻点，再将驻点处的函数值与两个端点处的函数值进行比较。")
        equation("f (x) = x³ − 3x,     x ∈ [−2, 2]")
        heading("二、导数与单调性")
        paragraph("求导得 f ′(x) = 3x² − 3。令一阶导数为零，解得两个驻点，分别为 −1 和 1。函数在这两点附近的变化趋势如图 1 所示。")
        graph(regression: false)
        heading("三、极值的判定")
        table([["区间", "导数符号", "单调性"], ["(−2, −1)", "正", "单调递增"],
               ["(−1, 1)", "负", "单调递减"], ["(1, 2)", "正", "单调递增"]])
        paragraph("比较两个驻点和端点处的函数值可得，最大值为 2，在 x = −1 或 2 时取得。最小值为 −2，在 x = −2 或 1 时取得。")
    }

    mutating func paperPage() {
        heading("一元线性回归的拟合与检验", title: true)
        heading("一、研究方法")
        paragraph("以三组观测数据为例，采用最小二乘法拟合直线。计算横纵坐标的离均差，通过残差平方和最小的条件确定回归系数。")
        equation("ŷ = 2.5x − 1")
        graph(regression: true)
        heading("二、拟合结果")
        paragraph("将各样本的自变量代入回归方程，计算残差，结果见表 1。")
        y += text("表 1　样本观测值、拟合值与残差", CGRect(x: x, y: y, width: width, height: 28),
                  font(t.font, 10.5), align: .center) + 5
        table([["样本", "观测值", "拟合值", "残差"], ["样本一", "2.00", "1.50", "0.50"],
               ["样本二", "3.00", "4.00", "−1.00"], ["样本三", "7.00", "6.50", "0.50"]])
        heading("三、残差检验")
        paragraph("三个样本的残差之和为零，符合带截距的最小二乘回归的性质。样本量较小，尚不足以据此判断回归模型在新样本上的预测能力。")
    }

    mutating func examPage() {
        heading("高等数学复习提纲", title: true)
        let chapters = [
            ("一、导数与微分", "在某点可导的函数必在该点连续，反之不一定成立。例如绝对值函数在原点连续，但左右导数不相等。复合函数求导时，需逐层应用链式法则。", "(u · v)′ = u′v + uv′"),
            ("二、极值的判定", "在区间内找出导数为零和导数不存在的点。逐段检查导数的符号，符号由正变负时取极大值，由负变正时取极小值。", "f (x) = x³ − 3x,     f ′(x) = 3x² − 3"),
            ("三、定积分的计算", "先判断被积函数的奇偶性及区间的对称性，再考虑换元法、分部积分法。使用换元法时，积分限和微分应同时替换。", "∫ u dv = uv − ∫ v du"),
            ("四、常见极限", "注意区分等价无穷小代换与直接代入。乘除运算中可以替换等价无穷小，遇到加减运算时，需要检查低阶项是否会抵消。", "lim   sin x / x = 1    (x → 0)"),
            ("五、级数的收敛性", "级数收敛的必要条件是通项趋于零。正项级数可以使用比较判别法、比值判别法或根值判别法。对幂级数还应分别检验区间两端。", "1 + q + q² + ⋯ = 1 / (1 − q),    |q| < 1"),
            ("六、偏导数与全微分", "求偏导数时，将其余自变量视为常数。若偏导数在该点的邻域内存在且在该点连续，则函数在该点可微。", "dz = fₓ dx + fᵧ dy")
        ]
        for (i, chapter) in chapters.enumerated() {
            heading(chapter.0)
            paragraph(chapter.1)
            equation(chapter.2, number: i + 1)
            if i == 1 {
                table([["导数变号", "变化趋势", "结论"], ["正变负", "先增后减", "极大值"],
                       ["负变正", "先减后增", "极小值"], ["不变号", "保持单调", "非极值"]])
            }
        }
    }

    mutating func reportPage() {
        heading("季度经营分析简报", title: true)
        heading("一、经营概况")
        paragraph("示例公司第二季度实现营业收入 110 万元，较上一季度增长 10%。同期营业成本增加 5 万元，增速低于收入增速，毛利率有所提高。以下数据仅用于展示排版。")
        heading("二、主要经营指标")
        paragraph("本表比较两个季度的收入与成本情况。除百分比外，金额单位均为万元。")
        table([["项目", "第一季度", "第二季度", "变动额"], ["营业收入", "100.00", "110.00", "10.00"],
               ["营业成本", "72.00", "77.00", "5.00"], ["毛利", "28.00", "33.00", "5.00"],
               ["期间费用", "16.00", "18.00", "2.00"]])
        heading("三、毛利率变动")
        paragraph("第二季度毛利率为 30%，比上季度提高 2 个百分点。按上季度毛利率估算，收入增长贡献毛利 2.8 万元，毛利率改善贡献 2.2 万元。")
        table([["指标", "第一季度", "第二季度"], ["毛利率", "28.00%", "30.00%"],
               ["成本占比", "72.00%", "70.00%"], ["期间费用率", "16.00%", "16.36%"]])
        heading("四、后续观察")
        paragraph("需要结合各产品的销量、平均售价和单位成本，进一步区分价格变化与产品结构变化对毛利率的影响。")
    }
}
