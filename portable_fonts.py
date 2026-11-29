"""Locate the same font families for Pillow measurement and SVG rendering."""
import os
import shutil
import subprocess
from pathlib import Path


def font_path(family, style_name):
    bold = style_name == "Bold"
    serif = family == "DejaVu Serif"
    filename = ("DejaVuSerif" if serif else "DejaVuSans") + ("-Bold" if bold else "") + ".ttf"
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu") / filename,
        Path("/usr/local/share/fonts") / filename,
    ]
    if os.name == "nt":
        # Match the named SVG families with explicit font aliases in the renderer.
        windows_font = ("georgiab.ttf" if bold else "georgia.ttf") if serif else ("arialbd.ttf" if bold else "arial.ttf")
        candidates.append(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / windows_font)
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    if shutil.which("fc-match"):
        result = subprocess.run(["fc-match", "-f", "%{file}", f"{family}:style={style_name}"], capture_output=True, text=True, check=True)
        if Path(result.stdout.strip()).is_file():
            return result.stdout.strip()
    raise FileNotFoundError("Install DejaVu Sans and DejaVu Serif fonts, then restart the app.")
