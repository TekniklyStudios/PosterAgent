"""Regression checks for a static sample being mistaken for generated output."""
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class PreviewUpdates(unittest.TestCase):
    def setUp(self):
        cache = ROOT / ".cache"
        cache.mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(dir=cache)
        self.addCleanup(self.temporary.cleanup)
        self.photos = Path(self.temporary.name)
        self.credentials = patch.dict(os.environ, {"OPENAI_API_KEY": "unit-openai", "PINECONE_API_KEY": "unit-pinecone"})
        self.credentials.start()
        self.addCleanup(self.credentials.stop)

    def app(self):
        return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    def submit(self, app, brief):
        app.text_area[0].set_value(brief)
        next(button for button in app.button if button.label == "Generate poster").click().run()
        self.assertEqual(len(app.exception), 0)

    def test_example_is_explicit_and_cleared_when_generating(self):
        app = self.app()
        self.assertEqual(app.segmented_control[0].value, "Generate")
        self.assertIsNone(app.session_state.result)
        self.assertEqual(len(app.get("image")), 0)
        app.segmented_control[0].set_value("Example").run()
        self.assertEqual(app.session_state.result.origin, "Saved notebook example")
        self.assertTrue(any("saved notebook example" in note.value for note in app.info))
        app.segmented_control[0].set_value("Generate").run()
        self.assertIsNone(app.session_state.result)
        self.assertEqual(len(app.get("image")), 0)

    def test_two_briefs_replace_preview_download_and_request_details(self):
        calls = []

        def generate(config, openai_key, pinecone_key, **kwargs):
            calls.append(dict(config))
            self.assertEqual((openai_key, pinecone_key), ("unit-openai", "unit-pinecone"))
            image = Image.new("RGB", (120, 180), "#6633AA" if len(calls) == 1 else "#007755")
            output = Path(config["output_dir"])
            image.save(output / "poster_preview.png")
            (output / "poster_plan.json").write_text(json.dumps({"headline": config["query"]}), encoding="utf-8")

        with patch("cloud_storage.DriveImageStore.ensure_available", return_value=self.photos), patch("notebook_v5.generate", side_effect=generate):
            app = self.app()
            # Deployment secrets are never copied into client-side password inputs.
            self.assertTrue(all(field.value == "" for field in app.text_input if "API key" in field.label))
            self.submit(app, "Japan spring travel")
            first_png = app.session_state.result.png
            first_image = app.get("image")[0].proto.SerializeToString()
            first_download = app.get("download_button")[0].proto.SerializeToString()
            self.assertEqual(app.session_state.result.reports["generation_request"]["query"], "Japan spring travel")
            self.submit(app, "Hawaii island escape")
            second = app.session_state.result
            self.assertEqual([call["query"] for call in calls], ["Japan spring travel", "Hawaii island escape"])
            self.assertNotEqual(calls[0]["output_dir"], calls[1]["output_dir"])
            self.assertNotEqual(first_png, second.png)
            self.assertNotEqual(first_image, app.get("image")[0].proto.SerializeToString())
            self.assertNotEqual(first_download, app.get("download_button")[0].proto.SerializeToString())
            self.assertEqual(second.name, "Hawaii island escape")
            self.assertEqual(second.reports["generation_request"]["query"], "Hawaii island escape")
            self.assertEqual(len(app.session_state.history), 2)
            self.assertTrue(any("Hawaii island escape" in note.value for note in app.caption))
            # A rerun keeps the latest result, rather than reloading the sample.
            app.run()
            self.assertEqual(app.session_state.result.png, second.png)

    def test_failed_generation_explicitly_labels_the_previous_output(self):
        calls = 0

        def generate(config, *args, **kwargs):
            nonlocal calls
            calls += 1
            if calls > 1:
                raise ValueError("No factual document text retrieved")
            Image.new("RGB", (120, 180), "#007755").save(Path(config["output_dir"]) / "poster_preview.png")

        with patch("cloud_storage.DriveImageStore.ensure_available", return_value=self.photos), patch("notebook_v5.generate", side_effect=generate):
            app = self.app()
            self.submit(app, "First brief")
            first_png = app.session_state.result.png
            self.submit(app, "Unsupported second brief")
            self.assertEqual(first_png, app.session_state.result.png)
            self.assertTrue(any("No source text was found" in error.value for error in app.error))
            self.assertTrue(any("No new poster was created" in warning.value for warning in app.warning))
            self.assertEqual(app.session_state.result.reports["generation_request"]["query"], "First brief")
            app.run()
            self.assertTrue(any("No new poster was created" in warning.value for warning in app.warning))


if __name__ == "__main__":
    unittest.main()
