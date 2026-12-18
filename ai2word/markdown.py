"""Prepare independent Pandoc syntax trees. Never request external resources."""
from __future__ import annotations

import base64
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import unquote, urlsplit

from . import ExportError

READER = (
    "markdown+tex_math_single_backslash+tex_math_dollars"
    "+lists_without_preceding_blankline-blank_before_header-blank_before_blockquote"
    "-raw_tex-raw_attribute-yaml_metadata_block-pandoc_title_block-citations"
    "-smart+east_asian_line_breaks-simple_tables-multiline_tables-line_blocks"
    "-fenced_divs-native_divs-native_spans-bracketed_spans"
)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
RULE = re.compile(r"^ {0,3}(?:-[ \t]*){3,}$|^ {0,3}(?:\*[ \t]*){3,}$|^ {0,3}(?:_[ \t]*){3,}$")
TABLE_LINE = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$")
ENVIRONMENT = re.compile(r"^\\begin\{(equation\*?|align\*?|aligned|gather\*?|multline\*?|cases)\}")
CITATION = re.compile(r"\ue200(?:cite|filecite|entity|navlist)[^\ue201\n]{0,1500}\ue201|"
                      r":(?:contentReference|oaicite)\[[^\]\n]*\]\{[^}\n]*\}|"
                      r"【\d+(?:[:：]\d+)?†[^】\n]*】")
IMAGE_TYPES = {"png": b"\x89PNG\r\n\x1a\n", "jpeg": b"\xff\xd8\xff", "gif": b"GIF8"}
MAX_PICTURE = 10 * 1024 * 1024


def binary() -> str:
    name = "pandoc.exe" if os.name == "nt" else "pandoc"
    if getattr(sys, "frozen", False):
        exe = Path(sys._MEIPASS) / name
        if exe.is_file():
            return str(exe)
    if override := os.environ.get("AI2WORD_PANDOC"):
        return str(Path(override).expanduser().resolve())
    if spec := importlib.util.find_spec("pypandoc"):
        local = Path(spec.origin).parent / "files" / name
        if local.is_file():
            return str(local)
    if found := shutil.which(name):
        return found
    raise ExportError("找不到 Pandoc，请安装 pypandoc-binary 或设置 AI2WORD_PANDOC。")


