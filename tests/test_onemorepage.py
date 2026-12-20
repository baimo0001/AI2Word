"""Coverage for the OOXML patcher, discrete search, failure paths and real pagination."""
from __future__ import annotations

from io import BytesIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm, Pt

from ai2word import ExportError
from ai2word.mac_app import handle
from ai2word.onemorepage import optimize
from ai2word.onemorepage.layout import Layout, MAIN
from ai2word.onemorepage.render import soffice
from ai2word.onemorepage.search import search


def change(raw, name, fn):
    out = BytesIO()
    with ZipFile(BytesIO(raw)) as src, ZipFile(out, "w") as dest:
        for file in src.namelist():
            data = src.read(file)
            dest.writestr(file, fn(data) if name == file else data)
    return out.getvalue()


def sample():
    doc = Document()
    body = doc.styles["Normal"]
    body.font.size = Pt(12)
    body.paragraph_format.line_spacing = 1.5
    body.paragraph_format.space_after = Pt(6)
    body.paragraph_format.space_before = Pt(0)
    custom = doc.styles.add_style("My Body", WD_STYLE_TYPE.PARAGRAPH)
    custom.base_style = body
    section = doc.sections[0]
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Cm(2.54)
    section.header.paragraphs[0].text = "Header"
    doc.add_heading("标题", level=1)
    p = doc.add_paragraph("  中文\tTest ", style=custom)
    p.paragraph_format.space_before = Pt(3)
    p.add_run("2").font.superscript = True
    p._p.append(parse_xml(f'<m:oMath {nsdecls("m")}><m:r><m:t>y+x</m:t></m:r></m:oMath>'))
    doc.add_table(1, 1).cell(0, 0).text = "表格"
    return doc


class PageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "已有文档.docx"
        sample().save(self.file)
        self.raw = self.file.read_bytes()

    def test_selected_formatting_only(self):
        layout = Layout(self.raw)
        self.assertEqual(layout.summary(), {"line": "1.5 倍", "size": "12 磅", "before": "3 磅",
                                            "after": "6 磅", "margin": "2.54 cm"})
        out = layout.build({"after": {120: 60}, "size": {24: 23}, "margin": {1440: 1304}})
        layout.verify(out)
        doc = Document(BytesIO(out))
        self.assertIsNone(doc.paragraphs[0].runs[0].font.size)
        p = doc.paragraphs[1]
        self.assertEqual(p.runs[0].font.size.pt, 11.5)
        self.assertIsNone(p.runs[1].font.size)
        self.assertTrue(p.runs[1].font.superscript)
        self.assertIsNone(doc.tables[0].cell(0, 0).paragraphs[0].runs[0].font.size)
        self.assertEqual(p.paragraph_format.space_before.pt, 3)
        self.assertEqual(p.paragraph_format.space_after.pt, 3)
        self.assertIsNone(p.paragraph_format.line_spacing)
        self.assertAlmostEqual(doc.sections[0].right_margin.cm, 2.3, places=2)
        self.assertEqual(p.text, "  中文\tTest 2")
        self.assertEqual(p._p.xpath(".//m:t/text()"), ["y+x"])
        with ZipFile(self.file) as original, ZipFile(BytesIO(out)) as candidate:
            self.assertEqual(original.namelist(), candidate.namelist())
            for name in original.namelist():
                if name != MAIN:
                    self.assertEqual(original.read(name), candidate.read(name))

    def test_integrity_rejects_changed_text_structure_math_and_headers(self):
        layout = Layout(self.raw)
        for name, old, new in ((MAIN, b"Test", b"test"), (MAIN, b"y+x", b"y-x"),
                               (MAIN, b"<w:tab/>", b"<w:br/>"),
                               ("word/header1.xml", b"Header", b"Changed")):
            with self.subTest(old=old), self.assertRaisesRegex(ExportError, "完整性"):
                layout.verify(change(self.raw, name, lambda v: v.replace(old, new)))

    def test_mixed_sections_and_fixed_leading(self):
        doc = sample()
        doc.add_paragraph("固定行距").paragraph_format.line_spacing = Pt(19)
        doc.add_section().left_margin = Cm(3)
        doc.add_page_break()
        doc.save(self.file)
        layout = Layout(self.file.read_bytes())
        self.assertIn("固定值", "".join(layout.hints))
        self.assertIn("1 个手动分页符", "".join(layout.hints))
        self.assertEqual(layout.summary()["margin"], "2.54–3 cm")
        out = layout.build({"line": {360: 300}, "margin": {1701: 1440}})
        layout.verify(out)
        updated = Document(BytesIO(out))
        self.assertEqual(updated.paragraphs[2].paragraph_format.line_spacing.pt, 19)
        self.assertEqual(updated.paragraphs[1].paragraph_format.line_spacing, 1.25)
        self.assertEqual([s.left_margin.twips for s in updated.sections], [1440, 1440])

    def test_numbered_equation_is_not_body_text(self):
        from ai2word.word import field
        doc = sample()
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.15
        p._p.append(parse_xml(f'<m:oMath {nsdecls("m")}><m:r><m:t>y</m:t></m:r></m:oMath>'))
        field(p, r"SEQ Equation \* ARABIC", 1)
        doc.save(self.file)
        layout = Layout(self.file.read_bytes())
        self.assertEqual(layout.summary()["line"], "1.5 倍")
        out = layout.build({"size": {24: 20}, "line": {360: 312, 276: 240}})
        layout.verify(out)
        p = Document(BytesIO(out)).paragraphs[-1]
        self.assertEqual(p.paragraph_format.line_spacing, 1.15)
        self.assertTrue(all(r.font.size is None for r in p.runs))

    def test_validation_and_no_overwrite(self):
        for opts in (dict(target=0), dict(target=True), dict(target=-2), dict(target=1.5),
                     dict(ranges={"after": [7, 2]}), dict(ranges={"line": [float("nan"), 2]}),
                     dict(ranges={"size": [10.2, 12]}), dict(ranges={"margin": [0, 1]}),
                     dict(ranges={"not_a_field": [0, 1]}), dict(target=1, output=self.file),
                     dict(target=2, output=self.root / "copy.pdf"), dict(expected_hash="stale")):
            with self.subTest(opts=opts), self.assertRaises(ExportError):
                optimize(self.file, **opts)
        self.assertEqual(self.file.read_bytes(), self.raw)
        self.file.write_bytes(b"not a zip")
        with self.assertRaises(ExportError):
            optimize(self.file, 2)

    @patch("ai2word.onemorepage.render")
    def test_range_and_file_match_final_render(self, render):
        def pages(data, *_):
            # A discontinuous wrap threshold in native Word units.
            return (2 if max(Layout(data).values["line"]) <= 341 else 3), None
        render.side_effect = pages
        result = optimize(self.file, 2, ranges={"line": [1.25, 1.5]})
        self.assertEqual((result.status, result.original_pages, result.pages), ("matched", 3, 2))
        self.assertEqual(result.final["line"], "1.42 倍")
        self.assertEqual(result.final["size"], "12 磅")
        self.assertEqual(result.trials, render.call_count)
        self.assertTrue(result.verified)
        self.assertEqual(result.file.read_bytes(), render.call_args.args[0])
        self.assertEqual(self.file.read_bytes(), self.raw)
        again = optimize(self.file, 2, ranges={"line": [1.42, 1.42]})
        self.assertNotEqual(again.file, result.file)
        self.assertEqual(again.file.name, "已有文档_就差两行 (2).docx")

    @patch("ai2word.onemorepage.render", return_value=(3, None))
    def test_noop_and_unmatched_do_not_write(self, render):
        same = optimize(self.file, 3)
        self.assertEqual(same.status, "unchanged")
        self.assertEqual(render.call_count, 1)
        failed = optimize(self.file, 2, ranges={"size": [11.5, 12]})
        self.assertEqual(failed.status, "unmatched")
        self.assertIsNone(failed.file)
        self.assertEqual(failed.pages, 3)
        self.assertEqual(list(self.root.iterdir()), [self.file])

    @patch("ai2word.onemorepage.render")
    def test_unstable_pagination_and_source_edits(self, render):
        render.side_effect = [(3, None), (2, None), (3, None)]
        with self.assertRaisesRegex(ExportError, "复核"):
            optimize(self.file, 2, ranges={"after": [3, 3]})
        render.side_effect = [(3, None), (2, None), (2, None)]
        with self.assertRaisesRegex(ExportError, "更新"):
            optimize(self.file, 2, ranges={"after": [3, 3]},
                     progress=lambda *_: self.file.write_bytes(b"edited"))
        self.assertEqual(list(self.root.iterdir()), [self.file])
        self.assertEqual(self.file.read_bytes(), b"edited")

    @patch("ai2word.onemorepage.render")
    def test_cancellation_and_save_race(self, render):
        render.return_value = (2, None)
        with self.assertRaisesRegex(ExportError, "停止"):
            optimize(self.file, 1, cancelled=lambda: render.called)
        out = self.root / "copy.docx"
        render.side_effect = [(3, None), (2, None), (2, None)]
        with self.assertRaisesRegex(ExportError, "已存在"):
            optimize(self.file, 2, ranges={"before": (0, 0)}, output=out,
                     progress=lambda *_: out.write_bytes(b"other file"))
        self.assertEqual(out.read_bytes(), b"other file")

    def test_search_priorities_growth_and_small_grid(self):
        values = Layout(self.raw).values
        winner = search(values, {"size": (10, 12), "margin": (2, 2.54)}, 3, 2,
                        lambda p: 2 if p.get("margin", {}).get(1440, 1440) < 1400 else 3)
        self.assertEqual(set(winner), {"margin"})
        larger = search(values, {"size": (12, 14)}, 1, 2, lambda p: 2 if p["size"][24] >= 26 else 1)
        self.assertEqual(larger, {"size": {24: 26}})
        # Only an interior point works. Neither endpoint meets the target.
        rare = search(values, {"after": (5.8, 6)}, 3, 2,
                      lambda p: 2 if p["after"][120] == 118 else 3)
        self.assertEqual(rare, {"after": {120: 118}})

    def test_missing_renderer(self):
        with patch.dict(os.environ, {"AI2WORD_SOFFICE": str(self.root / "unavailable")}):
            with self.assertRaisesRegex(ExportError, "LibreOffice"):
                optimize(self.file, 1)

    @patch("ai2word.onemorepage.render")
    def test_missing_chinese_glyphs_block_export(self, render):
        from pypdf import PdfWriter
        doc = Document()
        doc.add_paragraph("实验记录应该完整保留每个测点的温度变化。")
        doc.save(self.file)
        pdf = self.root / "blank.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        writer.write(pdf)
        render.return_value = 1, pdf
        with self.assertRaisesRegex(ExportError, "汉字"):
            optimize(self.file, 1)

    def test_real_pagination_and_bridge(self):
        try:
            soffice()
        except ExportError:
            self.skipTest("real pagination requires LibreOffice")
        doc = Document()
        normal = doc.styles["Normal"]
        normal.font.name, normal.font.size = "Times New Roman", Pt(12)
        normal.paragraph_format.line_spacing = 2.0
        normal.paragraph_format.space_after = Pt(0)
        for i in range(31):
            doc.add_paragraph(f"Sample {i+1}")
        doc.save(self.file)
        job = dict(source=str(self.file), preview=str(self.root))
        info = handle(dict(action="optimize", pageJob=job))["pagination"]
        self.assertEqual((info["status"], info["pages"]), ("inspected", 2))
        events = []
        job.update(target=1, ranges={"line": [1, 1.1]}, expected_hash=info["source_hash"])
        result = handle(dict(action="optimize", pageJob=job), lambda *event: events.append(event))["pagination"]
        self.assertTrue(result["verified"])
        self.assertEqual(events, [(1, 2), (2, 1)])
        from pypdf import PdfReader
        self.assertEqual(len(PdfReader(self.root / "original.pdf").pages), 2)
        self.assertEqual(len(PdfReader(self.root / "result.pdf").pages), 1)
        self.assertEqual(len(Document(result["file"]).paragraphs), 31)
        doc.add_page_break()
        doc.add_paragraph("New page")
        doc.save(self.file)
        self.assertEqual(optimize(self.file, 1, ranges={"line": [1, 1]}).status, "unmatched")


if __name__ == "__main__":
    unittest.main()
