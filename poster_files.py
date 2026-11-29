"""Poster bytes and exports; these helpers never execute notebook or upload code."""
import io
import json
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageOps


@dataclass
class PosterResult:
    name: str
    png: bytes
    origin: str
    svg: bytes | None = None
    reports: dict = field(default_factory=dict)

    @property
    def dimensions(self):
        with Image.open(io.BytesIO(self.png)) as image:
            return image.size

    def bundle(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("poster_preview.png", self.png)
            if self.svg:
                bundle.writestr("poster.svg", self.svg)
            for name, report in self.reports.items():
                bundle.writestr(name + ".json", json.dumps(report, indent=2, ensure_ascii=False))
        return output.getvalue()


def uploaded_result(data, filename):
    if len(data) > 25 * 1024 * 1024:
        raise ValueError("Choose an image smaller than 25 MB.")
    with Image.open(io.BytesIO(data)) as image:
        if image.width * image.height > 25_000_000:
            raise ValueError("Choose an image with fewer than 25 million pixels.")
        image = ImageOps.exif_transpose(image).convert("RGB")
        output = io.BytesIO()
        image.save(output, format="PNG")
    return PosterResult(Path(filename).stem, output.getvalue(), "Uploaded poster")


def load_output(folder, name):
    folder = Path(folder)
    png = (folder / "poster_preview.png").read_bytes()
    uploaded_result(png, "poster_preview.png")  # Validate before replacing the active preview.
    result = PosterResult(name, png, "Generated with V5")
    if (folder / "poster.svg").is_file():
        result.svg = (folder / "poster.svg").read_bytes()
    for key in ("poster_plan", "design_analysis", "poster_qa", "retrieval_debug", "generation_request"):
        path = folder / (key + ".json")
        if path.is_file():
            result.reports[key] = json.loads(path.read_text(encoding="utf-8"))
    return result
