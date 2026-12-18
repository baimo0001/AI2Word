"""Final A4 print layout. Keep Pandoc's native lists, runs, links, tables and OMML."""
from __future__ import annotations

from io import BytesIO
import re
from unicodedata import east_asian_width

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT as Stop
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from docx.text.paragraph import Paragraph

from .config import Template


def element(name, **attrs):
    el = OxmlElement("w:" + name)
    for key, value in attrs.items():
        el.set(qn("w:" + key), str(value))
    return el


def setprop(parent, name, **attrs):
    for prev in parent.findall(qn("w:" + name)):
        parent.remove(prev)
    child = element(name, **attrs)
    parent.append(child)
    return child


def font(style, east, latin, size, *, bold=None):
    style.font.name = latin
    style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    fonts.attrib.clear()
    for key, name in (("eastAsia", east), ("ascii", latin), ("hAnsi", latin), ("cs", latin)):
        fonts.set(qn("w:" + key), name)
    setprop(rpr, "szCs", val=round(size * 2))
    setprop(rpr, "color", val="000000")


def field(p, code, cached):
    """A normal, updateable Word field with a result for non-Word viewers."""
    p.add_run()._r.append(element("fldChar", fldCharType="begin"))
    inst = element("instrText")
    inst.set(qn("xml:space"), "preserve")
    inst.text = f" {code} "
    p.add_run()._r.append(inst)
    p.add_run()._r.append(element("fldChar", fldCharType="separate"))
    p.add_run(str(cached))
    p.add_run()._r.append(element("fldChar", fldCharType="end"))


def setup(doc, t: Template):
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    for side in ("left", "right", "top", "bottom"):
        setattr(section, side + "_margin", Mm(getattr(t, side)))
    section.footer_distance = Mm(min(t.bottom * 0.42, 12))
    section.header_distance = Mm(min(t.top * 0.45, 12))
    exam = t.key == "exam"
    for style in doc.styles:
        for c in style.element.xpath(".//w:color"):
            c.attrib.clear()
            c.set(qn("w:val"), "000000")
    if "Source Code" not in doc.styles:
        doc.styles.add_style("Source Code", WD_STYLE_TYPE.PARAGRAPH).base_style = doc.styles["Normal"]
    for name in ("Normal", "Body Text", "First Paragraph", "Compact", "Block Text",
                 "Source Code", "Caption", "Table Caption", "Image Caption", "Footnote Text"):
        if name not in doc.styles:
            continue
        st = doc.styles[name]
        small = ("Caption" in name or name in ("Source Code", "Footnote Text"))
        font(st, t.font, t.latin, min(10.5, t.size) if small else t.size)
        fmt = st.paragraph_format
        fmt.space_after = Pt(0 if exam else 2 if name == "Compact" else 4)
        fmt.space_before = Pt(0)
        fmt.line_spacing = float(min(t.spacing, 1.15) if small else t.spacing)
        fmt.widow_control = not exam
        if "Caption" in name:
            fmt.alignment = Align.CENTER
            st.font.italic = False
            fmt.space_before = Pt(2 if exam else 5)
            fmt.keep_with_next = name == "Table Caption"
        if name == "Block Text":
            fmt.left_indent = Mm(4 if exam else 7)
            fmt.right_indent = Mm(3)
    font(doc.styles["Verbatim Char"], t.font, "Consolas", min(t.size, 10.5))
    doc.styles["Hyperlink"].font.underline = True
    for level in range(1, 10):
        offset = ((3, 1.5, 0.5) if exam else (6, 3, 1.5))
        size = t.size + (offset[level - 1] if level <= 3 else 0)
        name = f"Heading {level}"
        st = doc.styles[name]
        font(st, t.heading, t.latin, size, bold=True)
        if name + " Char" in doc.styles:
            font(doc.styles[name + " Char"], t.heading, t.latin, size, bold=True)
        fmt = st.paragraph_format
        fmt.space_before = Pt((4 if exam else 11) if level == 1 else (3 if exam else 8))
        fmt.space_after = Pt(2 if exam else 5)
        fmt.line_spacing = 1.0 if exam else 1.15
        fmt.keep_with_next = fmt.keep_together = True
        if level == 1 and t.key in ("paper", "homework"):
            fmt.alignment = Align.CENTER
    footer = section.footer.paragraphs[0]
    footer.alignment = Align.CENTER
    footer.paragraph_format.space_after = Pt(0)
    footer.paragraph_format.line_spacing = 1.0
    field(footer, "PAGE", 1)
    for run in footer.runs:
        run.font.size = Pt(9)
        run.font.name = t.latin
    for attr in ("author", "last_modified_by", "comments", "subject", "keywords"):
        setattr(doc.core_properties, attr, "")
    return 210 - t.left - t.right


