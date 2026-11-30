"""
Главный оркестратор гибридной AI-автоматизации (Guardrail Rules + PyTorch DentalTriggerNet).
Клиника «Ильфа».

1. Фильтрует отрицания и клинические отказы (Rule Guardrails) + классифицирует заметки/услуги нейросетью PyTorch.
2. Извлекает сроки и рассчитывает даты контакта (Target Date - Упреждение) без выходных.
3. Определяет психотип пациента (Мама, Пожилой, VIP, Недолеченный).
4. Генерирует персональный текст заботы (WhatsApp/SMS) с живым склонением ФИО + скрипт для администратора.
5. Идемпотентно обновляет таблицу contact_queue в crm.db (UPSERT, не затирая статусы booked/postponed/declined).
"""
import os
import re
import sqlite3
import sys
from datetime import date
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

try:
    from engine.temporal_parser import TemporalParser
    from engine.care_templates import CARE_TEMPLATES
    from engine.neural_classifier import NeuralTriggerClassifier
except ImportError:
    from temporal_parser import TemporalParser
    from care_templates import CARE_TEMPLATES
    from neural_classifier import NeuralTriggerClassifier


TRIGGER_METADATA: Dict[str, Dict[str, Any]] = {
    "GINGIVA_FORMER": {
        "trigger_code": "GINGIVA_FORMER",
        "title": "Установка формирователя десны (нужна постоянная коронка)",
        "template_key": "GINGIVA_FORMER",
        "default_interval": 21,
        "lead_days": 3,
        "priority": 95,
        "detail": "формирователь десны установлен, оптимальный срок перехода к коронке",
    },
    "CROWN_SCAN": {
        "trigger_code": "CROWN_SCAN",
        "title": "Готовность ортопедической конструкции (коронка/скан)",
        "template_key": "CROWN_SCAN",
        "default_interval": 14,
        "lead_days": 3,
        "priority": 90,
        "detail": "сканирование выполнено, конструкция изготавливается в лаборатории",
    },
    "HYGIENE_RECALL": {
        "trigger_code": "HYGIENE_RECALL",
        "title": "Профилактическая гигиена полости рта (назначение доктора)",
        "template_key": "HYGIENE_RECALL",
        "default_interval": 180,
        "lead_days": 7,
        "priority": 80,
        "detail": "плановая чистка зубов для сохранения здоровья десен",
    },
    "ROUTINE_CHECKUP": {
        "trigger_code": "ROUTINE_CHECKUP",
        "title": "Контрольный профилактический осмотр",
        "template_key": "HYGIENE_RECALL",
        "default_interval": 180,
        "lead_days": 7,
        "priority": 50,
        "detail": "плановый осмотр лечащего врача",
    },
    "NONE": {
        "trigger_code": "NONE",
        "title": "Повторный контакт не требуется (разовый визит / отказ)",
        "template_key": None,
        "default_interval": 0,
        "lead_days": 0,
        "priority": 0,
        "detail": "",
    },
}

_NEGATION_PATTERNS = [
    re.compile(r"(?:формик|формировател\w*|фдм)\s+(?:пока\s+)?не\s+(?:ставили|устанавлива\w*|установлен)", re.IGNORECASE),
    re.compile(r"не\s+(?:ставили|устанавливали)\s+(?:формик|формировател\w*|фдм)", re.IGNORECASE),
    re.compile(r"(?:от\s+гигиен\w*|от\s+чистк\w*|от\s+корон\w*|от\s+лечени\w*|от\s+протез\w*)\s+отказ", re.IGNORECASE),
    re.compile(r"отказ(?:ался|алась|ались)?\s+от\s+(?:гигиен\w*|чистк\w*|корон\w*|лечени\w*|имплант\w*|дальнейш)", re.IGNORECASE),
    re.compile(r"(?:гигиен\w*|чистк\w*|скан\w*|слеп\w*|профосмотр\w*)\s+не\s+(?:нужн\w*|требует\w*|проводил\w*|снимал\w*|будем)", re.IGNORECASE),
    re.compile(r"без\s+(?:гигиены|чистки|лечения|продолжения|консультации)", re.IGNORECASE),
    re.compile(r"только\s+(?:справка|кт\b|снимок|диск)", re.IGNORECASE),
    re.compile(r"(?:выписан|жалоб\s+нет).*(?:наблюдается\s+в\s+другой|уезжает)", re.IGNORECASE),
]


