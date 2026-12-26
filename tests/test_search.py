"""Tests for the bilingual emoji search engine."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import emoji_search
from emoji_search import EmojiSearch, get_search_index, normalize
from emojis import EMOJI_DATA


class NormalizeTest(unittest.TestCase):
    def test_lowercase_and_trim(self):
        self.assertEqual(normalize("  Hello World  "), "hello world")

    def test_yo_letters_match(self):
        self.assertEqual(normalize("ёлка"), normalize("елка"))

    def test_separators_become_spaces(self):
        self.assertEqual(normalize("thumbs_up"), "thumbs up")
        self.assertEqual(normalize(":joy:"), "joy")

    def test_punctuation_dropped(self):
        self.assertEqual(normalize("rock-n-roll!"), "rock n roll")


class SearchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = get_search_index()

    def emojis(self, query, lang="en", limit=20):
        return [item["emoji"] for item in self.index.search(query, lang=lang, limit=limit)["results"]]

    def test_index_covers_the_whole_catalog(self):
        catalog = {emoji for category in EMOJI_DATA for emoji in category["emojis"]}
        self.assertEqual(len(self.index.entries), len(catalog))
        self.assertEqual(set(self.index.by_emoji), catalog)

    def test_keywords_are_plentiful(self):
        stats = self.index.stats()
        self.assertGreater(stats["keywords"], 30000)

    def test_english_names(self):
        self.assertIn("🐕", self.emojis("dog"))
        self.assertIn("🍕", self.emojis("pizza"))
        self.assertEqual(self.emojis("pizza")[0], "🍕")

    def test_russian_names(self):
        self.assertIn("🐕", self.emojis("собака", "ru"))
        self.assertEqual(self.emojis("пицца", "ru")[0], "🍕")

    def test_both_languages_indexed_regardless_of_ui_language(self):
        self.assertTrue(self.emojis("кошка", "en"))
        self.assertTrue(self.emojis("cat", "ru"))

    def test_names_are_returned_in_ui_language(self):
        ru = self.index.search("dog", lang="ru")["results"][0]
        en = self.index.search("dog", lang="en")["results"][0]
        self.assertEqual(ru["emoji"], en["emoji"])
        self.assertRegex(ru["name"], r"[а-яА-ЯёЁ]")
        self.assertRegex(en["name"], r"[a-zA-Z]")

    def test_yo_and_e_are_interchangeable(self):
        self.assertEqual(self.emojis("ёжик", "ru"), self.emojis("ежик", "ru"))
        self.assertTrue(self.emojis("ежик", "ru"))

    def test_russian_inflections(self):
        # "собаки" must find "собака" even though the tag is nominative.
        self.assertIn("🐕", self.emojis("собаки", "ru"))

    def test_slang(self):
        for query, expected in [("лол", "😂"), ("ржу", "🤣"), ("краш", "🥰")]:
            self.assertIn(expected, self.emojis(query, "ru")[:5], query)

    def test_phrases(self):
        self.assertIn("☀️", self.emojis("доброе утро", "ru")[:3])
        self.assertIn("🎂", self.emojis("happy birthday", "en")[:3])
        self.assertIn("🙏", self.emojis("спасибо", "ru")[:3])

    def test_category_names(self):
        # A whole category is found by its name, including partial stems.
        self.assertGreater(len(self.emojis("флаги", "ru", limit=1000)), 100)
        self.assertGreater(len(self.emojis("flags", "en", limit=1000)), 100)
        self.assertGreater(len(self.emojis("смайлик", "ru", limit=1000)), 100)

    def test_emoji_literal_query(self):
        self.assertEqual(self.emojis("🚀")[0], "🚀")
        # Variation selectors must not break the lookup.
        self.assertEqual(self.emojis("❤️")[0], "❤️")
        self.assertEqual(self.emojis("❤")[0], "❤️")

    def test_multi_word_query_requires_all_words(self):
        results = self.index.search("heart eyes", lang="en", limit=50)["results"]
        self.assertTrue(results)
        self.assertIn("😍", [item["emoji"] for item in results])

    def test_category_name_satisfies_only_its_own_term(self):
        # A category word must not make the *other* words match as well:
        # "флаги собака" is an AND query and no flag is a dog.
        self.assertEqual(self.index.search("флаги собака", lang="ru")["total"], 0)
        self.assertEqual(self.index.search("flags dog", lang="en")["total"], 0)
        # A category plus a word that really matches still works.
        self.assertIn("🐶", self.emojis("животные собака", "ru"))

    def test_no_results(self):
        self.assertEqual(self.index.search("zzzqqqxxx")["results"], [])
        self.assertEqual(self.index.search("zzzqqqxxx")["total"], 0)

    def test_empty_query(self):
        self.assertEqual(self.index.search("")["results"], [])
        self.assertEqual(self.index.search("   ")["results"], [])

    def test_single_character_does_not_match_everything(self):
        self.assertEqual(self.index.search("a")["total"], 0)

    def test_limit_and_truncated(self):
        payload = self.index.search("star", lang="en", limit=3)
        self.assertLessEqual(len(payload["results"]), 3)
        if payload["total"] > 3:
            self.assertTrue(payload["truncated"])

    def test_results_are_unique(self):
        payload = self.index.search("heart", lang="en", limit=1000)
        emojis = [item["emoji"] for item in payload["results"]]
        self.assertEqual(len(emojis), len(set(emojis)))

    def test_result_categories_exist(self):
        valid = {category["id"] for category in EMOJI_DATA}
        for item in self.index.search("fire", lang="en", limit=20)["results"]:
            self.assertIn(item["category"], valid)

    def test_popular_emoji_wins_ties(self):
        # "баг" must not surface "багет" first.
        self.assertEqual(self.emojis("баг", "ru")[0], "🐛")

    def test_query_is_cached(self):
        first = self.index.search("rocket", lang="en")
        second = self.index.search("rocket", lang="en")
        self.assertIs(first, second)

    def test_long_query_is_safe(self):
        self.assertEqual(self.index.search("a" * 500)["results"], [])


class IndexDataTest(unittest.TestCase):
    def test_keyword_file_matches_catalog(self):
        path = Path(emoji_search.KEYWORDS_FILE)
        payload = json.loads(path.read_text(encoding="utf-8"))
        keywords = payload["emojis"]
        catalog = {emoji for category in EMOJI_DATA for emoji in category["emojis"]}
        self.assertEqual(set(keywords), catalog)

    def test_every_emoji_has_keywords_in_both_languages(self):
        payload = json.loads(Path(emoji_search.KEYWORDS_FILE).read_text(encoding="utf-8"))
        for emoji, entry in payload["emojis"].items():
            self.assertTrue(entry.get("en"), f"{emoji} has no English keywords")
            self.assertTrue(entry.get("ru"), f"{emoji} has no Russian keywords")

    def test_meta_reports_sources(self):
        payload = json.loads(Path(emoji_search.KEYWORDS_FILE).read_text(encoding="utf-8"))
        self.assertIn("emojibase", payload["_meta"]["note"].lower())
        self.assertEqual(payload["_meta"]["locales"], ["en", "ru"])

    def test_custom_index_supports_extra_languages_fallback(self):
        index = EmojiSearch(
            [{"id": "test", "name_en": "Test", "name_ru": "Тест", "emojis": ["😀"]}],
            {"😀": {"en": ["grin"], "ru": ["ухмылка"]}},
        )
        self.assertEqual(index.search("grin")["results"][0]["emoji"], "😀")
        # Unknown languages fall back to English labels.
        self.assertEqual(index.search("grin", lang="de")["lang"], "en")


if __name__ == "__main__":
    unittest.main()
