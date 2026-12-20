"""Read inherited formatting and patch only the selected properties in document.xml."""
from __future__ import annotations

from io import BytesIO
import re
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.parser import element_class_lookup
from lxml import etree

from .. import ExportError

MAIN = "word/document.xml"
SIDES = ("top", "bottom", "left", "right")
# Units stored in the XML, per user-facing unit.
SCALE = {"line": 240, "before": 20, "after": 20, "margin": 1440 / 2.54, "size": 2}
UNITS = {"line": "倍", "before": "磅", "after": "磅", "margin": "cm", "size": "磅"}
SPECIAL = re.compile(r"heading|title|caption|toc|index|sourcecode|verbatim|equation|"
                     r"figure|footnote|endnote|bibliography|标题|题注|目录|代码|图注|表注|脚注|公式", re.I)


def w(name):
    return qn("w:" + name)


def xml(raw):
    # Preserve whitespace, including XML text nodes consisting entirely of spaces.
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    parser.set_element_class_lookup(element_class_lookup)
    tree = etree.fromstring(raw, parser)
    if tree.getroottree().docinfo.doctype:
        raise ExportError("文档含有不支持的 XML 声明，请用 Word 另存为 DOCX。")
    return tree


def _parts(raw):
    with ZipFile(BytesIO(raw)) as archive:
        if len(set(archive.namelist())) != len(archive.infolist()):
            raise ExportError("DOCX 内存在重名部件，请用 Word 另存后重试。")
        if sum(i.file_size for i in archive.infolist()) > 256 * 1024**2:
            raise ExportError("文档解压后超过 256 MiB，请压缩图片后重试。")
        return {name: archive.read(name) for name in archive.namelist()}


def _check_parts(parts):
    if MAIN not in parts or b"wordprocessingml.document.main+xml" not in parts.get("[Content_Types].xml", b""):
        raise ExportError("请选择普通 .docx 文件。暂不支持模板或含宏的文档。")
    for name, data in parts.items():
        if name.lower().startswith("_xmlsignatures/") or name.lower().endswith("vbaproject.bin"):
            raise ExportError("暂不支持带数字签名或宏的文档。")
        if name.endswith(".rels"):
            for rel in xml(data):
                if rel.get("TargetMode") == "External" and not rel.get("Type", "").endswith("/hyperlink"):
                    raise ExportError("文档引用了外部资源，请先把链接的图片或对象嵌入文档。")


def _value(layers, tag, attr="val", default=None):
    """Resolve each attribute separately. A direct 'after' needn't override inherited 'line'."""
    for node in layers:
        if node is not None:
            prop = node.find(w(tag))
            if prop is not None and prop.get(w(attr)) is not None:
                return prop.get(w(attr))
    return default


class Styles:
    def __init__(self, tree):
        self.styles = {s.get(w("styleId")): s for s in tree.findall(w("style"))}
        self.default = next((k for k, s in self.styles.items() if s.get(w("type")) == "paragraph"
                             and s.get(w("default")) in ("1", "true")), "Normal")
        self.ppr = tree.find(f"{w('docDefaults')}/{w('pPrDefault')}/{w('pPr')}")
        self.rpr = tree.find(f"{w('docDefaults')}/{w('rPrDefault')}/{w('rPr')}")

    def chain(self, key):
        seen = set()
        while key in self.styles and key not in seen:
            seen.add(key)
            style = self.styles[key]
            yield style
            key = _value([style], "basedOn")


def _protected(styles):
    for style in styles:
        for name in (style.get(w("styleId")), _value([style], "name")):
            if name and SPECIAL.search(name.replace(" ", "")):
                return True
    return False


def _text_runs(p):
    # Don't enter drawings, text boxes, revisions, field instructions or OMML.
    return p.xpath("./w:r[w:t] | ./w:hyperlink/w:r[w:t]")


def _positions(root):
    return root.iter(w("p"), w("r"), w("pgMar"))


def _write(node, key, value, side):
    if key == "margin":
        node.set(w(side), str(value))
    elif key == "size":
        props = node.get_or_add_rPr()
        size = props.get_or_add_sz()
        size.set(w("val"), str(value))
        cs = props.find(w("szCs"))
        if cs is None:
            cs = OxmlElement("w:szCs")
            size.addnext(cs)
        cs.set(w("val"), str(value))
    else:
        spacing = node.get_or_add_pPr().get_or_add_spacing()
        spacing.set(w(key), str(value))
        if key == "line":
            spacing.set(w("lineRule"), "auto")


def _content(raw):
    """Compare the full tree, including field instructions, breaks, math and revisions.

    Ignore only layout attributes and the containers made empty by removing them.
    """
    root = xml(raw)
    omit = {w("spacing"): ("line", "lineRule", "after", "before"),
            w("pgMar"): SIDES, w("sz"): ("val",), w("szCs"): ("val",),
            w("pPr"): (), w("rPr"): ()}
    for node in reversed(list(root.iter(*omit))):
        for attr in omit[node.tag]:
            node.attrib.pop(w(attr), None)
        if not node.attrib and not len(node) and not node.text and not node.tail:
            node.getparent().remove(node)
    return etree.tostring(root, method="c14n")