def decline_fio_genitive(fio: str) -> str:
    """Склоняет ФИО доктора в родительный падеж (кого? 'доктора Смирновой Елены Викторовны')."""
    if not fio or fio == "вашего лечащего врача":
        return "вашего лечащего врача"
    parts = fio.strip().split()
    if len(parts) < 2:
        return fio

    parts = [p.capitalize() if p.isupper() else p for p in parts]
    is_female = any(p.lower().endswith(("вна", "чна", "ова", "ева", "ина", "ая")) for p in parts)
    declined = []

    for i, p in enumerate(parts):
        lower = p.lower()
        if i == 0:
            if is_female:
                if lower.endswith("ая"):
                    declined.append(p[:-2] + "ой")
                elif lower.endswith(("ова", "ева", "ина")):
                    declined.append(p[:-1] + "ой")
                else:
                    declined.append(p)
            else:
                if lower.endswith(("ов", "ев", "ин", "ын")):
                    declined.append(p + "а")
                elif lower.endswith("ий"):
                    declined.append(p[:-2] + "ого")
                else:
                    declined.append(p)
        elif i == 1:
            if is_female:
                if lower.endswith("ия"):
                    declined.append(p[:-2] + "ии")
                elif lower.endswith("а") and len(lower) >= 2:
                    declined.append(p[:-1] + ("и" if lower[-2] in "гкхжшщч" else "ы"))
                elif lower.endswith("я"):
                    declined.append(p[:-1] + "и")
                else:
                    declined.append(p)
            else:
                if lower.endswith(("р", "м", "н", "с", "т", "л", "д", "б", "в", "г", "к", "п", "з")):
                    declined.append(p + "а")
                elif lower.endswith(("й", "ь")):
                    declined.append(p[:-1] + "я")
                else:
                    declined.append(p)
        elif i == 2:
            if is_female:
                declined.append(p[:-1] + "ы" if lower.endswith(("вна", "чна")) else p)
            else:
                declined.append(p + "а" if lower.endswith("вич") else p)
        else:
            declined.append(p)
    return " ".join(declined)


def _format_patient_display(patient_name: str, patient_id: Optional[int] = None) -> tuple[bool, str]:
    """Определяет, обезличено ли ФИО, и возвращает безопасное обращение для скрипта."""
    name = (patient_name or "").strip()
    is_anonymized = (not name) or ("Фамилия" in name) or any(c.isdigit() for c in name)
    if is_anonymized:
        label = f"Пациент #{patient_id}" if patient_id is not None else "Уважаемый пациент"
        return True, label
    return False, name