def numbered_equation(p, block, width, num):
    # A centered tab and a right tab retain an editable, non-floating equation.
    fmt = p.paragraph_format
    fmt.tab_stops.add_tab_stop(Mm(width / 2), Stop.CENTER)
    fmt.tab_stops.add_tab_stop(Mm(width - 0.4), Stop.RIGHT)
    p.alignment = Align.LEFT
    p.add_run("\t")
    for eq in block.findall(qn("m:oMath")):
        p._p.append(eq)
    p._p.remove(block)
    p.add_run("\t(")
    field(p, r"SEQ Equation \* ARABIC", num)
    p.add_run(")")


def numbered_caption(p, kind, n):
    label, code = ("表", "Table") if kind == "table" else ("图", "Figure")
    p.style = "Table Caption" if kind == "table" else "Image Caption"
    p.paragraph_format.first_line_indent = Pt(0)
    p.alignment = Align.CENTER
    if re.match(r"^\s*" + label + r"\s*[一二三四五六七八九十0-9]", p.text):
        return
    saved = [x for x in p._p if x.tag != qn("w:pPr")]
    p.add_run(label + " ")
    field(p, f"SEQ {code} \\* ARABIC", n)
    if saved:
        p.add_run("　")
        for child in saved:
            p._p.append(child)


def measure(text):
    return sum(2 if east_asian_width(ch) in "WFA" else 1 for ch in text)


def columns(rows, width):
    """Cap the effect of very long descriptions on short numeric columns."""
    weights = []
    for cells in zip(*rows):
        lengths = [max(1, measure(cell.text) + 5 * len(cell._tc.xpath(".//m:oMath")))
                   for cell in cells]
        weights.append(max(5, min(max(lengths), 46), min(34, lengths[0] + 1)) ** 0.77)
    total = sum(weights) or 1
    return [width * (0.26 / len(weights) + 0.74 * w / total) for w in weights]


