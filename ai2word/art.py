"""Vector glyphs for the desktop UI and a scale preview of each A4 preset."""
from __future__ import annotations

import sys
from PySide6.QtCore import Qt, QRectF, QPointF, QSize
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QIcon, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF)
from PySide6.QtWidgets import QWidget, QAbstractButton

BLUE = "#245EE7"
INK = "#162642"
GRAY = "#62728D"
MAC = sys.platform == "darwin"
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
CENTER = Qt.AlignmentFlag.AlignCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
NONE = Qt.PenStyle.NoPen


def face(size, bold=False, family=None):
    f = QFont(family or ("PingFang SC" if MAC else "Microsoft YaHei UI"))
    f.setPixelSize(round(size))
    if bold:
        f.setWeight(QFont.Weight.DemiBold)
    return f


def pen(color, width=1.7):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin)


def line(p, *pairs):
    p.drawPolyline(QPolygonF([QPointF(*v) for v in pairs]))


def logo(size=128, inset=0):
    pic = QPixmap(size, size)
    pic.fill(Qt.GlobalColor.transparent)
    p = QPainter(pic)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size/100, size/100)
    p.translate(inset, inset)
    p.scale(1-inset/50, 1-inset/50)
    g = QLinearGradient(3, 0, 90, 105)
    g.setColorAt(0, QColor("#5697FF"))
    g.setColorAt(0.62, QColor("#2059EB"))
    g.setColorAt(1, QColor("#183CCD"))
    p.setPen(NONE)
    p.setBrush(g)
    p.drawRoundedRect(QRectF(0, 0, 100, 100), 23, 23)
    p.save()
    p.translate(46, 49)
    p.rotate(-12)
    p.setBrush(QColor("#ACD5FF"))
    p.drawRoundedRect(QRectF(-26, -29, 49, 61), 6, 6)
    p.restore()
    p.setBrush(QColor("white"))
    p.drawRoundedRect(QRectF(28, 19, 54, 66), 7, 7)
    p.setPen(pen(BLUE, 4))
    for y, x in ((34, 69), (43, 59)):
        line(p, (39, y), (x, y))
    p.setPen(pen("#235DEA", 5))
    line(p, (40, 56), (47, 73), (55, 57), (63, 73), (70, 56))
    p.end()
    return pic


def icon(name, color=BLUE):
    px = QPixmap(72, 72)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(3, 3)
    p.setPen(pen(color))
    if name == "folder":
        line(p, (3, 10), (3, 5), (10, 5), (12, 7.5), (21, 7.5), (21, 10))
        line(p, (2, 10), (22, 10), (20, 20), (4, 20), (2, 10))
    elif name in ("homework", "paper", "doc"):
        line(p, (14, 3), (5, 3), (5, 21), (19, 21), (19, 8), (14, 3), (14, 8), (19, 8))
        if name == "paper":
            p.setFont(face(12, True, "Times New Roman"))
            p.drawText(QRectF(7, 7.6, 10, 12), CENTER, "Σ")
        else:
            line(p, (9, 12), (15, 12))
            line(p, (9, 16), (14, 16))
    elif name == "exam":
        line(p, (12, 6), (8, 4), (2, 4), (2, 18), (8, 18), (12, 20),
             (16, 18), (22, 18), (22, 4), (16, 4), (12, 6), (12, 20))
    elif name == "finance":
        line(p, (3, 3), (3, 21), (21, 21))
        line(p, (7, 14), (11, 10), (14, 13), (21, 5))
        line(p, (16, 5), (21, 5), (21, 10))
    elif name == "tune":
        for y, x in ((6, 9), (12, 16), (18, 7)):
            line(p, (3, y), (x-2, y))
            line(p, (x+2, y), (21, y))
            p.drawEllipse(QPointF(x, y), 2, 2)
    elif name == "export":
        line(p, (4, 15), (4, 20), (20, 20), (20, 15))
        line(p, (12, 3), (12, 15))
        line(p, (7, 10), (12, 15), (17, 10))
    elif name == "append":
        p.drawRoundedRect(QRectF(3, 3, 18, 18), 4, 4)
        line(p, (7.5, 12), (16.5, 12))
        line(p, (12, 7.5), (12, 16.5))
    elif name == "stack":
        line(p, (2, 8), (12, 3), (22, 8), (12, 13), (2, 8))
        for y in (12, 16):
            line(p, (2, y), (12, y + 5), (22, y))
    elif name == "menu":
        p.setPen(pen(color, 3))
        for x in (5, 12, 19):
            p.drawPoint(QPointF(x, 12))
    elif name == "tray":
        p.setPen(pen(color, 2.3))
        line(p, (5, 5), (8.5, 18.5), (12, 9.5), (15.5, 18.5), (19, 5))
        line(p, (3.5, 21.5), (20.5, 21.5))
    p.end()
    result = QIcon(px)
    if name == "tray" and MAC:
        result.setIsMask(True)
    return result