class Layout:
    def __init__(self, raw):
        self.raw = raw
        self.values = {key: set() for key in SCALE}
        self.sites = []
        self.hints = []
        try:
            self.parts = _parts(raw)
            _check_parts(self.parts)
            root = xml(self.parts[MAIN])
            if root.tag != w("document") or root.find(w("body")) is None:
                raise ExportError("不支持这种 Word 格式，请用 Word 另存为标准 .docx。")
            styles = Styles(xml(self.parts["word/styles.xml"]) if "word/styles.xml" in self.parts
                            else OxmlElement("w:styles"))
            self._read(root, styles)
        except (BadZipFile, RuntimeError, etree.XMLSyntaxError, ValueError, KeyError) as err:
            raise ExportError("无法读取 DOCX，请检查文件是否损坏、加密或包含特殊格式。") from err

    def _read(self, root, styles):
        positions = {node: i for i, node in enumerate(_positions(root))}
        self.han = set()
        for text in root.xpath("./w:body/w:p/w:r/w:t/text()"):
            self.han.update(re.findall(r"[\u3400-\u9fff]", text))
            if len(self.han) >= 80:
                break

        def record(node, key, value, side=None):
            self.values[key].add(value)
            self.sites.append((positions[node], key, value, side))

        breaks = len(root.xpath('.//w:br[@w:type="page"]'))
        starts, special = 0, set()
        for p in root.body.findall(w("p")):
            chain = list(styles.chain(_value([p.pPr], "pStyle", default=styles.default)))
            props = [p.pPr, *(s.find(w("pPr")) for s in chain), styles.ppr]
            for prop in props:
                if prop is not None and (start := prop.find(w("pageBreakBefore"))) is not None:
                    starts += start.get(w("val"), "1") not in ("0", "false", "off")
                    break
            if _protected(chain) or int(_value(props, "outlineLvl", default=9)) < 9:
                continue
            # Numbered display equations in AI2Word's paper preset use a Body Text
            # paragraph and store the number as ordinary runs around a SEQ field.
            if p.find(qn("m:oMathPara")) is not None or (
                p.find(qn("m:oMath")) is not None and
                re.search(r"\bSEQ\s+Equation\b", "".join(p.xpath(".//w:instrText/text()")), re.I)
            ):
                continue
            runs = _text_runs(p)
            if not runs or not any((r.text or "").strip() for r in runs):
                continue
            if _value(props, "spacing", "lineRule", "auto") == "auto":
                record(p, "line", int(_value(props, "spacing", "line", 240)))
            else:
                special.add("固定值或最小值行距")
            for key in ("before", "after"):
                auto = _value(props, "spacing", key + "Autospacing")
                if auto in ("1", "true", "on") or _value(props, "spacing", key + "Lines") is not None:
                    special.add("自动或按行计算的段距")
                    continue
                record(p, key, int(_value(props, "spacing", key, 0)))

            inherited = [*(s.find(w("rPr")) for s in chain), styles.rpr]
            for r in runs:
                char = list(styles.chain(_value([r.rPr], "rStyle")))
                fonts = [r.rPr, *(s.find(w("rPr")) for s in char), *inherited]
                if _protected(char) or _value(fonts, "vertAlign", default="baseline") != "baseline":
                    continue
                size = _value(fonts, "sz")
                record(r, "size", int(size) if size is not None else None)

        sections = root.xpath("./w:body/w:sectPr | ./w:body/w:p/w:pPr/w:sectPr")
        for section in sections:
            margins = section.find(w("pgMar"))
            if margins is None:
                special.add("未指定的页边距")
                continue
            for side in SIDES:
                value = margins.get(w(side))
                if value is None or int(value) < 0:
                    special.add("未指定或为负的页边距")
                else:
                    record(margins, "margin", int(value), side)
        if breaks or starts or len(sections) > 1:
            self.hints.append(f"原文有 {breaks} 个手动分页符、{starts} 处段前分页、"
                              f"{max(0, len(sections)-1)} 个分节符，这些设置会保留。")
        if special:
            self.hints.append("保留" + "、".join(sorted(special)) + "。")
        if root.xpath(".//w:tbl"):
            self.hints.append("表格内的格式保持原样，跨页表格可能影响分页。")

    def summary(self, plan=None):
        result = {}
        for key, values in self.values.items():
            mapped = (plan or {}).get(key, {})
            actual = {mapped.get(v, v) for v in values}
            numbers = sorted(x / SCALE[key] for x in actual if x is not None)
            parts = []
            if numbers:
                lo, hi = (f"{n:.2f}".rstrip("0").rstrip(".") for n in (numbers[0], numbers[-1]))
                parts.append((lo if lo == hi else f"{lo}–{hi}") + " " + UNITS[key])
            if None in actual:
                parts.append("默认")
            result[key] = "、".join(parts) or "—"
        return result

    def build(self, plan):
        if not plan:
            return self.raw
        root = xml(self.parts[MAIN])
        nodes = list(_positions(root))
        for index, key, old, side in self.sites:
            if old in plan.get(key, {}):
                _write(nodes[index], key, plan[key][old], side)
        data = etree.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)
        out = BytesIO()
        with ZipFile(out, "w", ZIP_DEFLATED) as archive:
            for name, part in self.parts.items():
                archive.writestr(name, data if name == MAIN else part)
        return out.getvalue()

    def verify(self, candidate):
        try:
            other = _parts(candidate)
            valid = (self.parts.keys() == other.keys()
                     and all(data == other[k] for k, data in self.parts.items() if k != MAIN)
                     and _content(self.parts[MAIN]) == _content(other[MAIN]))
        except (BadZipFile, RuntimeError, ValueError, etree.LxmlError):
            valid = False
        if not valid:
            raise ExportError("完整性检查未通过，正文、结构或附件发生变化。未保存副本。")
