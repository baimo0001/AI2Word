"""Template editor, manual Markdown input and common visual components."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QWidget, QDialog, QHBoxLayout, QVBoxLayout, QGridLayout, QComboBox,
    QPushButton, QDoubleSpinBox, QLabel, QCheckBox, QPlainTextEdit, QFileDialog,
    QMessageBox, QFrame,
)

from . import ExportError
from .art import icon, BLUE
from .config import PRESETS


STYLE = """
QWidget { color: #162642; font-size: 14px; }
QMainWindow, QDialog, QWidget#panel { background: #FFFFFF; }
QFrame#sidebar { background: #F1F5FC; border-left: 1px solid #E0E7F1; }
QFrame#strip { background: #F6F8FB; border-radius: 10px; }
QFrame#header { background: white; border-bottom: 1px solid #E6EAF1; }
QFrame#bottom { background: white; border-top: 1px solid #E6EAF1; }
QLabel { background: transparent; border: none; }
QLabel#brand { font-size: 23px; font-weight: 750; color: #112344; }
QLabel#section { font-size: 17px; font-weight: 620; }
QLabel#name { font-size: 14px; font-weight: 580; }
QLabel#hint { font-size: 13px; color: #5E6F8B; }
QLabel#small { font-size: 12px; color: #65748B; }
QLabel#green { color: #12715D; font-size: 12px; font-weight: 550; background: #E9F8F1; padding: 5px 10px; border-radius: 12px; }
QLabel#info { font-size: 13px; color: #526580; }
QLabel#bad { font-size: 13px; color: #A54B18; }
QLabel#ok { font-size: 13px; color: #116C56; }
QPushButton { background: white; border: 1px solid #D6DFEE; padding: 8px 14px; border-radius: 8px; font-weight: 520; }
QPushButton:hover { background: #F4F7FE; border-color: #ABBBDB; }
QPushButton:pressed { background: #E9F0FF; }
QPushButton:focus { border-color: #497DE4; }
QPushButton#primary { color: white; background: #235EE7; border: none; font-weight: 610; }
QPushButton#primary:hover { background: #174FD6; }
QPushButton#primary:pressed { background: #1541B9; }
QPushButton#secondary { color: #1C55D8; background: #ECF2FF; border: 1px solid #D6E3FF; font-weight: 610; }
QPushButton#secondary:hover { background: #E2ECFF; border-color: #B4C9FA; }
QPushButton#link, QPushButton#flat { border: none; background: transparent; color: #235BD8; font-size: 13px; font-weight: 550; padding: 5px 6px; border-radius: 6px; }
QPushButton#flat { color: #526580; }
QPushButton#link:hover, QPushButton#flat:hover { background: #EAF0FC; }
QPushButton#link:disabled, QPushButton#flat:disabled, QPushButton:disabled { color: #A0ACC0; }
QDoubleSpinBox, QComboBox, QPlainTextEdit { background: #F9FAFD; color: #14263E; border: 1px solid #D9E1ED; border-radius: 6px; padding: 6px; selection-background-color: #235EE7; }
QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus { border: 1px solid #447BEE; }
QComboBox QAbstractItemView { background: white; color: #162642; selection-background-color: #E7EEFF; selection-color: #132C57; }
QMenu { background: white; border: 1px solid #E0E6EF; padding: 5px; }
QMenu::item { padding: 7px 20px; border-radius: 4px; }
QMenu::item:selected { background: #EAF0FE; }
QMenu::item:disabled { color: #9EAABF; }
QMenu::separator { height: 1px; background: #E5EAF2; margin: 4px 6px; }
QToolTip { background: #182644; color: white; border: none; padding: 5px; }
"""


def label(text, role="hint"):
    view = QLabel(text)
    view.setTextFormat(Qt.TextFormat.PlainText)
    view.setObjectName(role)
    if role == "green":
        view.setFixedHeight(27)
        view.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return view


def button(text, fn, role="link", glyph="", color=BLUE):
    b = QPushButton(text)
    b.setObjectName(role)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setAutoDefault(False)
    if glyph:
        b.setIcon(icon(glyph, color))
        b.setIconSize(QSize(17, 17))
    b.clicked.connect(fn)
    return b


def row(*items, spacing=8):
    line = QHBoxLayout()
    line.setSpacing(spacing)
    for v in items:
        if v is None:
            line.addStretch(1)
        elif isinstance(v, int):
            line.addSpacing(v)
        elif isinstance(v, QWidget):
            line.addWidget(v)
        else:
            line.addLayout(v)
    return line


def styled(view, role):
    view.setObjectName(role)
    view.style().unpolish(view)
    view.style().polish(view)


class Editor(QDialog):
    def __init__(self, parent, template):
        super().__init__(parent)
        self.setWindowTitle("编辑模板")
        self.setMinimumWidth(500)
        self.template = template
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 24)
        layout.setSpacing(15)
        layout.addLayout(row(label(template.label, "section"), None,
                             button("恢复默认值", lambda: self.load(PRESETS[template.key]))))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(12)
        self.inputs = {}
        families = ["宋体", "黑体", "仿宋", "楷体", "Songti SC", "PingFang SC",
                    "Times New Roman", "Arial", "Calibri"]
        for i, (key, name) in enumerate((("font", "正文字体"), ("heading", "标题字体"), ("latin", "西文字体"))):
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItems(families)
            combo.setAccessibleName(name)
            self.inputs[key] = combo
            grid.addWidget(label(name), i, 0)
            grid.addWidget(combo, i, 1, 1, 3)
        for idx, (key, name) in enumerate((("size", "字号"), ("spacing", "行距"), ("top", "上边距"),
                                            ("bottom", "下边距"), ("left", "左边距"), ("right", "右边距"))):
            box = QDoubleSpinBox()
            box.setAccessibleName(name)
            box.setMinimumWidth(119)
            box.setDecimals(2 if key == "spacing" else 1)
            box.setRange(*((8, 26) if key == "size" else (1, 3) if key == "spacing" else (8, 50)))
            box.setSingleStep(0.05 if key == "spacing" else 0.5)
            box.setSuffix(" 磅" if key == "size" else " 倍" if key == "spacing" else " mm")
            self.inputs[key] = box
            r, c = 3+idx//2, (idx % 2)*2
            grid.addWidget(label(name), r, c)
            grid.addWidget(box, r, c+1)
        layout.addLayout(grid)
        self.numbers = QCheckBox("对独立成行的公式连续编号")
        layout.addWidget(self.numbers)
        layout.addWidget(label("可输入本机字体名。小四为 12 磅，五号为 10.5 磅。", "small"))
        layout.addWidget(label("已在整理的合集可通过「重排合集」应用新设置。", "small"))
        layout.addLayout(row(None, button("取消", self.reject, ""), button("保存设置", self.commit, "primary")))
        self.load(template)

    def load(self, t):
        for key, box in self.inputs.items():
            if isinstance(box, QComboBox):
                box.setCurrentText(getattr(t, key))
            else:
                box.setValue(getattr(t, key))
        self.numbers.setChecked(t.numbers)

    def commit(self):
        values = {k: b.currentText().strip() if isinstance(b, QComboBox) else b.value()
                  for k, b in self.inputs.items()}
        try:
            self.template = replace(self.template, **values, numbers=self.numbers.isChecked()).checked()
        except ExportError as err:
            QMessageBox.warning(self, "请检查模板", str(err))
            return
        self.accept()


class InputDialog(QDialog):
    def __init__(self, parent, mode):
        super().__init__(parent)
        self.setWindowTitle("粘贴或导入 Markdown")
        self.resize(650, 490)
        self.source = None
        self.action = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(23, 18, 23, 20)
        layout.setSpacing(13)
        self.title = label("直接粘贴 Markdown，或打开本地文件。")
        layout.addLayout(row(self.title, None, button("打开文件…", self.pick, "link", "folder")))
        self.body = QPlainTextEdit()
        self.body.setPlaceholderText("在这里粘贴或编辑回答…")
        layout.addWidget(self.body)
        layout.addLayout(row(label("所选模板　" + mode, "small"), None,
                             button("追加到合集", lambda: self.choose("append"), ""),
                             button("导出 Word", lambda: self.choose("export"), "primary")))

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择 Markdown 文件", "",
                                               "文本文件 (*.md *.markdown *.txt)")
        if path:
            try:
                src = Path(path).resolve()
                contents = src.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as err:
                QMessageBox.warning(self, "请使用 UTF-8 文本", str(err))
                return
            self.source = src.parent
            self.title.setText("将读取文件目录内的相对路径配图。")
            self.body.setPlainText(contents)

    def choose(self, action):
        if self.body.toPlainText().strip():
            self.action = action
            self.accept()
        else:
            self.body.setFocus()
