"""AI2Word desktop launcher and script entry point."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import os
import subprocess
import sys

from ai2word import __version__, ExportError
from ai2word.config import PRESETS, Settings
from ai2word.export import Exporter


def clipboard():
    if sys.platform == "darwin":
        return subprocess.check_output(["/usr/bin/pbpaste", "-Prefer", "txt"],
                                       env={**os.environ, "LC_ALL": "en_US.UTF-8"}).decode("utf-8")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    return app.clipboard().text()


def cli(args=None):
    ap = argparse.ArgumentParser(description="AI2Word · 把剪贴板或 Markdown 文件排版为本地 Word 文档。")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("gui", help="启动桌面版和全局快捷键")
    pages = sub.add_parser("optimize", help="就差两行 · 实测 DOCX 页数，按目标另存副本",
                           description="只指定文件时检查原文。指定范围时仅调整列出的参数，省略全部范围时保留字号。")
    pages.add_argument("input", type=Path, help="已有 .docx 文档")
    pages.add_argument("--pages", "--target", type=int, help="精确目标页数")
    pages.add_argument("-o", "--output", type=Path, help="副本路径，默认另存到原文旁")
    for key, detail in (("line", "倍数行距"), ("before", "段前间距（磅）"), ("after", "段后间距（磅）"),
                        ("margin", "四边页边距（厘米）"), ("size", "正文字号（磅）")):
        pages.add_argument("--" + key, type=float, nargs=2, metavar=("MIN", "MAX"), help=detail)
    for action, detail in (("export", "导出新文档"), ("append", "连续追加到合集"),
                           ("undo", "撤销合集最后一条"), ("rebuild", "重新排版当前合集"),
                           ("finish", "结束合集，保留 Word 文档，清除本地合集记录"),
                           ("status", "查看合集状态"), ("settings", "显示模板设置和配置路径")):
        parser = sub.add_parser(action, help=detail)
        if action in ("export", "append", "rebuild"):
            parser.add_argument("-m", "--mode", choices=PRESETS, help="选择模板，缺省沿用已保存的设置")
        if action in ("export", "append"):
            parser.add_argument("input", nargs="?", help="UTF-8 文件，- 代表标准输入，省略时读取剪贴板")
            parser.add_argument("-o", "--output", type=Path, help="新文档的 .docx 路径")
        if action == "append":
            parser.add_argument("--allow-repeat", action="store_true", help="允许重复追加相同的回答")
    a = ap.parse_args(args)
    if a.action == "gui":
        if sys.platform == "darwin":
            from ai2word.mac_app import launch_native
            launch_native()
        from ai2word.gui import launch
        return launch()
    try:
        if a.action == "optimize":
            from ai2word.onemorepage import optimize
            from ai2word.onemorepage.search import PARAMETERS
            ranges = {key: getattr(a, key) for key in PARAMETERS if getattr(a, key)}
            if a.pages is None and (ranges or a.output):
                pages.error("设置范围或输出文件时请指定 --pages。")
            report = optimize(a.input, a.pages, ranges=ranges or None, output=a.output)
            print(json.dumps(asdict(report), ensure_ascii=False, default=str))
            return 2 if report.status == "unmatched" else 0
        settings = Settings()
        exporter = Exporter(settings)
        if a.action == "settings":
            print(settings.file)
            print(json.dumps(settings.data(), ensure_ascii=False, indent=2))
            return 0
        if a.action == "status":
            print(json.dumps(exporter.status(), ensure_ascii=False, indent=2))
            return 0
        if a.action == "finish":
            print(exporter.finish())
            return 0
        base, text = None, None
        if a.action in ("export", "append"):
            if a.input == "-":
                text = sys.stdin.buffer.read().decode("utf-8-sig")
            elif a.input:
                src = Path(a.input).resolve()
                base, text = src.parent, src.read_text(encoding="utf-8-sig")
            else:
                text = clipboard()
        result = exporter.run(a.action, text, mode=getattr(a, "mode", None),
                              output=getattr(a, "output", None), base=base,
                              allow_repeat=getattr(a, "allow_repeat", False))
        print(json.dumps(asdict(result), ensure_ascii=False, default=str))
        return 0
    except (ExportError, ValueError, OSError, subprocess.SubprocessError) as err:
        print(f"AI2Word  {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    args = [arg for arg in sys.argv[1:] if not arg.startswith("-psn_")]
    if args == ["--mac-request"]:
        from ai2word.mac_app import serve_request
        raise SystemExit(serve_request())
    raise SystemExit(cli(args or ["gui"]))
