"""Render private copies with an isolated LibreOffice profile, never the source file."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

from .. import ExportError


def soffice():
    if override := os.environ.get("AI2WORD_SOFFICE"):
        paths = [override]
    else:
        paths = [shutil.which("soffice"), shutil.which("libreoffice")]
        if sys.platform == "darwin":
            paths += [f"{base}/LibreOffice.app/Contents/MacOS/soffice"
                      for base in ("/Applications", "~/Applications")]
            if getattr(sys, "frozen", False):
                local = Path(sys.executable).parent.parent / "Resources" / "soffice-path.txt"
                if local.is_file():
                    paths.insert(0, local.read_text(encoding="utf-8").strip())
        if os.name == "nt":
            paths += [str(Path(os.environ[key]) / "LibreOffice/program/soffice.com")
                      for key in ("ProgramFiles", "ProgramFiles(x86)") if key in os.environ]
    for p in paths:
        if p and (exe := Path(p).expanduser()).is_file() and os.access(exe, os.X_OK):
            return exe.absolute()
    raise ExportError("未找到 LibreOffice。请安装 LibreOffice，或用 AI2WORD_SOFFICE 指定 soffice 路径后重试。")


def check_cancelled(cancelled):
    if cancelled and cancelled():
        raise ExportError("已停止排版，未保存副本。")


def preview_hint(pdf, han, *, inspect=False):
    """Check CJK coverage and estimate text lines on a short last page, never page count."""
    if not pdf or (not inspect and len(han) < 10):
        return None
    from pypdf import PdfReader
    try:
        with pdf.open("rb") as stream:
            pages = PdfReader(stream).pages
            if len(han) >= 10:
                seen = set()
                for page in pages:
                    seen.update(han.intersection(page.extract_text()))
                    if len(seen) * 4 >= len(han):
                        break
                else:
                    raise ExportError("渲染预览缺失大量汉字，页数可能不准确。请检查本机中文字体和 LibreOffice 字体配置。")
            if inspect and len(pages) > 1:
                lines = [line.strip() for line in pages[-1].extract_text().splitlines() if line.strip()]
                number = rf"[-–—]?\s*(第\s*)?{len(pages)}\s*(页|[/／]\s*{len(pages)})?\s*[-–—]?"
                if lines and re.fullmatch(number, lines[-1]):
                    lines.pop()
                if not lines:
                    return "末页未识别到文字，可检查空段落、图片和分页符。"
                if len(lines) <= 8:
                    return f"末页约有 {len(lines)} 行文字。"
    except ExportError:
        raise
    except Exception as err:
        if len(han) >= 10:
            raise ExportError("无法核对预览中的中文字体，未保存副本。请检查 LibreOffice 和字体。") from err
    return None


def render(docx: bytes, folder: Path, cancelled=None) -> tuple[int, Path]:
    try:
        from pypdf import PdfReader
    except ImportError as err:
        raise ExportError("缺少 PDF 读页组件，请按 requirements.txt 安装 pypdf。") from err
    check_cancelled(cancelled)
    source = folder / "layout.docx"
    pdf = source.with_suffix(".pdf")
    pdf.unlink(missing_ok=True)
    source.write_bytes(docx)
    exe = soffice()
    cmd = [str(exe), "-env:UserInstallation=" + (folder / "profile").as_uri(),
           "--headless", "--nologo", "--nodefault", "--norestore",
           "--convert-to", "pdf:writer_pdf_Export", "--outdir", str(folder), str(source)]
    env = os.environ.copy()
    if sys.platform == "darwin" and not env.get("FONTCONFIG_FILE"):
        # Some standalone headless builds can't locate their fontconfig resources.
        # Without macOS fonts they can render entire lines of Chinese as blank.
        config = exe.resolve().parent.parent / "Resources/fontconfig/fonts.conf"
        if not config.is_file():
            config = folder / "fonts.conf"
            config.write_text("<fontconfig><dir>/System/Library/Fonts</dir>"
                              "<dir>/Library/Fonts</dir><dir>~/Library/Fonts</dir>"
                              '<cachedir prefix="xdg">fontconfig</cachedir></fontconfig>', encoding="utf-8")
        env.update(FONTCONFIG_FILE=str(config), FONTCONFIG_PATH=str(config.parent))
    # Undo PyInstaller's library path changes before starting a system application.
    if getattr(sys, "frozen", False):
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        else:
            env.pop("LD_LIBRARY_PATH", None)
        env.pop("DYLD_LIBRARY_PATH", None)
    proc = subprocess.Popen(cmd, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=os.name != "nt",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        deadline = time.monotonic() + 90
        while proc.poll() is None:
            check_cancelled(cancelled)
            if time.monotonic() >= deadline:
                raise ExportError("本次渲染超过 90 秒，请检查文档中的图片、字体和外部对象后重试。")
            try:
                proc.wait(timeout=0.12)
            except subprocess.TimeoutExpired:
                pass
    finally:
        if proc.poll() is None:
            try:
                if os.name == "nt":
                    proc.kill()
                else:
                    os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    check_cancelled(cancelled)
    if proc.returncode or not pdf.is_file():
        raise ExportError("LibreOffice 未能生成分页预览。请检查文档能否正常打开及 LibreOffice 安装。")
    try:
        with pdf.open("rb") as stream:
            count = len(PdfReader(stream).pages)
            if count < 1:
                raise ValueError
    except Exception as err:
        raise ExportError("无法读取本次渲染的 PDF 页数，请重试。") from err
    return count, pdf
