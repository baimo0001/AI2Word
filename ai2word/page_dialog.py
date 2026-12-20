"""Qt front end for the same OneMorePage engine used by the Mac application."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal, Slot
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDoubleSpinBox, QFileDialog,
                               QGridLayout, QSpinBox, QVBoxLayout, QWidget)

from .dialogs import button, label, row, styled
from .onemorepage import optimize
from .onemorepage.layout import UNITS
from .onemorepage.search import PARAMETERS


class PageWorker(QThread):
    progress = Signal(int, int)

    def __init__(self, source, **options):
        super().__init__()
        self.source, self.options = source, options
        self.report = self.error = None

    def run(self):
        try:
            self.report = optimize(self.source, **self.options, progress=self.progress.emit,
                                   cancelled=self.isInterruptionRequested)
        except Exception as err:
            self.error = str(err) or type(err).__name__


class PageDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("就差两行 · OneMorePage")
        self.setMinimumWidth(600)
        self.worker = self.source = self.info = self.saved = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 21, 24, 21)
        layout.setSpacing(15)
        self.choose = button("选择 Word 文档…", self.pick, "secondary")
        recent = parent.last_file or (parent.active or {}).get("file")
        self.recent = button("使用最近文档", lambda: self.inspect(recent))
        self.recent.setVisible(bool(recent))
        layout.addLayout(row(label("就差两行", "section"), None, self.recent, self.choose))
        self.name = label("请选择已有的 DOCX，副本将保存在原文旁。")
        self.name.setWordWrap(True)
        layout.addWidget(self.name)
        self.form = QWidget()
        form = QVBoxLayout(self.form)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(12)
        self.target = QSpinBox()
        self.target.setRange(1, 9999)
        self.target.setAccessibleName("目标页数")
        self.target.setSuffix(" 页")
        self.count = label("", "name")
        form.addLayout(row(self.count, None, label("目标页数"), self.target))
        grid = QGridLayout()
        grid.setSpacing(10)
        for col, text in enumerate(("允许调整", "原文", "下限", "上限", "副本")):
            grid.addWidget(label(text), 0, col)
        self.inputs = {}
        for i, (key, (title, minimum, maximum, steps)) in enumerate(PARAMETERS.items(), 1):
            check = QCheckBox(title)
            fields = []
            for which in ("下限", "上限"):
                spin = QDoubleSpinBox()
                spin.setDecimals(2)
                spin.setRange(minimum, maximum)
                spin.setSingleStep(1 / steps)
                spin.setSuffix(" " + UNITS[key])
                spin.setAccessibleName(title + which)
                check.toggled.connect(spin.setEnabled)
                fields.append(spin)
            before, after = label("—", "info"), label("—", "name")
            self.inputs[key] = check, before, *fields, after
            for col, item in enumerate(self.inputs[key]):
                grid.addWidget(item, i, col)
        form.addLayout(grid)
        form.addWidget(label("未勾选的参数保持原样。页边距范围适用于四边，字号以 0.5 磅为单位。"))
        self.form.hide()
        layout.addWidget(self.form)
        self.note = label("LibreOffice 在本机渲染分页，Word 中的页数可能略有差异。")
        self.note.setWordWrap(True)
        self.note.setMinimumHeight(46)
        layout.addWidget(self.note)
        self.close_button = button("关闭", self.reject, "")
        self.run_button = button("优化并另存副本", self.start, "primary")
        self.run_button.setEnabled(False)
        self.open_button = button("打开副本", lambda: parent.view(self.saved), "secondary")
        self.open_button.hide()
        layout.addLayout(row(self.close_button, None, self.open_button, self.run_button))
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择 Word 文档", "", "Word 文档 (*.docx)")
        if path:
            self.inspect(path)

    def inspect(self, path):
        if self.worker:
            return
        self.source, self.info = Path(path), None
        self.name.setText(self.source.name)
        self.name.setToolTip(str(self.source))
        self.form.hide()
        self._submit()

    def start(self):
        if self.worker or not self.info:
            return
        ranges = {k: [lo.value(), hi.value()] for k, (check, _, lo, hi, _) in self.inputs.items()
                  if check.isChecked()}
        if not ranges and self.target.value() != self.info.pages:
            self.message("请至少勾选一个允许调整的参数。", "bad")
            return
        self._submit(target=self.target.value(), ranges=ranges, expected_hash=self.info.source_hash)

    def message(self, text, role="info"):
        styled(self.note, role)
        self.note.setText(text)

    def _submit(self, **options):
        self.message("正在渲染原文…")
        for item in (self.form, self.choose, self.recent, self.run_button):
            item.setEnabled(False)
        self.close_button.setText("停止")
        self.open_button.hide()
        for *_, after in self.inputs.values():
            after.setText("—")
        self.worker = PageWorker(self.source, **options)
        self.worker.finished.connect(self.finished_job)
        self.worker.progress.connect(self.show_progress)
        self.worker.start()

    @Slot(int, int)
    def show_progress(self, trials, pages):
        self.message(f"第 {trials} 次渲染，共 {pages} 页。正在检查其他排版方案…")

    @Slot()
    def finished_job(self):
        worker, self.worker = self.worker, None
        report = worker.report
        worker.deleteLater()
        for item in (self.form, self.choose, self.recent):
            item.setEnabled(True)
        self.close_button.setText("关闭")
        if worker.error:
            self.message(worker.error, "bad")
        elif report.status == "inspected":
            self.info = report
            self.target.setValue(max(1, report.pages - 1))
            self.count.setText(f"原文 {report.pages} 页")
            for key, (check, before, lo, hi, _) in self.inputs.items():
                check.setEnabled(key in report.suggested)
                check.setChecked(key in report.enabled)
                before.setText(report.original[key])
                for spin, value in zip((lo, hi), report.suggested.get(key, (0, 0))):
                    spin.setValue(value)
                    spin.setEnabled(check.isChecked())
            self.form.show()
            self.message("LibreOffice 实测分页，Word 中的结果可能略有差异。" + "".join(report.hints))
        else:
            if report.verified:
                self.saved = report.file
                self.open_button.show()
                for key, (*_, after) in self.inputs.items():
                    after.setText(report.final[key])
            self.message(report.message + (f"\n{report.file.name}" if report.file else ""),
                         "bad" if report.status == "unmatched" else "ok")
        self.run_button.setEnabled(self.info is not None)

    def reject(self):
        if self.worker:
            self.worker.requestInterruption()
            self.message("正在停止…")
        else:
            super().reject()

    def shutdown(self):
        if self.worker:
            self.worker.requestInterruption()
            self.worker.wait()
