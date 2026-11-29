import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cloud_storage import DriveImageStore


class CloudStorageChecks(unittest.TestCase):
    def setUp(self):
        test_root = ROOT / ".cache"
        test_root.mkdir(exist_ok=True)
        self.directory = tempfile.TemporaryDirectory(dir=test_root)
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        image = io.BytesIO()
        Image.new("RGB", (80, 120), "#266451").save(image, "JPEG")
        self.image = image.getvalue()
        self.manifest = {"folder_id": "shared-folder", "files": [
            {"id": "image-one", "name": "original-name.jpg", "size": len(self.image), "modified_time": "2026-11-28T00:00:00Z"}]}
        self.manifest_path = self.root / "library.json"
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")

    def response(self, body=None, content_type="image/jpeg"):
        response = MagicMock()
        response.__enter__.return_value = response
        response.headers = {"Content-Type": content_type}
        response.iter_content.return_value = [self.image if body is None else body]
        return response

    def test_cloud_sync_preserves_names_and_reuses_verified_cache(self):
        store = DriveImageStore(self.manifest_path, self.root / "cache")
        with patch("cloud_storage.requests.get", return_value=self.response()) as request:
            result = store.sync()
        self.assertEqual((result.total, result.ready, result.downloaded), (1, 1, 1))
        self.assertEqual(request.call_args.args[0], "https://drive.google.com/uc")
        self.assertNotIn("headers", request.call_args.kwargs)
        self.assertEqual(store.ready_files()[0].name, "original-name.jpg")
        with patch("cloud_storage.requests.get", side_effect=AssertionError("Cache should not use the network")):
            result = store.sync()
        self.assertEqual((result.cached, result.downloaded), (1, 0))
        # Same-length file corruption must be detected, not trusted as a cache hit.
        (store.photos_dir / "original-name.jpg").write_bytes(b"x" * len(self.image))
        self.assertEqual(store.ready_files(), [])
        with patch("cloud_storage.requests.get", return_value=self.response()):
            self.assertEqual(store.sync().downloaded, 1)

    def test_html_and_truncated_downloads_never_become_ready(self):
        store = DriveImageStore(self.manifest_path, self.root / "cache")
        for response in [self.response(b"<html>Login</html>", "text/html"), self.response(b"truncated")]:
            with patch("cloud_storage.requests.get", return_value=response):
                summary = store.sync()
            self.assertEqual(summary.ready, 0)
            self.assertIn("original-name.jpg", summary.failures)
            self.assertEqual(list(store.photos_dir.glob("*.part")), [])
            self.assertEqual(store.ready_files(), [])
        with patch("cloud_storage.requests.get", return_value=self.response(b"bad")):
            with self.assertRaisesRegex(ValueError, "Only 0 of 1"):
                store.ensure_available()

    def test_manifest_rejects_path_traversal_and_duplicate_names(self):
        for name in ["../../outside.jpg", "C:/outside.jpg", "image.svg"]:
            self.manifest["files"][0]["name"] = name
            self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
            with self.assertRaises(ValueError):
                DriveImageStore(self.manifest_path, self.root / "cache")
        self.manifest["files"][0]["name"] = "original-name.jpg"
        self.manifest["files"].append(dict(self.manifest["files"][0]))
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            DriveImageStore(self.manifest_path, self.root / "cache")

    def test_transient_cloud_failures_are_retried(self):
        import requests
        store = DriveImageStore(self.manifest_path, self.root / "cache")
        with patch("cloud_storage.requests.get", side_effect=[requests.Timeout("temporary"), self.response()]) as request, patch("cloud_storage.time.sleep"):
            result = store.sync()
        self.assertEqual(result.ready, 1)
        self.assertEqual(request.call_count, 2)

    def test_generation_uses_cloud_library_by_default(self):
        from streamlit.testing.v1 import AppTest

        def generate(config, *args, **kwargs):
            self.assertEqual(config["photos_dir"], str(self.root))
            output = Path(config["output_dir"])
            (output / "poster_preview.png").write_bytes((ROOT / "assets/example_poster.png").read_bytes())

        with patch("cloud_storage.DriveImageStore.ensure_available", return_value=self.root) as prepare, patch("notebook_v5.generate", side_effect=generate) as create:
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
            app.segmented_control[0].set_value("Generate").run()
            self.assertTrue(app.checkbox[0].value)
            for field in app.text_input:
                if field.label in ("OpenAI API key", "Pinecone API key"):
                    field.set_value("mock-key")
            next(button for button in app.button if button.label == "Generate poster").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.error), 0)
            prepare.assert_called_once()
            create.assert_called_once()


if __name__ == "__main__":
    unittest.main()
