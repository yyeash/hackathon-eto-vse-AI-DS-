import os
import sys
import unittest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from engine.pii_scrubber import scrub_comment
from etl.build_databases import levenshtein_distance


class TestSecurityAndPythonLevenshtein(unittest.TestCase):
    def test_pii_scrubber_masks_contacts_and_names_preserving_clinical_markers(self):
        raw = "Мама с дочкой Елизаветой Мартыненко звонила +7 (917) 123-45-67, др 12.05.1990, email test@mail.ru, полис ОМС 1234 5678 9012 3456, поставить формик"
        cleaned = scrub_comment(raw)
        self.assertIn("мама", cleaned.lower())
        self.assertIn("формик", cleaned.lower())
        self.assertNotIn("123-45-67", cleaned)
        self.assertNotIn("12.05.1990", cleaned)
        self.assertNotIn("test@mail.ru", cleaned)
        self.assertNotIn("Елизаветой", cleaned)
        self.assertNotIn("3456", cleaned)
        self.assertIn("[ТЕЛ]", cleaned)
        self.assertIn("[EMAIL]", cleaned)
        self.assertIn("[ДОК_СКРЫТ]", cleaned)
        self.assertIn("[ПДН_СКРЫТО]", cleaned)

        allowlist_bypass = scrub_comment("Осмотр Иванова Сергея Петровича и Иванов И.И., зуб 1.6")
        self.assertIn("Осмотр", allowlist_bypass)
        self.assertIn("1.6", allowlist_bypass)
        self.assertNotIn("Иванова", allowlist_bypass)
        self.assertNotIn("Иванов И.И.", allowlist_bypass)

    def test_pii_scrubber_name_dash_role(self):
        cleaned = scrub_comment("Алла - мама, гигиена через полгода")
        self.assertNotIn("Алла", cleaned)
        self.assertIn("мама", cleaned)
        self.assertIn("гигиена", cleaned)

    def test_python_levenshtein_distance(self):
        self.assertEqual(levenshtein_distance("Смирнова", "Смирнова"), 0)
        self.assertEqual(levenshtein_distance("Смирнова", "Смернова"), 1)
        self.assertEqual(levenshtein_distance("", "Иванов"), 6)

    def test_gitignore_excludes_sensitive_files(self):
        gi_path = os.path.join(PROJECT_ROOT, ".gitignore")
        self.assertTrue(os.path.exists(gi_path))
        with open(gi_path, "r", encoding="utf-8") as f:
            content = f.read()
        for pattern in ("anonymized/", "databases/*.db", ".env", "models/*.pt"):
            self.assertIn(pattern, content)


if __name__ == "__main__":
    unittest.main()
