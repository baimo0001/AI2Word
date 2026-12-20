"""Native macOS UI launcher and local, one-request bridge to the Word engine."""
from __future__ import annotations

from dataclasses import asdict
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from . import ExportError
from .config import PRESETS, Settings, Template
from .export import Exporter


def handle(request: dict, progress=None) -> dict:
    """Leave validation, persistence, locks and formatting in the shared engine."""
    if request["action"] == "optimize":
        from .onemorepage import optimize
        job = request["pageJob"]
        preview = Path(job["preview"])
        result = optimize(job["source"], job.get("target"), ranges=job.get("ranges"),
                          expected_hash=job.get("expected_hash"), preview=preview,
                          progress=progress, cancelled=(preview / "cancel").exists)
        return {"pagination": asdict(result)}
    cfg = Settings()
    engine = Exporter(cfg)
    action = request["action"]
    response = {}
    if action == "load":
        response["settings"] = cfg.data()
        response["presets"] = [asdict(t) for t in PRESETS.values()]
    elif action == "save":
        if "mode" in request:
            if request["mode"] not in cfg.templates:
                raise ExportError("请选择一种排版模板。")
            cfg.mode = request["mode"]
        if "template" in request:
            t = Template(**request["template"]).checked()
            cfg.templates[t.key] = t
        if "output" in request:
            cfg.output = Path(request["output"]).expanduser().absolute()
        cfg.save()
        return {}
    elif action == "finish":
        response["finished"] = str(engine.finish())
    elif action != "status":
        base = Path(request["base"]) if request.get("base") else None
        result = engine.run(action, request.get("text"), base=base, mode=request.get("mode"))
        response["result"] = asdict(result)
    try:
        response["collection"] = engine.status()
    except (ExportError, OSError) as err:
        # A damaged collection mustn't prevent exporting an independent document.
        response["collectionError"] = str(err)
    return response


def serve_request():
    """stdin avoids exposing clipboard contents in command-line arguments."""
    def update(trials, pages):
        sys.stdout.buffer.write(json.dumps(dict(trials=trials, pages=pages)).encode() + b"\n")
        sys.stdout.buffer.flush()

    try:
        request = json.loads(sys.stdin.buffer.read())
        reply = handle(request, update if request.get("pageJob") else None)
    except Exception as err:
        reply = {"error": str(err) or type(err).__name__}
    sys.stdout.buffer.write(json.dumps(reply, default=str, ensure_ascii=False).encode("utf-8"))
    return 0


def launch_native():
    """In a source checkout build the SwiftUI shell on demand. No SDK needed in a bundle."""
    if sys.platform != "darwin" or os.environ.get("QT_QPA_PLATFORM") in ("offscreen", "minimal"):
        return
    if int(platform.mac_ver()[0].split(".")[0]) < 14 or not shutil.which("swiftc"):
        return
    root = Path(__file__).resolve().parent.parent
    dest = root / "build" / "native" / "AI2Word"
    script = root / "mac" / "compile.sh"
    if not dest.exists() or any(f.stat().st_mtime > dest.stat().st_mtime
                                for f in [script, *script.with_name("App").glob("*.swift")]):
        subprocess.run(["bash", str(script), str(dest)], check=True)
    os.execve(dest, [str(dest)], {**os.environ, "AI2WORD_PYTHON": sys.executable,
                                  "AI2WORD_SCRIPT": str(root / "main.py")})