class TemplateCard(QAbstractButton):
    def __init__(self, template):
        super().__init__()
        self.template = template
        self.setAccessibleName(template.label)
        self.setCheckable(True)
        self.setMinimumSize(182, 82)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        on = self.isChecked()
        accent = BLUE if on else "#4C5E7B"
        p.setBrush(QColor("#EEF4FF" if on else "#F8FAFF" if self.underMouse() else "#FFFFFF"))
        p.setPen(pen(BLUE if on else "#A3BAE6" if self.underMouse() or self.hasFocus() else "#DDE3ED",
                     1.6 if on else 1))
        p.drawRoundedRect(QRectF(1, 1, w-2, h-2), 11, 11)
        icon(self.template.key, accent).paint(p, 15, (h-24)//2, 24, 24)
        p.setFont(face(15, True))
        p.setPen(QColor(BLUE if on else INK))
        p.drawText(QRectF(50, h/2-23, w-68, 23), LEFT, self.template.label)
        p.setFont(face(12))
        p.setPen(QColor("#49658E" if on else GRAY))
        desc = {"homework": "小四 · 1.5 倍行距", "exam": "五号 · 窄页边距",
                "paper": "公式编号 · 三线表", "finance": "全黑文字 · 简表"}
        from .config import PRESETS
        subtitle = desc[self.template.key] if self.template == PRESETS[self.template.key] else "自定义排版"
        p.drawText(QRectF(50, h/2+2, w-55, 21), LEFT, subtitle)
        if on:
            p.setPen(NONE)
            p.setBrush(QColor(BLUE))
            p.drawEllipse(QPointF(w-18, 18), 8, 8)
            p.setPen(pen("#FFFFFF", 1.8))
            line(p, (w-21.5, 18), (w-19, 20.5), (w-14.5, 15.5))
        p.end()


class Preview(QWidget):
    """Paint a small sample at the selected proportions, without reading the clipboard."""
    def __init__(self, template):
        super().__init__()
        self.template = template
        self.setMinimumHeight(350)
        self.setAccessibleName("A4 版式示意")

    def paintEvent(self, e):
        t = self.template
        exam, paper, finance = t.key == "exam", t.key == "paper", t.key == "finance"
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        ratio = min((self.height()-25)/842, (self.width()-26)/595)
        p.translate((self.width()-595*ratio)/2, (self.height()-842*ratio)/2-3)
        p.scale(ratio, ratio)
        p.setPen(NONE)
        for i in range(1, 15):
            p.setBrush(QColor(40, 62, 102, 3))
            p.drawRoundedRect(QRectF(-i, 7-i, 595+2*i, 842+2*i), 6+i, 6+i)
        p.fillRect(QRectF(0, 0, 595, 842), QColor("white"))
        x, y = t.left*595/210, t.top*842/297
        w = 595-x-t.right*595/210
        p.setClipRect(QRectF(x, y, w, 842-y-t.bottom*842/297))
        body = t.font
        if MAC and body == "宋体":
            body = "Songti SC"
        title = "PingFang SC" if MAC and t.heading == "黑体" else t.heading
        tone = "#131C2A" if not finance else "#080808"

        def words(txt, size, ht, bold=False, align=LEFT, family="", col=tone):
            nonlocal y
            p.setPen(QColor(col))
            p.setFont(face(size, bold, family or (title if bold else body)))
            p.drawText(QRectF(x, y, w, ht), align, txt)
            y += ht

        def paragraph(txt):
            nonlocal y
            step = t.size * t.spacing * 1.26
            p.setPen(QColor(tone))
            f = face(t.size, False, body)
            f.setPointSizeF(t.size * 72 / p.device().logicalDpiY())
            p.setFont(f)
            metrics = QFontMetricsF(f, p.device())
            first = True
            while txt and y < 842:
                inset = 2 * t.size if first and not (exam or finance) else 0
                end = 1
                while end < len(txt) and metrics.horizontalAdvance(txt[:end+1]) <= w-inset:
                    end += 1
                if end < len(txt) and txt[end] in "，。；、：）" and end > 2:
                    end -= 1
                p.drawText(QRectF(x+inset, y, w-inset, step), LEFT, txt[:end])
                txt = txt[end:]
                y += step
                first = False
            y += 9 if not exam else 6

        words({"homework": "函数的极值与最值", "exam": "高等数学复习提纲",
               "paper": "一元线性回归的手算与检验", "finance": "季度经营简报（示例）"}[t.key],
              t.size+(7 if exam else 10), 34, True, LEFT if finance or exam else CENTER)
        y += 12
        if paper:
            sections = ("一、研究方法", "二、拟合结果", "三、残差检验")
            intro = "给定三组样本，采用最小二乘法拟合直线。以自变量的观测值为横坐标、响应值为纵坐标，计算斜率和截距。"
            question = "将每个样本的自变量代入回归方程，即可得到相应的拟合值。表 1 列出了其中两个样本的结果。"
            data = (("样本", "观测值", "拟合值"), ("样本一", "2.00", "1.50"), ("样本二", "3.00", "4.00"))
            note = "第一个样本的观测值比拟合值高 0.50，第二个样本的观测值比拟合值低 1.00。"
            conclusion = "残差等于观测值减去拟合值。计算所有样本的残差后，检查总和是否为零，并计算残差平方和。"
        elif finance:
            sections = ("一、经营概况", "二、关键指标", "三、变动分析")
            intro = "示例公司第二季度营业收入较上季度增长 10%，营业成本增幅低于收入增幅，毛利率上升。下列数据仅用于展示排版。"
            question = "本表比较两个季度的经营情况。收入与成本的计量单位均为万元。"
            data = (("项目", "一季度", "二季度"), ("营业收入", "100.00", "110.00"), ("营业成本", "72.00", "77.00"))
            note = "二季度实现毛利 33 万元，比一季度增加 5 万元。"
            conclusion = "一季度毛利率为 28%，二季度为 30%，环比提高 2 个百分点。分析这一变化的原因，还需进一步比较产品结构和单位成本。"
        else:
            sections = ("一、基本概念", "二、极值的判定", "三、应用举例")
            intro = "如果函数在区间内的某点取得局部极值，且在该点可导，那么该点的一阶导数为零。导数为零的点称为驻点。"
            question = "判断驻点是否为极值点，可以考察导数在该点左右两侧的符号。若符号发生变化，则函数在该点取得极值。"
            data = (("驻点", "导数变号", "结论"), ("第一种情形", "正变负", "极大值"), ("第二种情形", "负变正", "极小值"))
            note = "若导数在驻点两侧保持同号，函数在该点附近的单调性不变，该驻点就不是极值点。"
            conclusion = "以三次函数为例，先求导并解出全部驻点，再划分单调区间。把极值点和区间端点的函数值逐一比较，即可确定闭区间上的最大值和最小值。"
        words(sections[0], t.size+6, 32, True)
        paragraph(intro)
        if not finance:
            y1 = y
            words("ŷ = 2.5 x − 1" if paper else "f ′(x₀) = 0", t.size+8, 44, False, CENTER, t.latin)
            if t.numbers:
                y = y1
                words("(1)", t.size+2, 44, False, RIGHT, t.latin)
        words(sections[1], t.size+6, 34, True)
        paragraph(question)
        if paper:
            words("表 1　观测值与拟合值", t.size+2, 30, False, CENTER)
        ht = 24 if exam else 31
        if not paper:
            p.fillRect(QRectF(x, y, w, ht), QColor("#ECEEF2"))
        for i in range(4):
            p.setPen(pen(tone if i in (0, 1, 3) else "#C1C6D1", 1.8 if i in (0, 3) else 1.1))
            if not paper or i != 2:
                line(p, (x, y), (x+w, y))
            if i == 3:
                break
            for j in range(3):
                p.setPen(QColor(tone))
                p.setFont(face(t.size if i else t.size+1, not i, body if i else title))
                p.drawText(QRectF(x+j*w/3+9, y, w/3-18, ht), RIGHT if j and (finance or paper) else LEFT, data[i][j])
            y += ht
        y += 15
        paragraph(note)
        words(sections[2], t.size+6, 32, True)
        paragraph(conclusion)
        if exam:
            words("四、例题与解法", t.size+6, 32, True)
            paragraph("求函数在闭区间上的最值时，应同时考虑不可导的点、导数为零的点和区间端点。")
            words("f (x) = x³ − 3x，   x ∈ [−2, 2]", t.size+6, 34, False, CENTER, t.latin)
            paragraph("令一阶导数等于零，得到两个驻点。将两个驻点和区间端点代入原式，得到最大值为 2，最小值为 −2。")
            words("五、易错点", t.size+6, 32, True)
            paragraph("极值反映局部变化，最值取决于整个定义域。写出结论时，应注明取值区间及所有使函数达到最值的自变量。")
        p.setClipping(False)
        p.setFont(face(12, False, t.latin))
        p.setPen(QColor(INK))
        p.drawText(QRectF(0, 842-t.bottom*1.2-16, 595, 18), CENTER, "1")
        p.end()
