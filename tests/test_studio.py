"""Meaningful local checks; no API requests or credentials required."""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
from poster_files import load_output, uploaded_result


class PosterChecks(unittest.TestCase):
    def test_upload_export_and_invalid_image(self):
        original = io.BytesIO()
        Image.new("RGB", (120, 180), "#266451").save(original, "JPEG")
        result = uploaded_result(original.getvalue(), "test.jpg")
        self.assertEqual(result.dimensions, (120, 180))
        self.assertTrue(result.png.startswith(b"\x89PNG"))
        with zipfile.ZipFile(io.BytesIO(result.bundle())) as bundle:
            self.assertEqual(bundle.namelist(), ["poster_preview.png"])
            self.assertEqual(bundle.read("poster_preview.png"), result.png)
        with self.assertRaises(OSError):
            uploaded_result(b"not an image", "wrong.png")

    def test_generation_with_mocked_services_renders_all_layouts(self):
        from notebook_v5 import generate
        plan = {"eyebrow": "ISLAND MOMENTS", "headline": "A Hawaii escape", "subtitle": "Make time for the coast.",
                "intro": "Explore the shoreline and guided walks.", "stats": [],
                "features": [{"title": "The shoreline", "detail": "Discover the coast at your own pace."}], "footer": "A sample itinerary"}

        def response(**kwargs):
            prompt = kwargs["input"][0]["content"][0]["text"]
            if "senior art director" in prompt:
                value = {"reference_index": 0, "family": "travel", "layout": "magazine", "background": "#F7F1E5", "ink": "#064B52", "accent": "#E47750", "secondary": "#7DD3D0", "panel": "#FFFAEE", "typography": "serif", "motifs": [], "notes": "Test design"}
            elif "polished poster copy" in prompt:
                value = plan
            else:
                value = {"score": 80, "issues": [], "status": "pass", "reason": "Mock review"}
            return Obj(status="completed", output_text=json.dumps(value))

        index = Obj(describe_index_stats=lambda: Obj(dimension=3, namespaces={"text": {}, "images": {}}),
                    query=lambda **kwargs: Obj(matches=[Obj(id="source1", score=.9, metadata={"text": "A Hawaii itinerary featuring the shoreline and guided walks."})] if kwargs["namespace"] == "text" else []))
        client = Obj(embeddings=Obj(create=lambda **kwargs: Obj(data=[Obj(embedding=[.1, .2, .3])])), responses=Obj(create=response))
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            (base / "photos").mkdir()
            config = dict(query="A Hawaii poster", index="test", text_namespace="text", image_namespace="images", embedding_model="test", model="test", output_dir=str(base / "out"), photos_dir=str(base / "photos"), references_dir="", layout="Automatic", variations=3)
            stages = []
            with patch("openai.OpenAI", return_value=client), patch("pinecone.Pinecone", return_value=Obj(Index=lambda name: index)):
                generate(config, "mock", "mock", stages.append)
            result = load_output(base / "out", "Test")
            self.assertEqual(result.dimensions, (1200, 1800))
            self.assertIn(b"<svg", result.svg)
            self.assertEqual(len(result.reports["poster_qa"]["reviews"]), 3)
            self.assertEqual(len(stages), 6)
            with zipfile.ZipFile(io.BytesIO(result.bundle())) as bundle:
                self.assertIn("poster.svg", bundle.namelist())
                self.assertIn("poster_qa.json", bundle.namelist())

    def test_streamlit_modes_and_missing_credentials(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
        self.assertEqual(len(app.exception), 0)
        app.segmented_control[0].set_value("Upload").run()
        self.assertEqual(len(app.exception), 0)
        app.text_input[0].set_value("C:/this-folder-does-not-exist")
        app.button[0].click().run()
        self.assertTrue(any("Check the folder" in error.value for error in app.error))
        app.segmented_control[0].set_value("Generate").run()
        self.assertEqual(len(app.exception), 0)
        app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("Please provide" in error.value for error in app.error))


if __name__ == "__main__":
    unittest.main()
