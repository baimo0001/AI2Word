"""就差两行 · OneMorePage — optimize existing DOCX copies against real pagination."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .. import ExportError
from ..export import unique
from .layout import Layout
from .render import check_cancelled, preview_hint, render
from .search import search, suggestions, validate


@dataclass
class Report:
    status: str
    message: str
    original_pages: int
    pages: int
    target: int | None
    trials: int
    original: dict
    final: dict
    suggested: dict
    enabled: list[str]
    hints: list[str]
    source_hash: str
    file: Path | None = None
    verified: bool = False
    renderer: str = "LibreOffice"


def _destination(source, output):
    if output is None:
        return unique(source.with_name(source.stem[:64] + "_就差两行.docx"))
    dest = Path(output).expanduser().absolute()
    if dest.suffix.lower() != ".docx":
        raise ExportError("副本文件名应以 .docx 结尾。")
    if dest.exists() or dest.is_symlink():
        raise ExportError("同名文件已存在，请为副本选择新名称。")
    return dest


def _save(dest, data):
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also protects against a concurrent save after the search began.
    try:
        handle = dest.open("xb")
    except FileExistsError as err:
        raise ExportError("同名文件已存在，请为副本选择新名称。") from err
    try:
        with handle:
            handle.write(data)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise


def optimize(source, target=None, *, ranges=None, output=None, preview=None,
             expected_hash=None, progress=None, cancelled=None):
    """With no target, inspect the original only. An omitted range stays locked.

    preview, when provided, is a private temporary directory owned by the UI.
    Never re-use cached pagination or accept a match without a second render.
    """
    if target is not None and (type(target) is not int or not 1 <= target <= 9999):
        raise ExportError("请将目标页数设为 1 到 9999 的整数。")
    if ranges is not None:
        validate(ranges)
    path = Path(source).expanduser().absolute()
    if path.suffix.lower() != ".docx" or not path.is_file():
        raise ExportError("请选择一份已保存的 .docx 文件。")
    dest = _destination(path, output) if target is not None else None
    check_cancelled(cancelled)
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_hash is not None and digest != expected_hash:
        raise ExportError("原文档已更新，请重新选择文件并检查页数。")
    layout = Layout(raw)
    with TemporaryDirectory(prefix="AI2Word-pages-") as temp:
        work = Path(temp)
        original, pdf = render(raw, work, cancelled)
        hint = preview_hint(pdf, layout.han, inspect=True)
        if hint:
            layout.hints.insert(0, hint)
        if preview:
            shutil.copyfile(pdf, Path(preview) / "original.pdf")
        suggested, defaults = suggestions(layout.values, target is not None and target > original)
        report = Report("inspected", f"原文共 {original} 页。", original, original, target, 1,
                        layout.summary(), layout.summary(), suggested, list(defaults), layout.hints, digest)
        if target is None:
            return report
        if progress:
            progress(1, original)
        if ranges is None:
            ranges = defaults
        if ranges.keys() - suggested.keys():
            raise ExportError("部分参数在原文中没有可调整的内容，请取消对应选项。")

        def measure(plan):
            check_cancelled(cancelled)
            count, _ = render(layout.build(plan), work, cancelled)
            report.trials += 1
            if abs(count - target) < abs(report.pages - target):
                report.pages = count
            if progress:
                progress(report.trials, count)
            return count

        winner = search(layout.values, ranges, original, target, measure)
        check_cancelled(cancelled)
        if winner is None:
            report.status = "unmatched"
            report.message = (f"未找到恰好 {target} 页的方案，最接近 {report.pages} 页。"
                              "请放宽调整范围或检查分页设置。未保存副本。")
            return report
        if not winner:
            report.status = "unchanged"
            report.message = f"原文已是 {original} 页，无需另存。"
            return report

        candidate = layout.build(winner)
        layout.verify(candidate)
        final, pdf = render(candidate, work, cancelled)
        preview_hint(pdf, layout.han)
        if final != target:
            raise ExportError(f"复核时页数变为 {final} 页，未保存副本。请检查动态字段或字体。")
        report.trials += 1
        report.pages = final
        report.final = layout.summary(winner)
        if preview:
            shutil.copyfile(pdf, Path(preview) / "result.pdf")
        if path.read_bytes() != raw:
            raise ExportError("排版期间原文档已更新，未保存副本。请重新选择文件。")
        check_cancelled(cancelled)
        _save(dest, candidate)
        report.file = dest
        report.status = "matched"
        report.message = f"{original} 页 → {final} 页，正文完整性检查通过。"
        report.verified = True
        return report
