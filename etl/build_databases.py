import os
import sys
import glob
import re
import json
import sqlite3
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor
import xlrd
import bcrypt

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from engine.pii_scrubber import scrub_comment

MAX_LEVENSHTEIN_LEN = 1024


def levenshtein_distance(s1: str, s2: str) -> int:
    """Чистый посимвольный алгоритм Левенштейна на Python (корректно для UTF-8 кириллицы)."""
    if not s1:
        return len(s2)
    if not s2:
        return len(s1)
    if len(s1) > MAX_LEVENSHTEIN_LEN or len(s2) > MAX_LEVENSHTEIN_LEN:
        return -1
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    prev = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1, start=1):
        curr = [i]
        for j, c2 in enumerate(s2, start=1):
            cost = 0 if c1 == c2 else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]

def parse_date(val):
    if not val:
        return None
    val_str = str(val).strip()
    # Format: DD.MM.YYYY
    m = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})", val_str)
    if m:
        day, month, year = m.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"
    # Format: YYYY-MM-DD
    m2 = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", val_str)
    if m2:
        year, month, day = m2.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"
    return val_str

def clean_str(val):
    if val is None:
        return ""
    s = str(val).strip()
    if s.endswith(".0") and s[:-2].isdigit():
        s = s[:-2]
    return s

def classify_service(name):
    name_lower = name.lower()
    if any(k in name_lower for k in ["рентген", "снимок", "кт", "оптг", "диагностик", "радиовизиограф"]):
        return "DIAGNOSTIC", "Диагностика"
    elif any(k in name_lower for k in ["гигиен", "чистк", "air flow", "ультразвук", "optragate", "оптрагейт"]):
        return "HYGIENE", "Профгигиена"
    elif any(k in name_lower for k in ["удален", "экстракц", "резекц"]):
        return "EXTRACTION", "Хирургия (удаление)"
    elif any(k in name_lower for k in ["имплант", "формировател", "формик", "абатмент"]):
        return "IMPLANT", "Имплантация"
    elif any(k in name_lower for k in ["коронк", "протез", "мост", "слепок", "скан", "винир"]):
        return "PROSTHETICS", "Ортопедия (протезирование)"
    elif any(k in name_lower for k in ["ортодонт", "брекет", "элайнер", "коррекц", "дуг"]):
        return "ORTHODONTICS", "Ортодонтия"
    elif any(k in name_lower for k in ["кариес", "пульпит", "периодонтит", "пломб", "лечение"]):
        return "THERAPY", "Терапия"
    return "OTHER", "Консультация и прочее"

def parse_single_file(file_path):
    try:
        book = xlrd.open_workbook(file_path)
        sheet = book.sheet_by_index(0)
        
        header = {}
        for r in range(min(10, sheet.nrows)):
            k = clean_str(sheet.cell_value(r, 0))
            v = clean_str(sheet.cell_value(r, 1))
            if k:
                header[k] = v
        
        filename = os.path.basename(file_path)
        # Extract visit id from filename or header
        fn_match = re.search(r"№\s*(\d+)", filename)
        visit_id = int(fn_match.group(1)) if fn_match else int(float(header.get("№", 0)))
        
        visit_date = parse_date(header.get("Дата визита"))
        last_name = header.get("Фамилия", "").strip()
        first_name = header.get("Имя", "").strip()
        gender = header.get("Пол", "").strip()
        author = header.get("Автор", "").strip()
        comment = header.get("Комментарий", "").strip()
        counterparty = header.get("Контрагент", "").strip()
        warehouse = header.get("Склад", "").strip()
        
        # Parse services table (from row 12 onwards)
        services = []
        total_amount = 0.0
        for r in range(12, sheet.nrows):
            srv_name = clean_str(sheet.cell_value(r, 0))
            if not srv_name or srv_name == "Итого":
                continue
            doctor = clean_str(sheet.cell_value(r, 1)) if sheet.ncols > 1 else ""
            try:
                qty = float(sheet.cell_value(r, 2)) if sheet.ncols > 2 and sheet.cell_value(r, 2) != "" else 1.0
            except (ValueError, TypeError):
                qty = 1.0
            try:
                price = float(sheet.cell_value(r, 3)) if sheet.ncols > 3 and sheet.cell_value(r, 3) != "" else 0.0
            except (ValueError, TypeError):
                price = 0.0
            try:
                line_total = float(sheet.cell_value(r, 4)) if sheet.ncols > 4 and sheet.cell_value(r, 4) != "" else qty * price
            except (ValueError, TypeError):
                line_total = qty * price
            
            stage_code, category = classify_service(srv_name)
            
            services.append({
                "service_name": srv_name,
                "doctor": doctor,
                "quantity": qty,
                "price": price,
                "line_total": line_total,
                "stage_code": stage_code,
                "category": category
            })
            total_amount += line_total
            
        return {
            "visit_id": visit_id,
            "filename": filename,
            "visit_date": visit_date,
            "last_name": last_name,
            "first_name": first_name,
            "full_name": f"{last_name} {first_name}".strip(),
            "gender": gender,
            "author": author,
            "comment": comment,
            "counterparty": counterparty,
            "warehouse": warehouse,
            "total_amount": round(total_amount, 2),
            "services_count": len(services),
            "has_paid_services": len(services) > 0 and total_amount > 0,
            "services": services
        }, None
    except Exception as e:
        return None, {"file": os.path.basename(file_path), "error": str(e)}

