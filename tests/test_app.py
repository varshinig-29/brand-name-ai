"""Focused tests for the main Brand Name AI project features."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as brand_app


class BrandNameAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_patch = patch.object(
            brand_app, "DATABASE_PATH", Path(self.temp_dir.name) / "test_brand_names.db"
        )
        self.database_patch.start()
        brand_app.initialize_database()
        brand_app.app.config.update(TESTING=True)
        self.client = brand_app.app.test_client()

    def tearDown(self):
        self.database_patch.stop()
        self.temp_dir.cleanup()

    def sample_favorite(self, name="Green Table"):
        return {
            "name": name,
            "meaning": "A fresh, welcoming place.",
            "description": "Warm and modern.",
            "fit": "It feels friendly for a restaurant.",
            "category": "Restaurant",
        }

    def test_homepage_and_demo_status(self):
        with patch.dict(os.environ, {"AI_API_KEY": ""}):
            page = self.client.get("/")
            status = self.client.get("/api/status")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Brand Name AI", page.data)
        self.assertEqual(status.json["mode"], "Demo")
        self.assertFalse(status.json["ai_configured"])

    def test_empty_generation_input_is_rejected(self):
        response = self.client.post("/api/generate", json={"category": "", "description": ""})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Choose a category", response.json["error"])

    def test_demo_generation_supports_different_categories(self):
        with patch.dict(os.environ, {"AI_API_KEY": ""}):
            clothing = self.client.post(
                "/api/generate",
                json={"category": "Clothing", "description": "Sustainable everyday clothes", "style": "Classic", "count": 5},
            )
            food = self.client.post(
                "/api/generate",
                json={"category": "Restaurant", "description": "A neighbourhood lunch cafe", "style": "Creative", "count": 8},
            )
        self.assertEqual(clothing.status_code, 200)
        self.assertEqual(food.status_code, 200)
        self.assertEqual(len(clothing.json["names"]), 5)
        self.assertEqual(len(food.json["names"]), 8)
        self.assertEqual(clothing.json["mode"], "Demo")
        self.assertEqual(food.json["mode"], "Demo")
        clothing_text = " ".join(item["name"] for item in clothing.json["names"]).casefold()
        food_text = " ".join(item["name"] for item in food.json["names"]).casefold()
        clothing_words = {word.casefold() for word in brand_app.CATEGORY_WORDS["Clothing"]}
        food_words = {word.casefold() for word in brand_app.CATEGORY_WORDS["Restaurant"]}
        self.assertTrue(any(word in clothing_text for word in clothing_words))
        self.assertTrue(any(word in food_text for word in food_words))

    def test_duplicate_name_removal_ignores_spacing_and_punctuation(self):
        names = [
            {"name": "Green Table", "meaning": "first"},
            {"name": "green-table!", "meaning": "duplicate"},
            {"name": "Green Garden", "meaning": "third"},
        ]
        unique = brand_app.remove_duplicates(names, 10)
        self.assertEqual([item["name"] for item in unique], ["Green Table", "Green Garden"])

    def test_save_list_persists_and_delete_works(self):
        saved = self.client.post("/api/favorites", json=self.sample_favorite())
        self.assertEqual(saved.status_code, 201)
        favorite_id = saved.json["favorite"]["id"]

        listed = self.client.get("/api/favorites")
        self.assertEqual(len(listed.json["favorites"]), 1)
        self.assertEqual(listed.json["favorites"][0]["name"], "Green Table")
        # A new request opens a new SQLite connection, verifying database persistence.
        self.assertEqual(self.client.get("/api/favorites").json["favorites"][0]["id"], favorite_id)

        deleted = self.client.delete(f"/api/favorites/{favorite_id}")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(self.client.get("/api/favorites").json["favorites"], [])

    def test_duplicate_favorite_is_rejected(self):
        self.assertEqual(self.client.post("/api/favorites", json=self.sample_favorite()).status_code, 201)
        duplicate = self.client.post("/api/favorites", json=self.sample_favorite("green table"))
        self.assertEqual(duplicate.status_code, 409)

    def test_api_error_is_reported_clearly(self):
        payload = {"category": "Technology", "description": "A simple study planner"}
        with patch.dict(os.environ, {"AI_API_KEY": "configured-key"}), patch.object(
            brand_app, "call_ai", side_effect=RuntimeError("Could not reach the AI service.")
        ):
            response = self.client.post("/api/generate", json=payload)
        self.assertEqual(response.status_code, 502)
        self.assertIn("Could not reach the AI service", response.json["error"])

    def test_configured_ai_response_is_marked_as_ai(self):
        suggestions = [
            {"name": f"Idea {index}", "meaning": "A thoughtful blend.", "description": "Clear and bright.", "fit": "Fits the audience."}
            for index in range(1, 6)
        ]
        payload = {"category": "Education", "description": "An online tutoring service", "count": 5}
        with patch.dict(os.environ, {"AI_API_KEY": "configured-key"}), patch.object(
            brand_app, "call_ai", return_value=suggestions
        ):
            response = self.client.post("/api/generate", json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["mode"], "AI")
        self.assertEqual(len(response.json["names"]), 5)
        self.assertIn("fit", response.json["names"][0])


if __name__ == "__main__":
    unittest.main()
