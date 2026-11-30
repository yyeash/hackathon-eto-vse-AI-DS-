import os
import sys
import unittest
from datetime import date

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from engine.temporal_parser import TemporalParser
from engine.ai_pipeline import ClinicAIEngine, decline_fio_genitive


class TestAIEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = ClinicAIEngine(mode="hybrid")

    def test_temporal_parser_intervals_and_weekend_shift(self):
        self.assertEqual(TemporalParser.extract_days_offset("гигиена через полгода"), 180)
        self.assertEqual(TemporalParser.extract_days_offset("повтор через полтора месяца"), 45)
        self.assertEqual(TemporalParser.extract_days_offset("прием раз в полгода"), 180)
        self.assertEqual(TemporalParser.extract_days_offset("в ближайшие 2 недели"), 14)

        target_d, contact_d, lead = TemporalParser.calculate_contact_schedule(
            visit_date_str="2026-10-01", default_interval_days=21, lead_days=3, note_text="формик"
        )
        self.assertEqual(target_d, date(2026, 10, 22))
        self.assertLess(contact_d.weekday(), 5)  # Строго будний день (Пн-Пт)
        self.assertLessEqual(contact_d, target_d)
        self.assertGreater(lead, 0)

        # Явный тест переноса с субботы (2026-10-18 воскр - 1дн = субб 17 окт -> пятница 16 окт)
        _, weekend_shifted, _ = TemporalParser.calculate_contact_schedule(
            visit_date_str="2026-10-04", default_interval_days=14, lead_days=1, note_text=""
        )
        self.assertEqual(weekend_shifted, date(2026, 10, 16))
        self.assertEqual(weekend_shifted.weekday(), 4)  # Пятница

    def test_russian_doctor_fio_genitive_declension(self):
        self.assertEqual(decline_fio_genitive("Смирнова Елена Викторовна"), "Смирновой Елены Викторовны")
        self.assertEqual(decline_fio_genitive("Петров Алексей Сергеевич"), "Петрова Алексея Сергеевича")
        self.assertEqual(decline_fio_genitive("ОСМАНОВ ИЛЬЯС"), "Османова Ильяса")

    def test_hybrid_negation_guardrails_block_false_positives(self):
        res1 = self.engine.detect_clinical_trigger("формирователь не ставили, ждем заживления", "КТ 2х челюстей")
        self.assertEqual(res1["trigger_code"], "NONE")

        res2 = self.engine.detect_clinical_trigger("пациентка отказалась от гигиены", "Консультация")
        self.assertEqual(res2["trigger_code"], "NONE")

    def test_hybrid_detects_empty_comment_implant_services(self):
        res = self.engine.detect_clinical_trigger("", "Раскрытие имплантата и установка формирователя десны")
        self.assertEqual(res["trigger_code"], "GINGIVA_FORMER")

    def test_offer_and_admin_script_hide_anonymized_tokens(self):
        trig = self.engine.detect_clinical_trigger("направить на гигиену через полгода", "")
        offer = self.engine.generate_personalized_offer("Фамилия 780 Имя 780", "Жен", "young_mother", trig, "Смирнова Елена Викторовна")
        script = self.engine.generate_admin_script("Фамилия 780 Имя 780", "young_mother", trig, "Смирнова Елена Викторовна", date(2027, 3, 29), "гигиена", patient_id=780)
        self.assertNotIn("Фамилия", offer)
        self.assertNotIn("780", offer.splitlines()[0])
        self.assertNotIn("Фамилия", script)
        self.assertIn("Смирновой Елены Викторовны", offer)
        self.assertIn("Смирновой Елены Викторовны", script)


if __name__ == "__main__":
    unittest.main()