def table_format(table, t, width):
    exam, paper, report = t.key == "exam", t.key == "paper", t.key == "finance"
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    pr = table._tbl.tblPr
    setprop(pr, "tblW", type="dxa", w=round(Mm(width).twips))
    borders = setprop(pr, "tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        if paper or report:
            visible = edge in ("top", "bottom") or (report and edge == "insideH")
            color = "B9BCC0" if edge == "insideH" else "000000"
            size = 4 if edge == "insideH" else 10
        else:
            visible, color, size = True, "AAB5C1", 4
        borders.append(element(edge, val="single" if visible else "nil", sz=size, color=color))
    pad = setprop(pr, "tblCellMar")
    for side in ("top", "left", "bottom", "right"):
        value = (22 if exam else 59) if side in ("top", "bottom") else (60 if exam else 100)
        pad.append(element(side, type="dxa", w=value))
    rows = [(row, row.cells) for row in table.rows]
    if not rows:
        return
    widths = columns([cells for _, cells in rows], width)
    for col, w in zip(table.columns, widths):
        col.width = Mm(w)
    for i, (row, cells) in enumerate(rows):
        rpr = row._tr.get_or_add_trPr()
        if i == 0:
            setprop(rpr, "tblHeader", val="1")
        if all(len(c.text) < 320 for c in cells):
            setprop(rpr, "cantSplit")
        for j, cell in enumerate(cells):
            if j < len(widths):
                cell.width = Mm(widths[j])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            props = cell._tc.get_or_add_tcPr()
            if i == 0:
                if not paper:
                    setprop(props, "shd", fill="F0F0F0" if report else "E8EEF4", val="clear")
                edge = setprop(props, "tcBorders")
                edge.append(element("bottom", val="single", sz=6, color="000000" if paper or report else "8492A1"))
            for p in cell.paragraphs:
                fmt = p.paragraph_format
                fmt.first_line_indent = Pt(0)
                fmt.space_after = fmt.space_before = Pt(0)
                fmt.line_spacing = 1.0 if exam else 1.15
                fmt.keep_with_next = i == 0 and len(rows) > 1
                if p.alignment is None and (report or paper) and re.fullmatch(
                        r"[ \d,.\-+()%％¥€$￥]+", p.text.strip()):
                    p.alignment = Align.RIGHT
                for run in p.runs:
                    run.font.size = Pt(t.size if exam else max(8, t.size - 1))
                    if i == 0:
                        run.bold = True


def layout(raw: bytes, t: Template, title: str):
    t.checked()
    doc = Document(BytesIO(raw))
    # Some readers display the Unicode overline accent as an acute accent.
    # The native OMML bar operator works in both Word and LibreOffice.
    for accent in doc.element.xpath(".//m:acc[m:accPr/m:chr[@m:val='‾']]"):
        accent.tag = qn("m:bar")
        props = accent.find(qn("m:accPr"))
        props.tag = qn("m:barPr")
        pos = props.find(qn("m:chr"))
        pos.tag = qn("m:pos")
        pos.set(qn("m:val"), "top")
    width = setup(doc, t)
    doc.core_properties.title = title[:200]
    paper, exam = t.key == "paper", t.key == "exam"
    displays = figures = 0
    for index, p in enumerate(doc.paragraphs):
        fmt = p.paragraph_format
        tag = p._p.xpath("./w:pPr/w:pStyle/@w:val")
        style = tag[0] if tag else ""
        is_list = bool(p._p.xpath("./w:pPr/w:numPr"))
        if index == 0 and style.startswith("Heading"):
            fmt.space_before = Pt(0)
        if style == "SourceCode":
            p.style = "Source Code"
            fmt.left_indent = Mm(3)
            setprop(p._p.get_or_add_pPr(), "shd", fill="F4F5F6")
        elif style in ("BodyText", "FirstParagraph") and not is_list and t.key in ("homework", "paper"):
            fmt.first_line_indent = Pt(2 * t.size)
            fmt.alignment = Align.JUSTIFY
        elif style in ("Figure", "CaptionedFigure"):
            p.alignment = Align.CENTER
            fmt.keep_with_next = style == "CaptionedFigure"
        elif style == "ImageCaption" and paper:
            figures += 1
            numbered_caption(p, "figure", figures)
        block = p._p.find(qn("m:oMathPara"))
        if block is not None:
            displays += 1
            fmt.first_line_indent = Pt(0)
            fmt.space_before = fmt.space_after = Pt(1 if exam else 4)
            fmt.line_spacing = 1.0 if exam else 1.15
            fmt.keep_together = True
            p.alignment = Align.CENTER
            if t.numbers and not p.text.strip() and not is_list:
                numbered_equation(p, block, width, displays)
    for n, table in enumerate(doc.tables, 1):
        if paper:
            before = table._tbl.getprevious()
            prev = Paragraph(before, doc) if before is not None and before.tag == qn("w:p") else None
            if prev is None or (prev.style.name != "Table Caption" and
                                not re.match(r"^表\s*[一二三四五六七八九十0-9]", prev.text.strip())):
                prev = doc.add_paragraph()
                table._tbl.addprevious(prev._p)
            numbered_caption(prev, "table", n)
        table_format(table, t, width)
    for shape in doc.inline_shapes:
        scale = min(1, Mm(width) / max(shape.width, 1), Mm(260 - t.top - t.bottom) / max(shape.height, 1))
        if scale < 1:
            shape.width, shape.height = int(shape.width * scale), int(shape.height * scale)
    if t.key == "finance":
        for c in doc.element.xpath(".//w:color"):
            c.attrib.clear()
            c.set(qn("w:val"), "000000")
    out = BytesIO()
    doc.save(out)
    return out.getvalue(), dict(formulas=len(doc.element.xpath(".//m:oMath")),
                                tables=len(doc.tables), figures=len(doc.inline_shapes))