class ClinicAIEngine:
    def __init__(self, db_path: str = "databases/crm.db", mode: str = "hybrid"):
        if not os.path.exists(db_path):
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
            alt_path = os.path.join(project_root, "databases", "crm.db")
            if os.path.exists(alt_path):
                db_path = alt_path
        self.db_path = db_path
        self.mode = mode  # "hybrid" (Guardrails + PyTorch) | "rules_v1" (Baseline)
        self._neural: Optional[NeuralTriggerClassifier] = None
        if self.mode == "hybrid":
            self._neural = NeuralTriggerClassifier()

    def profile_patient(self, patient: Dict[str, Any], trigger_type: str, comment: str, services_list: str = "") -> str:
        """Определение психотипа по объективным сигналам из карты и чека."""
        gender = patient.get("gender", "")
        ltv = float(patient.get("ltv_revenue", 0.0) or 0.0)
        c_lower = ((comment or "") + " " + (services_list or "")).lower()

        if trigger_type in ("GINGIVA_FORMER", "CROWN_SCAN"):
            return "unfinished_treatment"

        if any(w in c_lower for w in ["детская стоматология", "молочн", "kids", "мама", "ребенок", "детск", "сын", "дочь"]):
            return "young_mother"

        if any(w in c_lower for w in ["пенсион", "пожилой", "бабушк", "дедушк", "съемный протез", "бюгель", "полный съемный"]):
            return "elderly"
        if ltv > 150000 and any(w in c_lower for w in ["коронк", "мост", "протез", "культевая"]):
            return "elderly"

        if gender == "Жен" and ltv < 70000:
            return "young_mother"

        return "busy_pro"

    def _detect_rules_v1(self, comment: str, services_text: str = "") -> Dict[str, Any]:
        """Старый детерминированный baseline (для честного A/B сравнения)."""
        c_lower = ((comment or "") + " " + (services_text or "")).lower()
        if any(w in c_lower for w in ["формик", "формировател", "установка формик", "фдм"]):
            meta = dict(TRIGGER_METADATA["GINGIVA_FORMER"])
        elif any(w in c_lower for w in ["скан под коронку", "скан под коронки", "слепок", "примерка/фикс", "ждем работу"]):
            meta = dict(TRIGGER_METADATA["CROWN_SCAN"])
        elif any(w in c_lower for w in ["направить на гигиену", "на гигиену", "гигиена", "чистк"]):
            meta = dict(TRIGGER_METADATA["HYGIENE_RECALL"])
        else:
            meta = dict(TRIGGER_METADATA["ROUTINE_CHECKUP"])
        meta["confidence"] = 1.0
        meta["model_variant"] = "rules_v1"
        return meta

    def detect_clinical_trigger(self, comment: str, services_text: str = "") -> Dict[str, Any]:
        """
        Гибридная детекция триггера:
        - В режиме 'rules_v1' — legacy baseline.
        - В режиме 'hybrid' — клинические Guardrails + нейросеть PyTorch DentalTriggerNet.
        """
        if self.mode == "rules_v1":
            return self._detect_rules_v1(comment, services_text)

        comment_clean = (comment or "").strip()
        services_clean = (services_text or "").strip()
        c_lower = (comment_clean + " " + services_clean).lower()

        # 1. Hard Guardrail: явные отрицания и отказы -> NONE
        for pat in _NEGATION_PATTERNS:
            if pat.search(comment_clean):
                meta = dict(TRIGGER_METADATA["NONE"])
                meta["confidence"] = 0.96
                meta["model_variant"] = "hybrid_nn_v2"
                return meta

        # 2. Hard Guardrail: однозначные услуги при пустом или нейтральном комментарии
        srv_lower = services_clean.lower()
        if "формировател" in srv_lower or "раскрытие имплант" in srv_lower:
            meta = dict(TRIGGER_METADATA["GINGIVA_FORMER"])
            meta["confidence"] = 0.98
            meta["model_variant"] = "hybrid_nn_v2"
            return meta
        if any(k in srv_lower for k in ["слепок", "оттиск", "интраоральное сканирование", "скан под корон"]):
            meta = dict(TRIGGER_METADATA["CROWN_SCAN"])
            meta["confidence"] = 0.95
            meta["model_variant"] = "hybrid_nn_v2"
            return meta

        # 3. Нейросетевой классификатор PyTorch DentalTriggerNet (сленг, опечатки, контекст)
        assert self._neural is not None
        nn_label, nn_conf, _ = self._neural.predict(comment_clean, services_clean)

        # 4. Безопасный арбитраж при низкой уверенности нейросети (< 0.38 при пороге случайности 0.20)
        chosen_label = nn_label
        if nn_conf < 0.38:
            if any(w in c_lower for w in ["формик", "фдм", "формировател"]):
                chosen_label = "GINGIVA_FORMER"
            elif any(w in c_lower for w in ["слеп", "оттиск", "скан под корон", "циркон", "зубного техник", "в лабу"]):
                chosen_label = "CROWN_SCAN"
            elif any(w in c_lower for w in ["гигиен", "чистк", "airflow", "эйрфлоу", "налет", "камн", "скейл"]):
                chosen_label = "HYGIENE_RECALL"
            elif any(w in c_lower for w in ["контрол", "осмотр", "чекап", "профосмотр", "показаться"]):
                chosen_label = "ROUTINE_CHECKUP"
            else:
                chosen_label = "NONE"

        meta = dict(TRIGGER_METADATA.get(chosen_label, TRIGGER_METADATA["NONE"]))
        meta["confidence"] = round(nn_conf, 3)
        meta["model_variant"] = "hybrid_nn_v2"
        return meta

    def generate_personalized_offer(
        self,
        patient_name: str,
        gender: str,
        profile_type: str,
        trigger_info: Dict[str, Any],
        doctor_name: str,
    ) -> str:
        """Формирует персонализированное заботливое сообщение с правильным склонением и без утечки цифр."""
        is_anon, _ = _format_patient_display(patient_name)
        parts = (patient_name or "").strip().split()
        if not is_anon and len(parts) >= 2:
            first_name = parts[1]
            greeting = f"Здравствуйте, {patient_name}" if profile_type == "elderly" else f"{first_name}, добрый день"
        else:
            greeting = "Здравствуйте" if profile_type == "elderly" else "Добрый день"

        templates = CARE_TEMPLATES.get(profile_type, CARE_TEMPLATES["busy_pro"])
        tkey = trigger_info.get("template_key") or "HYGIENE_RECALL"
        if tkey not in templates and tkey in ("GINGIVA_FORMER", "CROWN_SCAN"):
            templates = CARE_TEMPLATES["unfinished_treatment"]
        template_text = templates.get(tkey) or list(templates.values())[0]

        doc_declined = decline_fio_genitive(doctor_name)
        return template_text.format(
            greeting=greeting,
            patient_name=patient_name if not is_anon else "уважаемый пациент",
            admin_name="Анна",
            doctor_name=doc_declined,
            stage_detail=trigger_info.get("detail", "плановые рекомендации"),
        )

    def generate_admin_script(
        self,
        patient_name: str,
        profile_type: str,
        trigger_info: Dict[str, Any],
        doctor_name: str,
        target_date: date,
        note_text: str,
        patient_id: Optional[int] = None,
    ) -> str:
        """Создает шпаргалку-скрипт для администратора без утечки 'Фамилия 780' и со склонением врача."""
        date_str = target_date.strftime("%d.%m.%Y")
        profile_desc = {
            "young_mother": "Молодая мама / Семья (акцент на комфорт, отсутствие боли, удобное время)",
            "elderly": "Пожилой пациент (акцент на надежность, гарантии, удобство жевания, утро)",
            "busy_pro": "Занятой профессионал / VIP (лаконично, четко, слоты 08:30 или 19:30)",
            "unfinished_treatment": "Критический этап (важно завершить вовремя, чтобы защитить результат)",
        }.get(profile_type, "Стандартный пациент")

        is_anon, safe_display = _format_patient_display(patient_name, patient_id)
        spoken_greeting = "Здравствуйте!" if is_anon else f"Здравствуйте, {safe_display}!"
        doc_declined = decline_fio_genitive(doctor_name)
        note_clean = (note_text or "По данным оказанных услуг").strip()

        return (
            f"📋 КАРТОЧКА ЗВОНКА АДМИНИСТРАТОРА ({safe_display}):\n"
            f"• Профиль пациента: {profile_desc}\n"
            f"• Целевой срок приема: {date_str}\n"
            f"• Лечащий врач: {doctor_name or 'не указан'}\n"
            f"• Основание (из карты): «{note_clean}»\n"
            f"💬 С чего начать:\n"
            f"   «{spoken_greeting} Это Анна, клиника «Ильфа». Звоню по поручению доктора {doc_declined}...»\n"
            f"🎯 Задача: Согласовать конкретный слот до {date_str}."
        )

    def process_and_queue_all_triggers(self):
        """
        Сканирует визиты (включая визиты без комментариев, но с важными услугами)
        и идемпотентно обновляет contact_queue без потери уже обработанных статусов (booked/postponed/declined).
        """
        if not os.path.exists(self.db_path):
            print(f"[!] База {self.db_path} не найдена!")
            return

        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        # Единая схема contact_queue (БЕЗ DROP TABLE — не удаляем историю звонков!)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS contact_queue (
                task_id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                visit_id INTEGER,
                patient_name TEXT NOT NULL,
                profile_type TEXT NOT NULL,
                trigger_code TEXT NOT NULL,
                clinical_reason TEXT NOT NULL,
                target_event_date TEXT NOT NULL,
                scheduled_contact_date TEXT NOT NULL,
                advance_lead_days INTEGER NOT NULL,
                priority_score INTEGER NOT NULL,
                model_variant TEXT NOT NULL DEFAULT 'hybrid_nn_v2',
                confidence REAL NOT NULL DEFAULT 1.0,
                offer_text TEXT NOT NULL,
                admin_call_script TEXT NOT NULL,
                status TEXT DEFAULT 'new',
                appointment_date TEXT,
                admin_notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(patient_id, trigger_code),
                FOREIGN KEY(patient_id) REFERENCES patients(patient_id)
            );
        """)

        query = """
            SELECT
                p.patient_id,
                p.full_name,
                p.gender,
                v.visit_id,
                v.visit_date,
                v.author,
                COALESCE(v.comment, ''),
                pa.ltv_revenue,
                GROUP_CONCAT(vi.service_name, ' | ') as services_list,
                MAX(vi.doctor) as doctor_name
            FROM visits v
            JOIN patients p ON v.patient_id = p.patient_id
            LEFT JOIN patient_analytics pa ON p.patient_id = pa.patient_id
            LEFT JOIN visit_items vi ON v.visit_id = vi.visit_id
            GROUP BY v.visit_id
            ORDER BY v.visit_date DESC;
        """
        cur.execute(query)
        visits = cur.fetchall()

        upserted_tasks = 0
        seen_patients = set()

        for row in visits:
            (pid, p_name, p_gender, vid, v_date, v_author, v_comment, p_ltv, s_list, doc_name) = row
            if pid in seen_patients:
                continue

            services_str = s_list or ""
            # Пропускаем полностью пустые осмотры без заметок и без значимых услуг
            if not v_comment.strip() and not any(k in services_str.lower() for k in ["формировател", "слепок", "оттиск", "скан", "гигиен", "имплант"]):
                continue

            trigger_info = self.detect_clinical_trigger(v_comment, services_str)
            if trigger_info["trigger_code"] == "NONE":
                continue

            if trigger_info["trigger_code"] == "ROUTINE_CHECKUP" and not v_comment.strip():
                continue

            profile = self.profile_patient({"gender": p_gender, "ltv_revenue": p_ltv}, trigger_info["trigger_code"], v_comment, services_str)
            doctor = doc_name if doc_name else (v_author or "вашего лечащего врача")

            target_date, contact_date, lead_days = TemporalParser.calculate_contact_schedule(
                visit_date_str=v_date,
                default_interval_days=trigger_info["default_interval"],
                lead_days=trigger_info["lead_days"],
                note_text=v_comment,
            )

            offer_text = self.generate_personalized_offer(
                patient_name=p_name,
                gender=p_gender,
                profile_type=profile,
                trigger_info=trigger_info,
                doctor_name=doctor,
            )

            admin_script = self.generate_admin_script(
                patient_name=p_name,
                profile_type=profile,
                trigger_info=trigger_info,
                doctor_name=doctor,
                target_date=target_date,
                note_text=v_comment,
                patient_id=pid,
            )

            # Идемпотентный UPSERT: обновляет ТОЛЬКО необработанные задачи (status = 'new'),
            # сохраняя все уже проставленные статусы booked/postponed/no_answer/declined!
            cur.execute("""
                INSERT INTO contact_queue (
                    patient_id, visit_id, patient_name, profile_type, trigger_code,
                    clinical_reason, target_event_date, scheduled_contact_date,
                    advance_lead_days, priority_score, model_variant, confidence,
                    offer_text, admin_call_script, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'new')
                ON CONFLICT(patient_id, trigger_code) DO UPDATE SET
                    visit_id = excluded.visit_id,
                    patient_name = excluded.patient_name,
                    profile_type = excluded.profile_type,
                    clinical_reason = excluded.clinical_reason,
                    target_event_date = excluded.target_event_date,
                    scheduled_contact_date = excluded.scheduled_contact_date,
                    advance_lead_days = excluded.advance_lead_days,
                    priority_score = excluded.priority_score,
                    model_variant = excluded.model_variant,
                    confidence = excluded.confidence,
                    offer_text = excluded.offer_text,
                    admin_call_script = excluded.admin_call_script,
                    updated_at = CURRENT_TIMESTAMP
                WHERE contact_queue.status = 'new';
            """, (
                pid, vid, p_name, profile, trigger_info["trigger_code"],
                trigger_info["title"], target_date.strftime("%Y-%m-%d"),
                contact_date.strftime("%Y-%m-%d"), lead_days,
                trigger_info["priority"], trigger_info["model_variant"], trigger_info["confidence"],
                offer_text, admin_script,
            ))

            seen_patients.add(pid)
            upserted_tasks += 1

        conn.commit()
        preserved = cur.execute("SELECT count(*) FROM contact_queue WHERE status != 'new'").fetchone()[0]
        total = cur.execute("SELECT count(*) FROM contact_queue").fetchone()[0]
        conn.close()
        print(f"[+] Гибридный AI Pipeline ({self.mode}): обработано {upserted_tasks} задач | Всего в очереди: {total} | Сохранено обработанных статусов: {preserved}")


if __name__ == "__main__":
    engine = ClinicAIEngine(mode="hybrid")
    engine.process_and_queue_all_triggers()
