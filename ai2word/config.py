"""Local paths, four independently editable print presets, and validation."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import json
import math
import os
from pathlib import Path
import sys
import tempfile

from . import ExportError


@dataclass(frozen=True)
class Template:
    key: str
    label: str
    font: str = "宋体"
    latin: str = "Times New Roman"
    heading: str = "黑体"
    size: float = 12
    spacing: float = 1.5
    top: float = 25.4
    bottom: float = 25.4
    left: float = 25.4
    right: float = 25.4
    numbers: bool = False

    def checked(self):
        if self.key not in PRESETS or self.label != PRESETS[self.key].label:
            raise ExportError("无法识别模板，请检查模板设置。")
        for name in ("font", "latin", "heading"):
            s = getattr(self, name)
            if not isinstance(s, str) or not s.strip() or len(s) > 96 or not s.isprintable():
                raise ExportError("字体名称不能为空，也不能包含换行。")
        for name, low, high in (("size", 8, 26), ("spacing", 1, 3),
                                *((side, 8, 50) for side in ("left", "top", "right", "bottom"))):
            n = getattr(self, name)
            if type(n) not in (int, float) or not math.isfinite(n) or not low <= n <= high:
                raise ExportError(f"{name} 的可用范围为 {low} 至 {high}。")
        if self.size * 2 != int(self.size * 2):
            raise ExportError("请以 0.5 磅为单位设置字号。")
        if not isinstance(self.numbers, bool):
            raise ExportError("公式编号应为 true 或 false。")
        return self


PRESETS = {item.key: item for item in (
    Template("homework", "课程作业"),
    Template("exam", "开卷考试", size=10.5, spacing=1, top=12.7, bottom=12.7, left=12.7, right=12.7),
    Template("paper", "学术论文", left=30, right=25, numbers=True),
    Template("finance", "金融研报", size=11, spacing=1.25, top=22, bottom=22, left=22, right=22),
)}


def app_dir() -> Path:
    if override := os.environ.get("AI2WORD_HOME"):
        return Path(override).expanduser().absolute()
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "AI2Word"


def read_json(path: Path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return fallback
    except (ValueError, UnicodeError) as err:
        raise ExportError(f"无法读取 {path.name}，已保留原文件。请检查 JSON 内容。") from err


def atomic_write(path: Path, content: bytes):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix=".ai2word-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def save_json(path: Path, data):
    atomic_write(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


class Settings:
    def __init__(self):
        self.root = app_dir()
        self.file = self.root / "settings.json"
        self.session = self.root / "collection.json"
        raw = read_json(self.file, {})
        try:
            self.mode = raw.get("mode", "homework")
            self.output = Path(raw.get("output", Path.home() / "Downloads" / "AI2Word")).expanduser().absolute()
            self.templates = {k: replace(v, **raw.get("templates", {}).get(k, {})).checked()
                              for k, v in PRESETS.items()}
            if self.mode not in PRESETS or any(k != t.key for k, t in self.templates.items()):
                raise ValueError("invalid mode")
        except (KeyError, AttributeError, ValueError, TypeError) as err:
            raise ExportError(f"设置格式有误，请检查 {self.file}") from err

    def data(self):
        return dict(mode=self.mode, output=str(self.output),
                    templates={k: asdict(v) for k, v in self.templates.items()})

    def save(self):
        save_json(self.file, self.data())
