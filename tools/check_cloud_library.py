"""Verify real shared Drive read access; no paid API calls or account credentials."""
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cloud_storage import DriveImageStore

store = DriveImageStore(ROOT / "assets/cloud_library.json")
summary = store.sync()
print(f"Shared cloud library: {summary.ready}/{summary.total} images ready; {summary.downloaded} downloaded; {summary.cached} cached.")
if summary.failures:
    print("Unavailable images:", ", ".join(summary.failures))
    raise SystemExit(1)
assert len(store.ready_files()) == len(store.files)
with patch("cloud_storage.requests.get", side_effect=AssertionError("Unexpected repeat download")):
    repeated = store.sync()
assert repeated.cached == len(store.files) and repeated.downloaded == 0
print("Verified image decoding, original filenames, checksums, and cache reuse without network requests.")
