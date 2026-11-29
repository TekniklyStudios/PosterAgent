"""Read shared Drive images into a disposable rendering cache. No OAuth tokens."""
import hashlib
import json
import os
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

import requests
from PIL import Image

MAX_BYTES = 25 * 1024 * 1024
MAX_PIXELS = 25_000_000


@dataclass
class SyncResult:
    total: int
    downloaded: int
    cached: int
    failures: dict

    @property
    def ready(self):
        return self.cached + self.downloaded


class DriveImageStore:
    def __init__(self, manifest_path, cache_root=None):
        self.manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        self.folder_id = self.manifest["folder_id"]
        self.files = self.manifest["files"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", self.folder_id):
            raise ValueError("Invalid cloud folder ID.")
        seen = set()
        for item in self.files:
            name = item["name"]
            if (not re.fullmatch(r"[A-Za-z0-9_-]+", item["id"])
                    or not re.fullmatch(r"[A-Za-z0-9_. -]+\.(?:jpg|jpeg|png|webp)", name, re.I)
                    or Path(name).name != name or name.lower() in seen
                    or not 0 < item["size"] <= MAX_BYTES):
                raise ValueError("Invalid or duplicate cloud image entry.")
            seen.add(name.lower())
        base = cache_root or os.environ.get("POSTER_IMAGE_CACHE_DIR")
        self.cache_root = Path(base) if base else Path(tempfile.gettempdir()) / "posteragent-image-cache"
        self.photos_dir = self.cache_root / self.folder_id / "photos"
        self.metadata_dir = self.photos_dir.parent / "metadata"

    @property
    def folder_url(self):
        return f"https://drive.google.com/drive/folders/{self.folder_id}"

    def _fingerprint(self, item):
        return {key: item.get(key) for key in ("id", "name", "size", "modified_time")}

    def _cached(self, item):
        path = self.photos_dir / item["name"]
        try:
            metadata = json.loads((self.metadata_dir / (item["id"] + ".json")).read_text(encoding="utf-8"))
            return (metadata["source"] == self._fingerprint(item)
                    and path.stat().st_size == item["size"]
                    and hashlib.sha256(path.read_bytes()).hexdigest() == metadata["sha256"])
        except (OSError, ValueError, KeyError):
            return False

    def ready_files(self):
        return [self.photos_dir / item["name"] for item in self.files if self._cached(item)]

    def _download(self, item):
        for attempt in range(3):
            try:
                self._download_once(item)
                return
            except requests.RequestException as exc:
                status = exc.response.status_code if exc.response is not None else None
                if attempt == 2 or (status is not None and status != 429 and status < 500):
                    raise
                time.sleep(0.5 * 2 ** attempt)

    def _download_once(self, item):
        temporary = None
        metadata_temporary = None
        try:
            # The ID comes from the checked-in library inventory, never a user-supplied URL.
            with requests.get("https://drive.google.com/uc", params={"export": "download", "id": item["id"]},
                              timeout=(10, 60), stream=True) as response:
                response.raise_for_status()
                if not response.headers.get("Content-Type", "").lower().startswith("image/"):
                    raise ValueError("Drive did not return an image; check sharing and download access.")
                with tempfile.NamedTemporaryFile(dir=self.photos_dir, suffix=".part", delete=False) as output:
                    temporary = Path(output.name)
                    count = 0
                    digest = hashlib.sha256()
                    for chunk in response.iter_content(64 * 1024):
                        count += len(chunk)
                        if count > MAX_BYTES:
                            raise ValueError("Image exceeds the 25 MB limit.")
                        output.write(chunk)
                        digest.update(chunk)
            if count != item["size"]:
                raise ValueError("Drive image size changed or the download was incomplete. Refresh the library inventory.")
            with Image.open(temporary) as image:
                if image.width * image.height > MAX_PIXELS:
                    raise ValueError("Image exceeds the 25 million pixel limit.")
                image.verify()
            temporary.replace(self.photos_dir / item["name"])
            metadata = {"source": self._fingerprint(item), "sha256": digest.hexdigest()}
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.metadata_dir, suffix=".part", delete=False) as output:
                metadata_temporary = Path(output.name)
                json.dump(metadata, output)
            metadata_temporary.replace(self.metadata_dir / (item["id"] + ".json"))
        finally:
            for path in (temporary, metadata_temporary):
                if path is not None:
                    path.unlink(missing_ok=True)

    def sync(self, progress=lambda ready, total: None, workers=4):
        self.photos_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_dir.mkdir(parents=True, exist_ok=True)
        pending = [item for item in self.files if not self._cached(item)]
        cached = len(self.files) - len(pending)
        result = SyncResult(len(self.files), downloaded=0, cached=cached, failures={})
        progress(cached, len(self.files))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = {pool.submit(self._download, item): item for item in pending}
            completed = cached
            for job in as_completed(jobs):
                item = jobs[job]
                try:
                    job.result()
                    result.downloaded += 1
                except (requests.RequestException, OSError, ValueError, Image.DecompressionBombError):
                    result.failures[item["name"]] = "Image unavailable, changed, or not shared for download."
                completed += 1
                progress(completed, len(self.files))
        return result

    def ensure_available(self, progress=lambda ready, total: None):
        result = self.sync(progress)
        if result.failures:
            raise ValueError(f"Only {result.ready} of {result.total} cloud images are available. Retry from Image library.")
        return self.photos_dir
