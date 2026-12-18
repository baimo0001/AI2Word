"""Exercise the real Pandoc writer; keep all state in a temporary folder."""
from __future__ import annotations

from dataclasses import replace
import base64
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn

from ai2word import ExportError
from ai2word.config import Settings, PRESETS
from ai2word.export import Exporter
from ai2word.markdown import clean, parse, compose

MD = r"""#微积分

由 $x^2$ 和 \(a+b\) 可知
\[
  f(x)=\frac{1}{2}
\]
$$\int_0^1 x^2\,dx=\frac{1}{3}$$

---

1. **代入**
2. 核对

| 量 | 数值 |
|:--|--:|
| 面积 | $\pi$ |
| 备注 | 甲<br>乙 |
结束
"""


class ExportTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        mock = patch.dict(os.environ, {"AI2WORD_HOME": str(self.base / "local")})
        mock.start()
        self.addCleanup(mock.stop)
        self.cfg = Settings()
        self.cfg.output = self.base / "paper"
        self.cfg.save()
        self.engine = Exporter()

    def test_real_omml_and_tables(self):
        result = self.engine.run("export", MD, mode="paper")
        doc = Document(result.file)
        self.assertEqual(result.warnings, [])
        self.assertEqual(doc.paragraphs[0].style.name, "Heading 1")
        self.assertEqual(doc.paragraphs[0].text, "微积分")
        self.assertEqual(len(doc.element.xpath(".//m:oMath")), 5)
        self.assertEqual(len(doc.element.xpath(".//m:f")), 2)
        self.assertEqual(len(doc.element.xpath(".//w:numPr")), 2)
        self.assertEqual(len(doc.tables), 1)
        self.assertEqual(doc.tables[0].cell(2, 1).text, "甲\n乙")
        self.assertTrue(doc.tables[0]._tbl.xpath(".//w:tblHeader"))
        self.assertEqual(doc.paragraphs[-1].text, "结束")
        self.assertFalse(self.cfg.session.exists())
        with ZipFile(result.file) as z:
            self.assertIsNone(z.testzip())
            content = z.read("word/document.xml").decode()
            self.assertEqual(content.count("SEQ Equation"), 2)
            self.assertIn("SEQ Table", content)
            self.assertIn("PAGE", z.read("word/footer1.xml").decode())
            self.assertNotIn("$$", content)
            self.assertNotIn("---", content)

    def test_modes_and_customization(self):
        for key, template in PRESETS.items():
            with self.subTest(key=key):
                result = self.engine.run("export", MD, mode=key)
                doc = Document(result.file)
                style = doc.styles["Body Text"]
                self.assertEqual(style.font.size.pt, template.size)
                self.assertEqual(style.paragraph_format.line_spacing, template.spacing)
                self.assertEqual(style.element.xpath(".//w:rFonts")[0].get(qn("w:eastAsia")), "宋体")
                self.assertAlmostEqual(doc.sections[0].page_width.mm, 210, places=1)
                self.assertAlmostEqual(doc.sections[0].left_margin.mm, template.left, places=1)
                if key == "finance":
                    for el in doc.styles.element.xpath(".//w:color"):
                        self.assertEqual(el.get(qn("w:val")), "000000")
        self.cfg.templates["exam"] = replace(PRESETS["exam"], font="楷体", size=11.5,
                                             left=17, spacing=1.3, numbers=True)
        self.cfg.save()
        custom = Exporter().run("export", MD, mode="exam")
        doc = Document(custom.file)
        self.assertEqual(doc.styles["Normal"].font.size.pt, 11.5)
        self.assertIn('w:eastAsia="楷体"', doc.styles["Body Text"].element.xml)
        self.assertAlmostEqual(doc.sections[0].left_margin.mm, 17, places=1)
        self.assertIn("SEQ Equation", doc.element.xml)
        with self.assertRaises(ExportError):
            replace(PRESETS["exam"], left=100.0).checked()

    def test_cleanup_keeps_source(self):
        wrapped = "```markdown\n# 结果\n---\n\n\n\n答复\ue200cite\ue202turn1search1\ue201\n```"
        self.assertEqual(clean(wrapped), "# 结果\n\n答复")
        fenced = "```python\n---\n#文本\n\n\n$x$\n```"
        self.assertEqual(clean(fenced), fenced)
        d = Document(self.engine.run("export", fenced).file)
        self.assertEqual(d.paragraphs[0].style.name, "Source Code")
        self.assertIn("$x$", d.paragraphs[0].text)
        self.assertIn("---", d.paragraphs[0].text)
        self.assertFalse(d.element.xpath(".//m:oMath"))
        self.assertEqual(parse("**二、解题步骤**\n解答。")["blocks"][0]["t"], "Header")

    def test_collection_and_recovery(self):
        first = self.engine.run("append", "求 $x$。", mode="exam")
        second = Exporter().run("append", "求 $y$。")
        self.assertEqual(first.file, second.file)
        self.assertEqual(second.count, 2)
        self.assertEqual(second.mode, "exam")
        self.assertIn("第 2 题", [p.text for p in Document(first.file).paragraphs])
        with self.assertRaises(ExportError):
            self.engine.run("append", "求 $y$。")
        self.assertEqual(Exporter().status()["count"], 2)
        second.file.unlink()
        again = self.engine.run("rebuild", mode="paper")
        self.assertEqual(again.stats["formulas"], 2)
        self.assertEqual(again.mode, "paper")
        self.assertEqual(self.engine.run("undo").count, 1)
        self.assertEqual(self.engine.finish(), first.file)
        self.assertTrue(first.file.exists())
        self.assertIsNone(Exporter().status())

    def test_manual_edits_are_kept(self):
        first = self.engine.run("append", "# 原文")
        edited = Document(first.file)
        edited.add_paragraph("手工编辑")
        edited.save(first.file)
        saved = first.file.read_bytes()
        new = self.engine.run("append", "# 追加")
        self.assertNotEqual(new.file, first.file)
        self.assertTrue(new.warnings)
        self.assertEqual(first.file.read_bytes(), saved)
        self.assertIn("追加", Document(new.file).element.xml)

    def test_never_overwrite_or_export_empty(self):
        path = self.base / "已存在.docx"
        path.write_bytes(b"previous")
        with self.assertRaises(ExportError):
            self.engine.run("export", "样例", output=path)
        self.assertEqual(path.read_bytes(), b"previous")
        for s in ["", "   ", "---\n\n***", "\n__\u005f"]:
            with self.assertRaises(ExportError):
                self.engine.run("append", s)
        self.assertIsNone(self.engine.status())

    def test_local_pictures_only(self):
        img = self.base / "plot.png"
        img.write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+lmioAAAAASUVORK5CYII="))
        r = self.engine.run("export", "![点](plot.png)", mode="paper", base=self.base)
        self.assertEqual(r.stats["figures"], 1)
        self.assertIn("SEQ Figure", Document(r.file).element.xml)
        for uri in ("file:///etc/passwd", "https://example.invalid/remote.png", "plot.png", "../plot.png"):
            with self.subTest(uri=uri):
                item = parse(f"![示意图]({uri})")
                self.assertFalse(any(url in str(item) for url in (uri, "http:")))
                self.assertTrue(item["warnings"])
                self.assertIn("图片未嵌入", str(item["blocks"]))

    def test_lists_money_and_unsupported_tex(self):
        result = self.engine.run("export", "价格为 $100 或 $200。\n- 第一\n- 第二\n\n$$\\unknown{x}$$")
        self.assertTrue(result.warnings)
        d = Document(result.file)
        self.assertIn("$100", d.paragraphs[0].text)
        self.assertIn("unknown", d.element.xml)
        self.assertEqual(len(d.element.xpath(".//w:numPr")), 2)

    def test_distinct_ids(self):
        item = parse("# 同名\n\n[返回](#同名)")
        before = str(item)
        doc, msg = compose([item, item], collection=True)
        self.assertEqual(str(item), before)
        from io import BytesIO
        d = Document(BytesIO(doc))
        self.assertEqual(len(set(d.element.xpath(".//w:bookmarkStart/@w:name"))), 2)

    def test_large_collection(self):
        count = int(os.environ.get("AI2WORD_TEST_COUNT", "6"))
        initial = None
        for i in range(1, count + 1):
            r = Exporter().run("append", f"# 第 {i} 题\n\n$$x_{{{i}}}=1$$\n\n|项|值|\n|--|--|\n|A|{i}|", mode="exam")
            initial = initial or r.file
            self.assertEqual(r.file, initial)
            self.assertEqual((r.count, r.stats["tables"], r.stats["formulas"]), (i, i, i))
        self.assertEqual(len(Document(initial).tables), count)


if __name__ == "__main__":
    unittest.main()
