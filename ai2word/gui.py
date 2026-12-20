"""Desktop front end. Clipboard reads only happen on explicit actions."""
from __future__ import annotations

from collections import deque
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QObject, QThread, QTimer, Signal, QLockFile, QSize, QUrl, Slot
from PySide6.QtGui import QDesktopServices, QIcon, QAction, QKeySequence, QPalette, QColor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QMessageBox,
    QFrame, QSystemTrayIcon, QMenu, QFileDialog, QButtonGroup, QSizePolicy, QLabel,
)

from . import ExportError, __version__
from . import hotkeys
from .config import Settings, PRESETS, app_dir
from .art import TemplateCard, Preview, icon, logo, MAC, BLUE, GRAY, CENTER
from .dialogs import Editor, InputDialog, STYLE, row, label, button, styled
from .export import Exporter

KEYS = {"export": "⌃ ⌥ W", "append": "⌃ ⌥ A"} if MAC else {
    "export": "Ctrl Alt W", "append": "Ctrl Alt A"}


def shortened(view, text, width):
    view.setText(view.fontMetrics().elidedText(text, Qt.TextElideMode.ElideMiddle, width))
    view.setToolTip(text)


def open_local(path):
    if not path or not Path(path).exists() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
        raise ExportError("暂时无法打开，请检查文件路径或默认打开方式。")


class Runner(QThread):
    completed = Signal(object, str)

    def __init__(self, settings, params):
        super().__init__()
        self.exporter = Exporter(settings)
        self.params = params

    def run(self):
        try:
            r = self.exporter.run(**self.params)
        except Exception as err:
            self.completed.emit(None, str(err) or type(err).__name__)
        else:
            self.completed.emit(r, "")


class Toast(QLabel):
    def __init__(self):
        super().__init__(None, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setFixedWidth(340)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)

    def notify(self, message, warn=False):
        color = "#793C18" if warn else "#152D52"
        self.setStyleSheet("color: white; background: " + color +
                           "; border-radius: 11px; padding: 14px 19px; font-size: 14px;")
        self.setText("AI2Word    " + message[:176])
        self.adjustSize()
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 18, screen.top()+16)
        self.show()
        self.timer.start(5200 if warn else 2300)


