"""
Модуль парсинга временных маркеров и расчета дат контактов.
Извлекает из заметок врачей интервалы ('через полгода', 'через 2 нед', 'на 10 день')
и вычисляет оптимальную дату звонка администратора с упреждением и защитой от выходных.
"""
import re
from datetime import datetime, date, timedelta
from typing import Optional, Tuple

class TemporalParser:
    PATTERNS = [
        # Полгода / полтора года / полтора месяца / пару месяцев / полумесяц
        (re.compile(r"(?:через|ч/?з)\s+полтора\s+года", re.IGNORECASE), 540),
        (re.compile(r"(?:через|ч/?з)\s+полгода", re.IGNORECASE), 180),
        (re.compile(r"(?:через|ч/?з)\s+полтора\s+месяц[ае]?", re.IGNORECASE), 45),
        (re.compile(r"(?:через|ч/?з)\s+пар[уы]\s+месяц(?:а|ев)?", re.IGNORECASE), 60),
        (re.compile(r"(?:через|ч/?з)\s+пол(?:у)?месяц[ае]?", re.IGNORECASE), 15),

        # Дни: "через 10 дней", "ч/з 3 дня", "на 7-10 день", "дней через 5"
        (re.compile(r"(?:через|ч/?з)\s+(\d+)\s*(?:дн|ден|дней|дня)", re.IGNORECASE), "days"),
        (re.compile(r"(?:дн|дня|дней)\s+через\s+(\d+)", re.IGNORECASE), "days"),
        (re.compile(r"на\s+(\d+)(?:-\d+)?\s*(?:день|дн)", re.IGNORECASE), "days"),

        # Недели: "через пару недель", "через 2 недели", "недели через 3", "через неделю"
        (re.compile(r"(?:через|ч/?з)\s+пар[уы]\s+недел[ьи]", re.IGNORECASE), 14),
        (re.compile(r"(?:через|ч/?з)\s+(\d+)\s*(?:нед|недел|недели|недель)", re.IGNORECASE), "weeks"),
        (re.compile(r"недел[иь]\s+через\s+(\d+)", re.IGNORECASE), "weeks"),
        (re.compile(r"(?:через|ч/?з)\s+недел[юеи]", re.IGNORECASE), 7),

        # Месяцы: "через 3 месяца", "ч/з 6 мес", "месяца через 4", "через месяц"
        (re.compile(r"(?:через|ч/?з)\s+(\d+)\s*(?:мес|месяц|месяца|месяцев)", re.IGNORECASE), "months"),
        (re.compile(r"месяц(?:а|ев)?\s+через\s+(\d+)", re.IGNORECASE), "months"),
        (re.compile(r"(?:через|ч/?з)\s+месяц", re.IGNORECASE), 30),

        # Годы: "через 1 год", "через год"
        (re.compile(r"(?:через|ч/?з)\s+(\d+)\s*(?:год|года|лет)", re.IGNORECASE), "years"),
        (re.compile(r"(?:через|ч/?з)\s+год", re.IGNORECASE), 365),

        # Периодические и ближайшие формулировки ("раз в полгода", "в ближайшие 2 недели")
        (re.compile(r"раз\s+в\s+полгода", re.IGNORECASE), 180),
        (re.compile(r"раз\s+в\s+год", re.IGNORECASE), 365),
        (re.compile(r"раз\s+в\s+(\d+)\s*(?:мес|месяц\w*)", re.IGNORECASE), "months"),
        (re.compile(r"в\s+ближайш(?:ие|ую)\s+(\d+)\s*(?:нед|недел\w*)", re.IGNORECASE), "weeks"),
        (re.compile(r"в\s+ближайш(?:ие|ий)\s+(\d+)\s*(?:дн|дня|дней)", re.IGNORECASE), "days"),

        # Относительные
        (re.compile(r"в\s+след(?:ующем)?\s+месяце", re.IGNORECASE), 30),
    ]

    @classmethod
    def extract_days_offset(cls, text: str) -> Optional[int]:
        if not text:
            return None
        text = text.lower()
        for pattern, handler in cls.PATTERNS:
            m = pattern.search(text)
            if not m:
                continue
            if isinstance(handler, int):
                return handler
            elif handler == "days":
                return int(m.group(1))
            elif handler == "weeks":
                return int(m.group(1)) * 7
            elif handler == "months":
                return int(m.group(1)) * 30
            elif handler == "years":
                return int(m.group(1)) * 365
        return None

    @classmethod
    def calculate_contact_schedule(
        cls, 
        visit_date_str: str, 
        default_interval_days: int = 180, 
        lead_days: int = 7,
        note_text: str = ""
    ) -> Tuple[date, date, int]:
        """
        Возвращает: (target_event_date, scheduled_contact_date, actual_lead_days)
        """
        try:
            base_date = datetime.strptime(visit_date_str[:10], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            base_date = date.today()
            
        # Если в заметке врача есть явный срок — берем его!
        extracted_offset = cls.extract_days_offset(note_text)
        interval = extracted_offset if extracted_offset is not None else default_interval_days
        
        target_event_date = base_date + timedelta(days=interval)
        
        actual_lead = min(lead_days, max(1, interval // 3))
        contact_date = target_event_date - timedelta(days=actual_lead)
        
        # Не звонить в выходные (воскресенье -> перенос на пятницу)
        if contact_date.weekday() == 6:
            contact_date -= timedelta(days=2)
        elif contact_date.weekday() == 5:
            contact_date -= timedelta(days=1)
            
        return target_event_date, contact_date, actual_lead