def run_pandoc(data: bytes, *args: str):
    try:
        p = subprocess.run([binary(), "--sandbox", *args], input=data, capture_output=True,
                           timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as err:
        raise ExportError("转换超过 90 秒，请尝试分段导出。") from err
    except OSError as err:
        raise ExportError(f"无法运行 Pandoc，请检查安装。{err}") from err
    detail = p.stderr.decode("utf-8", "replace").strip()
    if p.returncode:
        raise ExportError(f"Pandoc 转换失败（{p.returncode}）\n{detail[:280]}")
    return p.stdout, detail


def clean(text: str) -> str:
    """Remove copy artifacts outside fenced code. Preserve indentation and hard breaks."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = text.strip("\ufeff\n")
    rows = text.split("\n")
    if len(rows) >= 2 and (start := FENCE.match(rows[0])):
        if (start[2].strip().lower() in ("md", "markdown", "gfm") and rows[-1].strip() == start[1]
                and all(line.strip() != start[1] for line in rows[1:-1])):
            rows = rows[1:-1]
    result = []
    fence = None
    math_end = None
    table = False
    for i, row in enumerate(rows):
        stripped = row.strip()
        if fence:
            result.append(row)
            if re.fullmatch(re.escape(fence[0]) + "{" + str(len(fence)) + ",}", stripped):
                fence = None
            continue
        if math_end:
            result.append(row)
            if math_end in row:
                if math_end.startswith("\\end"):
                    result.append("$$")
                math_end = None
            continue
        if m := FENCE.match(row):
            if result and result[-1].strip():
                result.append("")
            fence = m[1]
            result.append(row)
            table = False
            continue
        if RULE.fullmatch(row) or not stripped:
            if result and result[-1].strip():
                result.append("")
            table = False
            continue
        if row.startswith(("    ", "\t")):
            result.append(row)
            continue
        if table and "|" not in row:
            result.append("")
            table = False
        if "|" in row and i + 1 < len(rows) and TABLE_LINE.fullmatch(rows[i+1]):
            if result and result[-1].strip():
                result.append("")
            table = True
        if m := ENVIRONMENT.match(stripped):
            close = "\\end{" + m[1] + "}"
            if any(close in line for line in rows[i:i+300]):
                result.extend(["$$", row])
                if close in row:
                    result.append("$$")
                else:
                    math_end = close
                continue
        if stripped.startswith(r"\[") and r"\]" not in stripped[2:]:
            math_end = r"\]"
        elif stripped.startswith("$$") and "$$" not in stripped[2:]:
            math_end = "$$"
        row = re.sub(r"^( {0,3}#{1,6})(?=[\u3400-\u9fff*])", r"\1 ", row)
        # Recognize isolated Chinese section titles without interpreting numbered
        # sentences, inline emphasis, or list items as headings.
        if (not table and len(stripped) <= 48 and
                re.fullmatch(r"(?:\*\*)?[一二三四五六七八九十百]+、[^|。！？；\n]+", stripped)):
            row = "## " + stripped.removeprefix("**").removesuffix("**")
        elif not table and re.fullmatch(r"\*\*[^*|。！？；]{1,36}\*\*", stripped):
            row = "### " + stripped[2:-2]
        row = re.sub(r"^( {0,3})[•●]\s+", r"\1- ", row)
        row = re.sub(r"^( {0,3})(\d{1,3})[．]\s*", r"\1\2. ", row)
        if "`" not in row:
            row = CITATION.sub("", row).replace("\u200b", "").replace("\ufeff", "")
            # Paired padded delimiters are common in model responses.
            row = re.sub(r"(?<![\\$])\$[ \t]+([^$\n]+?)[ \t]+\$(?![$\d])", r"$\1$", row)
        result.append(row)
    return "\n".join(result).strip("\n")


def nodes(value):
    if isinstance(value, list):
        for item in value:
            yield from nodes(item)
    elif isinstance(value, dict):
        if "t" in value:
            yield value
        yield from nodes(value.get("c"))


def text_of(value):
    parts = []
    for node in nodes(value):
        kind = node["t"]
        if kind == "Str":
            parts.append(node["c"])
        elif kind in ("Space", "SoftBreak", "LineBreak"):
            parts.append(" ")
        elif kind in ("Code", "Math"):
            parts.append(node["c"][1])
    return "".join(parts).strip()


def picture(src, base):
    """Only explicit file inputs can opt into images under their own directory."""
    try:
        if src.startswith("data:image/"):
            if len(src) > MAX_PICTURE * 1.4 or not re.match("data:image/(?:png|jpeg|gif);base64,", src):
                return None
            raw = base64.b64decode(src.partition(",")[2], validate=True)
        elif base and not src.startswith(("/", "\\")) and not urlsplit(src).scheme:
            target = (base / unquote(src)).resolve()
            if (not target.is_relative_to(base.resolve()) or target.suffix.lower() not in
                    (".png", ".jpg", ".jpeg", ".gif") or not target.is_file()
                    or target.stat().st_size > MAX_PICTURE):
                return None
            raw = target.read_bytes()
        else:
            return None
        if len(raw) <= MAX_PICTURE:
            for kind, signature in IMAGE_TYPES.items():
                if raw.startswith(signature):
                    return f"data:image/{kind};base64," + base64.b64encode(raw).decode("ascii")
    except (ValueError, OSError, RuntimeError):
        pass
    return None


def parse(markdown: str, base: Path | None = None) -> dict:
    normalized = clean(markdown)
    if not normalized.strip():
        raise ExportError("没有可导出的内容，请先复制含 Markdown 的回答。")
    raw, stderr = run_pandoc(normalized.encode("utf-8"), "-f", READER, "-t", "json")
    doc = json.loads(raw)
    blocks = doc["blocks"]
    skipped = 0
    math_count = 0
    warnings = []
    if stderr:
        warnings.append("部分 Markdown 标记无法识别，请核对文档。")
    for node in nodes(blocks):
        kind, data = node["t"], node.get("c")
        if kind in ("RawBlock", "HorizontalRule"):
            node.update(t="Para", c=[])
        elif kind == "RawInline":
            if re.fullmatch(r"<br\s*/?>", data[1], re.I):
                node.clear()
                node["t"] = "LineBreak"
            else:
                node.update(t="Str", c="")
        elif kind == "Image":
            encoded = picture(data[2][0], base)
            if encoded:
                data[2][0] = encoded
                data[0][2] = []  # Untrusted width/height must not break the page.
            else:
                skipped += 1
                node.update(t="Str", c="［图片未嵌入］" + text_of(data[1]))
        elif kind == "Link":
            dest = data[2][0]
            if not re.match(r"^(?:https?://|mailto:|#)", dest, re.I):
                node.update(t="Span", c=[["", [], []], data[1]])
        elif kind == "Math":
            data[1] = data[1].strip()
            math_count += 1
        elif kind == "Str":
            node["c"] = CITATION.sub("", data)
    for node in nodes(blocks):
        if node["t"] == "Figure" and not any(n["t"] == "Image" for n in nodes(node["c"][2])):
            node.update(t="Para", c=[dict(t="Str", c=text_of(node["c"][2]))])
    blocks = [b for b in blocks if b["t"] not in ("Para", "Plain") or
              any(n["t"] not in ("Str", "Space", "LineBreak", "SoftBreak") or
                  (n["t"] == "Str" and n["c"].strip()) for n in b["c"])]
    if not blocks:
        raise ExportError("清理后没有可导出的文字、公式或表格。")
    if skipped:
        warnings.append(f"{skipped} 幅图无法在本地读取，已保留文字说明。")
    title = next((text_of(b["c"][2]) for b in blocks if b["t"] == "Header"), "")
    if not title:
        title = next((text_of(b) for b in blocks if b["t"] in ("Para", "Plain") and text_of(b)), "")
    return dict(api=doc["pandoc-api-version"], blocks=blocks, title=title[:60],
                digest=hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
                warnings=warnings, math=math_count)


def compose(entries: list[dict], exam=False, collection=False):
    """Combine parsed blocks without merging references, lists or unclosed fences."""
    blocks = []
    notices = []
    sequence = 0
    for idx, item in enumerate(entries, 1):
        if item["api"] != entries[0]["api"]:
            raise ExportError("合集使用了不同版本的 Pandoc，请先结束旧合集。")
        part = deepcopy(item["blocks"]) if collection else item["blocks"]
        if collection and part[0]["t"] != "Header":
            label = f"第 {idx} 题" if exam else f"第 {idx} 条"
            blocks.append(dict(t="Header", c=[2, ["", [], []], [dict(t="Str", c=label)]]))
        # Repeated question titles from different answers must not share Word bookmarks.
        if collection:
            ids = {}
            for node in nodes(part):
                if node["t"] == "Header" and node["c"][1][0]:
                    old = node["c"][1][0]
                    sequence += 1
                    ids[old] = f"a2w_{sequence}"
                    node["c"][1][0] = ids[old]
            for node in nodes(part):
                if node["t"] == "Link" and node["c"][2][0][1:] in ids and node["c"][2][0].startswith("#"):
                    node["c"][2][0] = "#" + ids[node["c"][2][0][1:]]
        blocks.extend(part)
        notices.extend(item["warnings"])
    ast = {"pandoc-api-version": entries[0]["api"], "meta": {}, "blocks": blocks}
    raw, message = run_pandoc(json.dumps(ast, ensure_ascii=False).encode(), "-f", "json", "-t", "docx",
                              "--syntax-highlighting=none", "--wrap=none")
    failed = message.count("Could not convert TeX math")
    if failed:
        notices.append(f"{failed} 处公式无法转换，已保留 LaTeX，请检查。")
    elif message:
        notices.append("Pandoc 提示部分内容需要核对。")
    return raw, list(dict.fromkeys(notices))
