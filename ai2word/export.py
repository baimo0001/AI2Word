"""Single-file export and a resumable, crash-tolerant collection."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import os
from pathlib import Path
import re

from . import ExportError
from .config import Template, Settings, read_json, save_json, atomic_write
from .markdown import parse, compose
from .word import layout


@contextmanager
def exclusive(root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (root / "export.lock").open("a+b") as f:
        if os.name == "nt":
            import msvcrt
            if f.tell() == 0:
                f.write(b"0")
                f.flush()
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        yield  # Closing the handle releases the lock, including on exceptions.


def safe_name(text):
    text = re.sub(r'[\x00-\x1f<>:"/\\|?*#$]+', " ", text)
    return re.sub(r"\s+", " ", text).strip(". ")[:42].strip() or "AI2Word"


def unique(path):
    candidate = path
    index = 1
    while candidate.exists() or candidate.is_symlink():
        index += 1
        candidate = path.with_name(f"{path.stem} ({index}).docx")
    return candidate


def sha(content):
    return hashlib.sha256(content).hexdigest()


def untouched(path, expected):
    if path.is_symlink() or not path.is_file():
        return False
    if any(path.with_name(prefix + path.name).exists() for prefix in ("~$", ".~lock.")):
        return False
    if path.with_name(".~lock." + path.name + "#").exists():
        return False
    if path.with_name("~$" + path.name[2:]).exists():
        return False
    try:
        with path.open("rb") as f:
            digest = hashlib.sha256()
            for chunk in iter(lambda: f.read(65536), b""):
                digest.update(chunk)
            return digest.hexdigest() == expected
    except OSError:
        return False


@dataclass
class Result:
    file: Path
    count: int
    mode: str
    stats: dict
    warnings: list[str]


class Exporter:
    def __init__(self, settings=None):
        self.settings = settings or Settings()

    def _read(self):
        state = read_json(self.settings.session, None)
        if state is not None:
            try:
                if (state["format"] != 1 or not isinstance(state["entries"], list)
                        or not state["entries"] or not state["sha256"]
                        or Path(state["file"]).suffix.lower() != ".docx"):
                    raise ValueError
                Template(**state["template"]).checked()
            except (ValueError, TypeError, KeyError) as err:
                raise ExportError("合集记录不完整，已保留源文件。请检查 collection.json。") from err
        return state

    def status(self):
        s = self._read()
        if not s:
            return None
        return dict(file=s["file"], count=len(s["entries"]), mode=s["template"]["key"],
                    template=s["template"], latest=s["entries"][-1]["title"])

    def finish(self):
        """Discard only the intermediate representation, leave Word documents untouched."""
        with exclusive(self.settings.root):
            s = self._read()
            if not s:
                raise ExportError("目前没有正在整理的合集。")
            if not Path(s["file"]).is_file():
                raise ExportError("找不到上次保存的 Word 文档，请先重排合集以恢复文件。")
            self.settings.session.unlink()
            return Path(s["file"])

    def run(self, action, text=None, *, mode=None, output=None, base=None,
            allow_repeat=False, name=None):
        if action not in ("export", "append", "undo", "rebuild"):
            raise ExportError("未知操作。")
        cfg = self.settings
        with exclusive(cfg.root):
            active = self._read() if action != "export" else None
            if not active and action in ("undo", "rebuild"):
                raise ExportError("请先追加第一条回答。")
            if active:
                if output or name:
                    raise ExportError("当前合集已指定文件。请结束合集后再指定新文件。")
                path = Path(active["file"])
                template = Template(**active["template"])
                if action == "rebuild":
                    template = cfg.templates[mode or template.key]
                elif mode and mode != template.key:
                    raise ExportError("当前合集沿用首次追加的模板。请使用「重排合集」切换模板。")
                entries = active["entries"]
            else:
                template = cfg.templates[mode or cfg.mode]
                entries = []
            if action in ("export", "append"):
                item = parse(text or "", base)
                if entries and not allow_repeat and entries[-1]["digest"] == item["digest"]:
                    raise ExportError("与上一条内容相同，已跳过重复追加。")
                entries.append(item)
            elif action == "undo":
                if len(entries) < 2:
                    raise ExportError("只剩一条回答。可结束合集并保留现有 Word 文件。")
                entries.pop()
            if not active:
                if output:
                    path = Path(output).expanduser().absolute()
                    if path.suffix.lower() != ".docx":
                        raise ExportError("输出文件名应以 .docx 结尾。")
                    if path.exists() or path.is_symlink():
                        raise ExportError("同名文件已存在，请更换输出文件名。")
                else:
                    title = name or (entries[0]["title"] or template.label if action == "export"
                                     else ("复习资料" if template.key == "exam" else "回答合集"))
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    path = unique(cfg.output / f"{safe_name(title)}_{stamp}.docx")
            docx, notices = compose(entries, template.key == "exam", action != "export")
            data, stats = layout(docx, template, entries[0]["title"] if action == "export" else path.stem)
            if active and (path.exists() or path.is_symlink()) and not untouched(path, active["sha256"]):
                path = unique(path.with_name(path.stem[:56] + "_续编.docx"))
                notices.insert(0, "原文档已修改或正在使用。已用收集的回答另存续编，原文件保留。")
            elif not active and (path.exists() or path.is_symlink()):
                if output:
                    raise ExportError("文件已存在，请更换输出文件名。")
                path = unique(path)
            try:
                atomic_write(path, data)
            except PermissionError as err:
                raise ExportError(f"无法写入 {path.name}，请关闭占用文件的程序，或检查文件夹权限。") from err
            if action != "export":
                record = dict(format=1, file=str(path), template=asdict(template),
                              entries=entries, sha256=sha(data))
                try:
                    save_json(cfg.session, record)
                except OSError as err:
                    raise ExportError(f"Word 已保存至 {path}，但未能更新合集记录，请检查剩余空间。") from err
            return Result(path, len(entries), template.key, stats, notices)
