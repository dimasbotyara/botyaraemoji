"""Tests for the Flask app: API, settings storage and validation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import app as app_module


class AppTestCase(unittest.TestCase):
    """Base class with an isolated settings directory."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

        self._orig_data_dir = app_module.DATA_DIR
        self._orig_settings_file = app_module.SETTINGS_FILE
        self.addCleanup(self._restore_paths)

        app_module.DATA_DIR = Path(self._tmp.name)
        app_module.SETTINGS_FILE = Path(self._tmp.name) / "settings.json"
        app_module.app.config.update(TESTING=True)
        self.client = app_module.app.test_client()

    def _restore_paths(self):
        app_module.DATA_DIR = self._orig_data_dir
        app_module.SETTINGS_FILE = self._orig_settings_file

    def settings_file(self) -> Path:
        return app_module.SETTINGS_FILE


class PageTest(AppTestCase):
    def test_index_renders(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("botyaraemoji", body)
        self.assertIn('id="searchInput"', body)
        self.assertIn('id="section-search"', body)

    def test_health(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertGreater(data["emoji_count"], 1500)
        self.assertGreater(data["keyword_count"], 30000)


class EmojiApiTest(AppTestCase):
    def test_emojis_payload_keeps_unicode(self):
        resp = self.client.get("/api/emojis")
        self.assertEqual(resp.status_code, 200)
        raw = resp.get_data(as_text=True)
        # Regression: JSON_AS_ASCII was ignored on Flask >= 2.3, escaping emojis.
        self.assertNotIn("\\ud83d", raw.lower())
        self.assertIn("😀", raw)
        self.assertIn("Смайлики", raw)

    def test_categories_have_both_languages(self):
        data = self.client.get("/api/emojis").get_json()
        self.assertIsInstance(data, list)
        ids = [category["id"] for category in data]
        self.assertEqual(len(ids), len(set(ids)), "duplicate category ids")
        for category in data:
            self.assertTrue(category["name_en"])
            self.assertTrue(category["name_ru"])
            self.assertTrue(category["emojis"])


class SearchApiTest(AppTestCase):
    def search(self, query, **params):
        params.setdefault("q", query)
        return self.client.get("/api/search", query_string=params)

    def test_russian_name_search(self):
        data = self.search("собака", lang="ru").get_json()
        self.assertGreater(data["total"], 0)
        self.assertIn("🐕", [item["emoji"] for item in data["results"]])

    def test_english_name_search(self):
        data = self.search("dog", lang="en").get_json()
        self.assertGreater(data["total"], 0)
        self.assertIn("🐕", [item["emoji"] for item in data["results"]])

    def test_cross_language_search(self):
        # English query while the UI is Russian still finds the emoji.
        data = self.search("pizza", lang="ru").get_json()
        self.assertEqual(data["results"][0]["emoji"], "🍕")
        # ... and results are labelled in the UI language.
        self.assertIn("пицца", data["results"][0]["name"].lower())

    def test_slang_and_phrases(self):
        self.assertGreater(self.search("лол", lang="ru").get_json()["total"], 0)
        self.assertGreater(self.search("good morning", lang="en").get_json()["total"], 0)
        self.assertGreater(self.search("доброе утро", lang="ru").get_json()["total"], 0)

    def test_category_search(self):
        data = self.search("флаги", lang="ru", limit=1000).get_json()
        self.assertGreater(data["total"], 100)

    def test_emoji_literal(self):
        data = self.search("🚀", lang="ru").get_json()
        self.assertEqual(data["results"][0]["emoji"], "🚀")

    def test_empty_query(self):
        data = self.search("", lang="ru").get_json()
        self.assertEqual(data["total"], 0)
        self.assertEqual(data["results"], [])

    def test_unknown_query(self):
        data = self.search("zzzqqqxxx", lang="en").get_json()
        self.assertEqual(data["total"], 0)

    def test_too_long_query_rejected(self):
        self.assertEqual(self.search("a" * 200).status_code, 400)

    def test_unknown_language_falls_back(self):
        resp = self.search("dog", lang="klingon")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["lang"], "en")

    def test_limit_is_clamped(self):
        data = self.search("a", lang="en", limit=999999).get_json()
        self.assertLessEqual(len(data["results"]), app_module.MAX_LIMIT)
        self.assertIsInstance(data["truncated"], bool)

    def test_limit_is_at_least_one(self):
        data = self.search("dog", lang="en", limit=0).get_json()
        self.assertEqual(len(data["results"]), 1)

    def test_bad_limit_falls_back(self):
        resp = self.search("dog", lang="en", limit="nope")
        self.assertEqual(resp.status_code, 200)

    def test_results_have_expected_shape(self):
        data = self.search("star", lang="en").get_json()
        self.assertTrue(data["results"])
        first = data["results"][0]
        self.assertEqual(set(first), {"emoji", "name", "category"})
        self.assertTrue(first["name"])


class SettingsApiTest(AppTestCase):
    def test_defaults_empty(self):
        self.assertEqual(self.client.get("/api/settings").get_json(), {})

    def test_roundtrip(self):
        payload = {"lang": "ru", "theme": "latte", "accent": "pink", "recent": ["😀", "🚀"]}
        resp = self.client.post("/api/settings", json=payload)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["status"], "ok")
        self.assertEqual(self.client.get("/api/settings").get_json(), payload)

        stored = json.loads(self.settings_file().read_text(encoding="utf-8"))
        self.assertEqual(len(stored), 1)

    def test_rejects_non_object(self):
        for bad in ([1, 2, 3], "hello", 42):
            resp = self.client.post("/api/settings", json=bad)
            self.assertEqual(resp.status_code, 400, bad)

    def test_rejects_invalid_json(self):
        resp = self.client.post("/api/settings", data="{not json",
                                content_type="application/json")
        self.assertEqual(resp.status_code, 400)

    def test_rejects_unknown_theme_and_language(self):
        self.assertEqual(
            self.client.post("/api/settings", json={"theme": "solarized"}).status_code, 400
        )
        self.assertEqual(
            self.client.post("/api/settings", json={"lang": "de"}).status_code, 400
        )
        self.assertEqual(
            self.client.post("/api/settings", json={"accent": "../evil"}).status_code, 400
        )

    def test_rejects_wrong_recent_type(self):
        resp = self.client.post("/api/settings", json={"recent": "😀"})
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post("/api/settings", json={"recent": [1, 2]})
        self.assertEqual(resp.status_code, 400)

    def test_recent_is_clamped_and_deduplicated(self):
        recent = ["😀"] * 5 + [f"🧪{i}" for i in range(100)]
        resp = self.client.post("/api/settings", json={"recent": recent})
        self.assertEqual(resp.status_code, 200)
        stored = self.client.get("/api/settings").get_json()
        self.assertLessEqual(len(stored["recent"]), app_module.MAX_RECENT)
        self.assertEqual(stored["recent"].count("😀"), 1)

    def test_recent_entries_must_be_short(self):
        resp = self.client.post("/api/settings", json={"recent": ["x" * 100]})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.get("/api/settings").get_json()["recent"], [])

    def test_unknown_keys_are_dropped(self):
        resp = self.client.post("/api/settings", json={"lang": "en", "evil": "<script>"})
        self.assertEqual(resp.status_code, 200)
        stored = self.client.get("/api/settings").get_json()
        self.assertNotIn("evil", stored)

    def test_oversized_payload_rejected(self):
        resp = self.client.post("/api/settings", json={"recent": ["😀" * 50] * 500})
        self.assertEqual(resp.status_code, 413)

    def test_clients_are_isolated_by_ip(self):
        self.client.post("/api/settings", json={"lang": "ru"},
                         environ_base={"REMOTE_ADDR": "10.0.0.1"})
        self.client.post("/api/settings", json={"lang": "en"},
                         environ_base={"REMOTE_ADDR": "10.0.0.2"})

        a = self.client.get("/api/settings", environ_base={"REMOTE_ADDR": "10.0.0.1"})
        b = self.client.get("/api/settings", environ_base={"REMOTE_ADDR": "10.0.0.2"})
        self.assertEqual(a.get_json()["lang"], "ru")
        self.assertEqual(b.get_json()["lang"], "en")

    def test_forwarded_header_is_ignored_without_proxy_mode(self):
        app_module.TRUST_PROXY = False
        try:
            self.client.post(
                "/api/settings", json={"lang": "ru"},
                environ_base={"REMOTE_ADDR": "10.0.0.1"},
                headers={"X-Forwarded-For": "1.2.3.4"},
            )
            # The header must not create a second bucket / impersonate a client.
            stored = json.loads(self.settings_file().read_text(encoding="utf-8"))
            self.assertEqual(list(stored), ["10.0.0.1"])
        finally:
            app_module.TRUST_PROXY = False

    def test_corrupted_settings_file_does_not_crash(self):
        self.settings_file().write_text("{broken", encoding="utf-8")
        resp = self.client.get("/api/settings")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json(), {})

        # And saving recovers the file.
        self.assertEqual(self.client.post("/api/settings", json={"lang": "ru"}).status_code, 200)
        self.assertEqual(json.loads(self.settings_file().read_text())["127.0.0.1"]["lang"], "ru")

    def test_settings_are_not_cached(self):
        resp = self.client.get("/api/settings")
        self.assertIn("no-store", resp.headers.get("Cache-Control", ""))

    def test_no_temp_files_left_behind(self):
        self.client.post("/api/settings", json={"lang": "ru"})
        leftovers = [p.name for p in Path(self._tmp.name).iterdir() if p.name.startswith(".")]
        self.assertEqual(leftovers, [])


class HttpErrorTest(AppTestCase):
    def test_api_404_returns_json(self):
        resp = self.client.get("/api/does-not-exist")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("error", resp.get_json())

    def test_settings_put_not_allowed(self):
        resp = self.client.put("/api/settings", json={})
        self.assertEqual(resp.status_code, 405)
        self.assertIn("error", resp.get_json())


if __name__ == "__main__":
    unittest.main()