def build_databases(sample_size=None):
    # Корректное определение корня проекта независимо от того, откуда запущен скрипт
    cur_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(cur_dir, "..")) if os.path.basename(cur_dir) == "etl" else os.path.abspath(".")
    
    db_dir = os.path.join(project_root, "databases")
    data_dir = os.path.join(project_root, "data")
    anon_dir = os.path.join(project_root, "anonymized")
    
    os.makedirs(db_dir, exist_ok=True)
    os.makedirs(data_dir, exist_ok=True)
    
    files = glob.glob(os.path.join(anon_dir, "*.xls"))
    if sample_size:
        files = files[:sample_size]
    
    print(f"[*] Parsing {len(files)} XLS files from {anon_dir}...")
    start_time = datetime.now()
    
    results = []
    errors = []
    with ProcessPoolExecutor() as executor:
        for res, err in executor.map(parse_single_file, files, chunksize=100):
            if res:
                results.append(res)
            if err:
                errors.append(err)
                
    duration = (datetime.now() - start_time).total_seconds()
    print(f"[+] Successfully parsed {len(results)} files in {duration:.2f} seconds! Errors: {len(errors)}")
    
    if errors:
        with open(os.path.join(data_dir, "parse_errors.json"), "w", encoding="utf-8") as f:
            json.dump(errors, f, ensure_ascii=False, indent=2)

    # Санитизация свободных комментариев врачей (152-ФЗ)
    for r in results:
        r["comment"] = scrub_comment(r.get("comment", ""))

    # Extract unique patients with bucketed fuzzy deduplication for real (non-numbered) names
    patients_dict = {}
    fuzzy_buckets = {}
    fuzzy_merged = 0
    for r in results:
        fio = r["full_name"]
        if not fio:
            continue
        if fio in patients_dict:
            continue

        matched_key = None
        has_digits = any(ch.isdigit() for ch in fio)
        if not has_digits and len(fio) >= 5:
            bucket_key = (r.get("gender", ""), fio[0].lower())
            for cand_fio in fuzzy_buckets.get(bucket_key, []):
                if abs(len(cand_fio) - len(fio)) <= 2:
                    dist = levenshtein_distance(fio.lower(), cand_fio.lower())
                    if 0 < dist <= 2:
                        matched_key = cand_fio
                        fuzzy_merged += 1
                        break

        if matched_key:
            patients_dict[fio] = patients_dict[matched_key]
        else:
            patients_dict[fio] = {
                "patient_id": len({v["patient_id"] for v in patients_dict.values()}) + 1,
                "full_name": fio,
                "last_name": r["last_name"],
                "first_name": r["first_name"],
                "gender": r["gender"]
            }
            if not has_digits and len(fio) >= 5:
                bucket_key = (r.get("gender", ""), fio[0].lower())
                fuzzy_buckets.setdefault(bucket_key, []).append(fio)

    unique_patients = {v["patient_id"]: v for v in patients_dict.values()}
    print(f"[*] Unique patients: {len(unique_patients)} (fuzzy merged via Python Levenshtein: {fuzzy_merged})")

    for r in results:
        fio = r["full_name"]
        r["patient_id"] = patients_dict.get(fio, {}).get("patient_id", 0)

    # Build SQLite database (databases/crm.db)
    sqlite_path = os.path.join(db_dir, "crm.db")
    if os.path.exists(sqlite_path):
        os.remove(sqlite_path)

    print(f"[*] Building SQLite database: {sqlite_path}...")
    conn = sqlite3.connect(sqlite_path)
    conn.execute("PRAGMA journal_mode = WAL;")
    cur = conn.cursor()

    # Security tables (RBAC users, revoked JWT jti, 152-FZ audit log)
    cur.execute("""
    CREATE TABLE users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        full_name TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)
    cur.execute("""
    CREATE TABLE revoked_sessions (
        jti TEXT PRIMARY KEY,
        expires_at TEXT NOT NULL
    );
    """)
    cur.execute("""
    CREATE TABLE audit_log (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT DEFAULT CURRENT_TIMESTAMP,
        username TEXT NOT NULL,
        role TEXT NOT NULL,
        action TEXT NOT NULL,
        resource_id TEXT,
        ip_address TEXT
    );
    """)

    # Seed demo accounts ONLY outside production (and respect DEMO_MODE)
    app_env = os.environ.get("APP_ENV", "development").strip().lower()
    demo_mode = os.environ.get("DEMO_MODE", "true" if app_env != "production" else "false").strip().lower() == "true"
    if app_env == "production" and demo_mode:
        raise RuntimeError("FATAL SECURITY: DEMO_MODE запрещен в production-окружении!")
    if demo_mode:
        demo_users = [
            ("admin", bcrypt.hashpw(b"admin", bcrypt.gensalt()).decode("utf-8"), "admin", "Главный врач / Руководитель"),
            ("registrar", bcrypt.hashpw(b"registrar", bcrypt.gensalt()).decode("utf-8"), "registrar", "Администратор ресепшена"),
        ]
        cur.executemany(
            "INSERT INTO users (username, password_hash, role, full_name) VALUES (?, ?, ?, ?);",
            demo_users,
        )

    # Create clinical CRM tables
    cur.execute("""
    CREATE TABLE patients (
        patient_id INTEGER PRIMARY KEY,
        full_name TEXT NOT NULL,
        last_name TEXT,
        first_name TEXT,
        gender TEXT
    );
    """)
    cur.execute("""
    CREATE TABLE visits (
        visit_id INTEGER PRIMARY KEY,
        patient_id INTEGER NOT NULL,
        visit_date TEXT,
        author TEXT,
        warehouse TEXT,
        comment TEXT,
        total_amount REAL,
        services_count INTEGER,
        has_paid_services INTEGER,
        FOREIGN KEY(patient_id) REFERENCES patients(patient_id)
    );
    """)
    cur.execute("""
    CREATE TABLE visit_items (
        item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        visit_id INTEGER NOT NULL,
        service_name TEXT,
        doctor TEXT,
        quantity REAL,
        price REAL,
        line_total REAL,
        stage_code TEXT,
        category TEXT,
        FOREIGN KEY(visit_id) REFERENCES visits(visit_id)
    );
    """)
    cur.execute("""
    CREATE TABLE contact_queue (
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

    patient_rows = [
        (p["patient_id"], p["full_name"], p["last_name"], p["first_name"], p["gender"])
        for p in unique_patients.values()
    ]
    cur.executemany("INSERT INTO patients VALUES (?, ?, ?, ?, ?);", patient_rows)
    
    visit_rows = []
    item_rows = []
    for r in results:
        visit_rows.append((
            r["visit_id"],
            r["patient_id"],
            r["visit_date"],
            r["author"],
            r["warehouse"],
            r["comment"],
            r["total_amount"],
            r["services_count"],
            1 if r["has_paid_services"] else 0
        ))
        for it in r["services"]:
            item_rows.append((
                r["visit_id"],
                it["service_name"],
                it["doctor"],
                it["quantity"],
                it["price"],
                it["line_total"],
                it["stage_code"],
                it["category"]
            ))
            
    cur.executemany("INSERT INTO visits VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);", visit_rows)
    cur.executemany("INSERT INTO visit_items (visit_id, service_name, doctor, quantity, price, line_total, stage_code, category) VALUES (?, ?, ?, ?, ?, ?, ?, ?);", item_rows)
    
    # Build analytics mart: patient_analytics
    cur.execute("""
    CREATE TABLE patient_analytics AS
    SELECT 
        p.patient_id,
        p.full_name,
        p.gender,
        MIN(v.visit_date) AS first_visit_date,
        MAX(v.visit_date) AS last_visit_date,
        COUNT(v.visit_id) AS total_visits,
        SUM(v.has_paid_services) AS paid_visits,
        ROUND(SUM(v.total_amount), 2) AS ltv_revenue,
        ROUND(AVG(CASE WHEN v.has_paid_services = 1 THEN v.total_amount END), 2) AS avg_check,
        CASE 
            WHEN SUM(v.total_amount) >= 50000 THEN 'VIP'
            WHEN COUNT(v.visit_id) >= 3 THEN 'LOYAL'
            WHEN COUNT(v.visit_id) = 1 THEN 'ONE_TIME'
            ELSE 'REGULAR'
        END AS rfm_segment
    FROM patients p
    JOIN visits v ON p.patient_id = v.patient_id
    GROUP BY p.patient_id;
    """)
    
    cur.execute("CREATE INDEX idx_visits_patient ON visits(patient_id);")
    cur.execute("CREATE INDEX idx_visits_date ON visits(visit_date);")
    cur.execute("CREATE INDEX idx_items_visit ON visit_items(visit_id);")
    cur.execute("CREATE INDEX idx_analytics_segment ON patient_analytics(rfm_segment);")
    cur.execute("CREATE INDEX idx_queue_schedule ON contact_queue(scheduled_contact_date, status);")

    # Обезличенные аналитические SQL VIEW внутри SQLite (без ПДн по 152-ФЗ)
    cur.execute("DROP VIEW IF EXISTS v_analytics_patients;")
    cur.execute("DROP VIEW IF EXISTS v_analytics_visits;")
    cur.execute("DROP VIEW IF EXISTS v_analytics_visit_items;")
    cur.execute("DROP VIEW IF EXISTS v_analytics_patient_analytics;")
    cur.execute("DROP VIEW IF EXISTS v_analytics_contact_queue;")

    cur.execute("CREATE VIEW v_analytics_patients AS SELECT patient_id, gender FROM patients;")
    cur.execute(
        "CREATE VIEW v_analytics_visits AS SELECT visit_id, patient_id, visit_date, warehouse, total_amount, services_count, has_paid_services FROM visits;"
    )
    cur.execute(
        "CREATE VIEW v_analytics_visit_items AS SELECT item_id, visit_id, service_name, doctor, quantity, price, line_total, stage_code, category FROM visit_items;"
    )
    cur.execute(
        "CREATE VIEW v_analytics_patient_analytics AS SELECT patient_id, gender, first_visit_date, last_visit_date, total_visits, paid_visits, ltv_revenue, avg_check, rfm_segment FROM patient_analytics;"
    )
    cur.execute(
        "CREATE VIEW v_analytics_contact_queue AS SELECT task_id, patient_id, visit_id, profile_type, trigger_code, target_event_date, scheduled_contact_date, advance_lead_days, priority_score, model_variant, confidence, status, created_at FROM contact_queue;"
    )

    conn.commit()
    conn.close()
    print(f"[+] SQLite crm.db successfully created with PII-free analytics VIEWs! Size: {os.path.getsize(sqlite_path) / 1024:.1f} KB")
    print("[SUCCESS] Single SQLite database (crm.db) is built and ready for the team!")

if __name__ == "__main__":
    size = int(sys.argv[1]) if len(sys.argv) > 1 else None
    build_databases(size)
