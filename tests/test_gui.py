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
    def test_clipboard_queue_editor_and_resume(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "AI2WORD_HOME": folder, "QT_QPA_PLATFORM": "offscreen"
        }):
            from PySide6.QtCore import QMimeData
            from ai2word.gui import application, Window, Settings, Editor
            app = application()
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