class Window(QMainWindow):
    shortcut = Signal(str)

    def __init__(self, settings, register=True):
        super().__init__()
        self.cfg = settings
        self.exporter = Exporter(settings)
        self.last_file = None
        self.queue = deque()
        self.worker = None
        self.active = None
        self.quitting = False
        self.toast = Toast()
        self.setWindowTitle("AI2Word")
        self.resize(904, 618)
        self.setMinimumSize(874, 590)
        self.setWindowIcon(QIcon(logo()))
        self.shortcut.connect(self.hot_action, Qt.ConnectionType.QueuedConnection)
        self.keys = hotkeys.install(self.shortcut.emit) if register else hotkeys.NoHotkeys()
        panel = QWidget()
        panel.setObjectName("panel")
        self.setCentralWidget(panel)
        whole = QVBoxLayout(panel)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        header = QFrame()
        header.setObjectName("header")
        brand_icon = QLabel()
        mark = logo(114)
        mark.setDevicePixelRatio(3)
        brand_icon.setPixmap(mark)
        self.location = button(" 保存位置", self.folder_menu, "flat", "folder", "#516480")
        self.location.setToolTip(str(self.cfg.output))
        top = row(brand_icon, label("AI2Word", "brand"), 4, label("AI 回答一键导出 Word"),
                  None, button("就差两行…", self.one_more_page, "secondary"),
                  label("●  本地运行", "green"), 3, self.location, spacing=10)
        top.setContentsMargins(27, 0, 24, 0)
        header.setLayout(top)
        header.setFixedHeight(74)
        whole.addWidget(header)
        middle = QHBoxLayout()
        middle.setSpacing(0)
        whole.addLayout(middle, 1)
        left = QVBoxLayout()
        left.setContentsMargins(29, 21, 29, 20)
        left.setSpacing(0)
        middle.addLayout(left, 59)
        self.edit_button = button(" 编辑模板", self.edit, "link", "tune")
        left.addLayout(row(label("排版模板", "section"), None, self.edit_button))
        left.addSpacing(12)
        grid = QGridLayout()
        grid.setSpacing(11)
        self.group = QButtonGroup(self)
        self.cards = {}
        for i, (key, t) in enumerate(self.cfg.templates.items()):
            card = TemplateCard(t)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            card.setMaximumHeight(107)
            self.group.addButton(card)
            self.cards[key] = card
            card.clicked.connect(lambda checked=False, k=key: self.select(k))
            grid.addWidget(card, i//2, i % 2)
        left.addLayout(grid, 2)
        left.addSpacing(22)
        left.addLayout(row(label("从剪贴板导出", "section"), None,
                           button("粘贴编辑或导入文件…", self.manual)))
        left.addSpacing(12)
        self.actions = {}
        act = QHBoxLayout()
        act.setSpacing(11)
        for key, title, role, glyph in (("export", "导出 Word", "primary", "export"),
                                        ("append", "追加到合集", "secondary", "append")):
            shortcut = "" if key in self.keys.unavailable else "    " + KEYS[key]
            b = button(" " + title + shortcut, lambda checked=False, a=key: self.from_clip(a),
                       role, glyph, "#FFFFFF" if key == "export" else BLUE)
            b.setAccessibleName(title)
            b.setIconSize(QSize(19, 19))
            b.setFixedHeight(49)
            b.setStyleSheet("font-size: 15px; border-radius: 10px; padding: 6px;")
            self.actions[key] = b
            act.addWidget(b, 1)
        left.addLayout(act)
        left.addSpacing(17)
        strip = QFrame()
        strip.setObjectName("strip")
        strip.setMinimumHeight(76)
        mark = QLabel()
        mark.setPixmap(icon("stack", "#5976A9").pixmap(24, 24))
        self.collection_name = label("连续追加", "name")
        self.collection_detail = label("", "small")
        short = QVBoxLayout()
        short.setSpacing(3)
        short.addWidget(self.collection_name)
        short.addWidget(self.collection_detail)
        self.open_active = button("打开", self.open_collection)
        self.more = button("", self.collection_menu, "flat", "menu", GRAY)
        self.more.setToolTip("重排、撤销或结束合集")
        self.more.setAccessibleName("合集选项")
        box = row(mark, 1, short, None, self.open_active, self.more, spacing=6)
        box.setContentsMargins(16, 10, 12, 10)
        strip.setLayout(box)
        left.addWidget(strip)
        side = QFrame()
        side.setObjectName("sidebar")
        middle.addWidget(side, 41)
        right = QVBoxLayout(side)
        right.setContentsMargins(24, 20, 24, 20)
        right.setSpacing(4)
        right.addLayout(row(label("版式预览", "name"), None, label("A4  ·  示例", "small")))
        self.preview = Preview(self.cfg.templates[self.cfg.mode])
        right.addWidget(self.preview, 1)
        self.summary = label("", "info")
        self.summary.setAlignment(CENTER)
        right.addWidget(self.summary)
        footer = QFrame()
        footer.setObjectName("bottom")
        footer.setFixedHeight(53)
        self.note = label("", "info")
        self.open_last = button("打开文档", self.open_latest)
        self.open_last.hide()
        bottom = row(self.note, None, self.open_last, button("打开文件夹", self.open_folder, "flat", "folder", GRAY))
        bottom.setContentsMargins(28, 0, 23, 0)
        footer.setLayout(bottom)
        whole.addWidget(footer)
        self.prepare_tray()
        self.select(self.cfg.mode, save=False)
        if self.keys.unavailable:
            bad = "、".join(KEYS[key] for key in self.keys.unavailable)
            self.status(f"快捷键 {bad} 不可用，可用窗口按钮或菜单栏导出。", "bad")
        else:
            self.status("复制 Markdown 回答后按快捷键即可导出。关闭窗口后可在菜单栏继续使用。")
        self.refresh()
        app = QApplication.instance()
        app.aboutToQuit.connect(self.shutdown)
        app.applicationStateChanged.connect(self.on_app_state)

    def prepare_tray(self):
        self.tray = QSystemTrayIcon(icon("tray", "#101A2A") if MAC else QIcon(logo()), self)
        self.tray.setToolTip("AI2Word")
        self.menu = QMenu(self)
        self.menu.addAction("打开 AI2Word", self.reveal)
        self.menu.addSeparator()
        for key, title in (("export", "导出 Word"), ("append", "追加到合集")):
            self.menu.addAction(title + ("    " + KEYS[key] if key not in self.keys.unavailable else ""),
                                lambda checked=False, k=key: self.from_clip(k))
        self.tray_collection = self.menu.addAction("打开当前合集", self.open_collection)
        self.menu.addAction("就差两行…", self.one_more_page)
        presets = self.menu.addMenu("排版模板")
        self.menu_modes = {}
        for k, t in self.cfg.templates.items():
            item = presets.addAction(t.label, lambda checked=False, value=k: self.select(value))
            item.setCheckable(True)
            self.menu_modes[k] = item
        self.menu.addAction("打开输出文件夹", self.open_folder)
        self.menu.addSeparator()
        self.quit_action = QAction("退出 AI2Word", self)
        self.quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        self.quit_action.setMenuRole(QAction.MenuRole.NoRole)
        self.quit_action.triggered.connect(self.quit_all)
        self.addAction(self.quit_action)
        self.menu.addAction(self.quit_action)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda reason: self.reveal() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def select(self, key, save=True):
        self.cfg.mode = key
        if save:
            self.persist()
        t = self.cfg.templates[key]
        self.cards[key].setChecked(True)
        self.cards[key].template = t
        self.cards[key].update()
        for k, item in self.menu_modes.items():
            item.setChecked(k == key)
        self.preview.template = t
        self.preview.update()
        text = f"{t.font}   ·   {t.size:g} 磅   ·   {t.spacing:g} 倍行距"
        shortened(self.summary, text, 306)
        if self.active:
            self.refresh()

    def persist(self):
        try:
            self.cfg.save()
        except OSError as err:
            self.status(f"无法保存配置，{err}", "bad")

    def status(self, text, kind="info"):
        styled(self.note, kind)
        shortened(self.note, text, max(485, self.width()-292))

    def refresh(self):
        try:
            self.active = self.exporter.status()
        except (ExportError, OSError) as err:
            self.status(str(err), "bad")
            return
        self.tray_collection.setEnabled(bool(self.active))
        self.more.setVisible(bool(self.active))
        self.open_active.setVisible(bool(self.active))
        if self.active:
            s = self.active
            title = Path(s["file"]).stem
            shortened(self.collection_name, title, 280)
            self.collection_name.setToolTip(s["file"])
            name = PRESETS[s["mode"]].label
            self.collection_detail.setText(f"共 {s['count']} 条   ·   追加沿用「{name}」")
            self.actions["append"].setToolTip(f"沿用「{name}」。如需更换模板，请点合集右侧菜单。")
        else:
            self.collection_name.setText("尚未创建合集")
            self.collection_name.setToolTip("")
            self.collection_detail.setText("首次追加会新建 Word 文件，之后每条回答都存入同一份。")
            self.actions["append"].setToolTip("使用当前模板创建合集")

    @Slot(str)
    def hot_action(self, action):
        self.from_clip(action, True)

    def from_clip(self, action, hot=False):
        if QApplication.activeModalWidget():
            self.toast.notify("请先关闭设置或编辑窗口。", True)
            return
        mime = QApplication.clipboard().mimeData()
        if mime and mime.hasFormat("text/markdown"):
            text = bytes(mime.data("text/markdown")).decode("utf-8", errors="replace")
        else:
            text = mime.text() if mime and mime.hasText() else ""
        if not text.strip():
            msg = "剪贴板没有文字，请先复制一段 Markdown 回答。"
            self.status(msg, "bad")
            self.toast.notify(msg, True)
            return
        self.enqueue(action, text, popup=hot or not self.isActiveWindow())

    def enqueue(self, action, text=None, base=None, popup=False):
        mode = self.cfg.mode if action in ("export", "rebuild") else None
        self.queue.append((dict(action=action, text=text, base=base, mode=mode), popup))
        if self.worker is None:
            self.start_next()

    def start_next(self):
        if not self.queue:
            self.more.setEnabled(True)
            self.edit_button.setEnabled(True)
            if self.quitting:
                QApplication.quit()
            return
        params, self.popup = self.queue.popleft()
        self.more.setEnabled(False)
        self.edit_button.setEnabled(False)
        self.status("正在本地排版…")
        self.operation = params["action"]
        self.worker = Runner(self.cfg, params)
        self.worker.completed.connect(self.completed)
        self.worker.finished.connect(self.worker_done)
        self.worker.start()

    @Slot(object, str)
    def completed(self, result, error):
        if error:
            self.status(error, "bad")
            self.toast.notify(error, True)
            return
        self.last_file = result.file
        self.open_last.show()
        self.refresh()
        snippet = {"export": "已导出 Word", "append": f"已追加至第 {result.count} 条",
                   "undo": f"已撤销，剩余 {result.count} 条", "rebuild": "已重排合集"}[self.operation]
        if result.warnings:
            info = " ".join(result.warnings)
            self.status(info, "bad")
            self.toast.notify(snippet + "\n" + info, True)
        else:
            self.status(snippet + "　" + result.file.name, "ok")
            if self.popup or not self.isActiveWindow():
                self.toast.notify(snippet + "\n" + result.file.name)

    @Slot()
    def worker_done(self):
        old = self.worker
        self.worker = None
        old.deleteLater()
        self.start_next()

    def edit(self):
        key = self.cfg.mode
        dlg = Editor(self, self.cfg.templates[key])
        if dlg.exec():
            self.cfg.templates[key] = dlg.template
            self.select(key)
            self.status(f"已更新「{dlg.template.label}」模板。", "ok")

    def manual(self):
        dlg = InputDialog(self, self.cfg.templates[self.cfg.mode].label)
        if dlg.exec():
            self.enqueue(dlg.action, dlg.body.toPlainText(), base=dlg.source)

    def collection_menu(self):
        self.refresh()
        if not self.active:
            return
        menu = QMenu(self)
        mode = self.cfg.templates[self.cfg.mode].label
        menu.addAction(f"按「{mode}」重排合集", lambda: self.enqueue("rebuild"))
        undo = menu.addAction("撤销最后一条", self.undo)
        undo.setEnabled(self.active["count"] > 1)
        menu.addSeparator()
        menu.addAction("结束合集…", self.finish)
        menu.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))

    def undo(self):
        if QMessageBox.question(self, "撤销最后一条", "从合集移除最后追加的回答并更新 Word 文件？",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.enqueue("undo")

    def finish(self):
        if QMessageBox.question(self, "结束合集", "保留 Word 文件并清除本机的追加记录？\n下次追加将自动创建一份新合集。",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try:
                self.last_file = self.exporter.finish()
                self.open_last.show()
                self.refresh()
                self.status("合集已结束，Word 文件已保留。", "ok")
            except (ExportError, OSError) as err:
                self.status(str(err), "bad")

    def one_more_page(self):
        from .page_dialog import PageDialog
        self.reveal()
        dialog = PageDialog(self)
        dialog.exec()
        dialog.deleteLater()

    def folder_menu(self):
        menu = QMenu(self)
        location = menu.addAction(str(self.cfg.output))
        location.setEnabled(False)
        menu.addAction("打开文件夹", self.open_folder)
        menu.addAction("更改保存位置…", self.choose_folder)
        menu.exec(self.location.mapToGlobal(self.location.rect().bottomRight()))

    def choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, "选择 Word 保存位置", str(self.cfg.output))
        if path:
            self.cfg.output = Path(path)
            self.persist()
            self.location.setToolTip(path)
            self.status("已更改新文档的位置。现有合集继续写入原路径。", "ok")

    def open_folder(self):
        try:
            self.cfg.output.mkdir(parents=True, exist_ok=True)
            open_local(self.cfg.output)
        except (ExportError, OSError) as err:
            self.status(str(err), "bad")

    def open_collection(self):
        self.refresh()
        if self.active:
            self.view(self.active["file"])

    def open_latest(self):
        self.view(self.last_file)

    def view(self, file):
        try:
            open_local(file)
        except ExportError as err:
            self.status(str(err), "bad")

    def reveal(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.refresh()

    def on_app_state(self, state):
        if state == Qt.ApplicationState.ApplicationActive and not self.isVisible() and not self.quitting:
            self.reveal()

    def closeEvent(self, event):
        if self.tray.isVisible() and not self.quitting:
            self.hide()
            event.ignore()
        else:
            event.accept()
            self.quit_all()

    def quit_all(self):
        self.quitting = True
        if self.worker:
            self.status("正在完成排版，保存后会自动退出。")
        else:
            QApplication.quit()

    def shutdown(self):
        self.quitting = True
        self.keys.close()
        self.tray.hide()
        if self.worker:
            self.worker.wait()


def application():
    app = QApplication([sys.argv[0]])
    app.setApplicationName("AI2Word")
    app.setApplicationDisplayName("AI2Word")
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    palette = app.palette()
    for role, color in (("Window", "#FFFFFF"), ("WindowText", "#162642"), ("Base", "#FFFFFF"),
                        ("Text", "#162642"), ("Button", "#FAFBFE"), ("ButtonText", "#172642"),
                        ("Highlight", BLUE), ("HighlightedText", "#FFFFFF")):
        palette.setColor(getattr(QPalette.ColorRole, role), QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(logo()))
    return app


def launch():
    app = application()
    try:
        app_dir().mkdir(parents=True, exist_ok=True, mode=0o700)
        lock = QLockFile(str(app_dir() / "window.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            QMessageBox.information(None, "AI2Word", "AI2Word 已在运行，请在菜单栏或系统托盘打开。")
            return 0
        win = Window(Settings())
        win.show()
    except (ExportError, OSError) as err:
        QMessageBox.warning(None, "无法启动 AI2Word", str(err))
        return 1
    return app.exec()
