"""A virtual display has its own clipboard and does not touch the system clipboard."""
from __future__ import annotations

from importlib.util import find_spec
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch


@unittest.skipUnless(find_spec("PySide6"), "桌面端测试需要 PySide6-Essentials")
class DesktopTest(unittest.TestCase):
    def test_page_dialog_range_and_copy(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "AI2WORD_HOME": folder, "QT_QPA_PLATFORM": "offscreen"
        }):
            from PySide6.QtWidgets import QApplication
            from docx import Document
            from ai2word.gui import application, Window, Settings
            from ai2word.page_dialog import PageDialog
            from ai2word.onemorepage.layout import Layout
            app = QApplication.instance() or application()
            win = Window(Settings(), register=False)
            source = Path(folder) / "test.docx"
            doc = Document()
            doc.add_paragraph("OneMorePage").paragraph_format.line_spacing = 1.5
            doc.save(source)
            dialog = PageDialog(win)

            def wait():
                deadline = time.monotonic() + 10
                while dialog.worker is not None and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertIsNone(dialog.worker)

            with patch("ai2word.onemorepage.render", side_effect=[(2, None), (2, None), (1, None), (1, None)]):
                dialog.show()
                dialog.inspect(source)
                wait()
                self.assertEqual(dialog.target.value(), 1)
                self.assertFalse(dialog.inputs["size"][0].isChecked())
                for key, (check, _, lo, hi, _) in dialog.inputs.items():
                    check.setChecked(key == "line")
                dialog.inputs["line"][2].setValue(1.42)
                dialog.inputs["line"][3].setValue(1.42)
                dialog.run_button.click()
                wait()
                self.assertEqual(Layout(dialog.saved.read_bytes()).summary()["line"], "1.42 倍")
                self.assertEqual(dialog.inputs["line"][-1].text(), "1.42 倍")
            dialog.close()
            win.shutdown()
            win.deleteLater()
            app.processEvents()

    def test_clipboard_queue_editor_and_resume(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "AI2WORD_HOME": folder, "QT_QPA_PLATFORM": "offscreen"
        }):
            from PySide6.QtCore import QMimeData
            from ai2word.gui import application, Window, Settings, Editor
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance() or application()
            self.assertEqual(app.platformName(), "offscreen")
            cfg = Settings()
            cfg.output = Path(folder) / "docs"
            win = Window(cfg, register=False)
            win.show()
            app.processEvents()
            win.cards["exam"].click()
            editor = Editor(win, cfg.templates["exam"])
            editor.inputs["size"].setValue(11.0)
            editor.commit()
            self.assertEqual(editor.template.size, 11.0)
            self.assertEqual(Settings().mode, "exam")
            for i in (1, 2, 3):
                data = QMimeData()
                data.setData("text/markdown", f"# 第 {i} 题\n\n$y_{i}$".encode())
                data.setText("应优先取 Markdown")
                app.clipboard().setMimeData(data)
                win.actions["append"].click()
            app.clipboard().setText("# 单独导出")
            win.actions["export"].click()
            deadline = time.monotonic() + 30
            while win.worker is not None and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(0.01)
            app.processEvents()
            win.shutdown()
            self.assertIsNone(win.worker)
            self.assertEqual(win.active["count"], 3)
            self.assertEqual(win.active["latest"], "第 3 题")
            self.assertEqual(win.active["mode"], "exam")
            self.assertEqual(len(list(cfg.output.glob("*.docx"))), 2)
            from docx import Document
            doc = Document(win.active["file"])
            self.assertEqual(len(doc.element.xpath(".//m:oMath")), 3)
            app.clipboard().clear()
            win.hide()
            win.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
