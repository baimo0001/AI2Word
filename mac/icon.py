"""Generate the application icon from our UI artwork."""
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication
from ai2word.art import logo

app = QApplication([])
dest = Path(sys.argv[1])
dest.mkdir(parents=True, exist_ok=True)
for size in (16, 32, 128, 256, 512):
    for scale in (1, 2):
        name = f"icon_{size}x{size}" + ("@2x" if scale == 2 else "") + ".png"
        if not logo(size * scale, 8).save(str(dest / name)):
            raise SystemExit("无法写入图标")
