import os
import sqlite3


def get_db_path(filename: str) -> str:
    cur_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(cur_dir, ".."))
    path = os.path.join(project_root, "databases", filename)
    if os.path.exists(path):
        return path
    return os.path.join("databases", filename)


def test_sqlite() -> None:
    print("=" * 60)
    print(" ПРОВЕРКА ЕДИНОЙ БАЗЫ SQLITE (databases/crm.db)")
    print("=" * 60)
    sqlite_path = get_db_path("crm.db")
    if not os.path.exists(sqlite_path):
        print(f"[!] Файл базы {sqlite_path} не найден!")
        return

    conn = sqlite3.connect(sqlite_path)
    cur = conn.cursor()

    patients_count = cur.execute("SELECT count(*) FROM v_analytics_patients;").fetchone()[0]
    visits_count = cur.execute("SELECT count(*) FROM v_analytics_visits;").fetchone()[0]
    items_count = cur.execute("SELECT count(*) FROM v_analytics_visit_items;").fetchone()[0]
    total_rev = cur.execute("SELECT COALESCE(sum(total_amount), 0) FROM v_analytics_visits;").fetchone()[0]
    queue_count = cur.execute("SELECT count(*) FROM contact_queue;").fetchone()[0]

    print(f"• Пациентов в базе:        {patients_count:,}")
    print(f"• Визитов в базе:          {visits_count:,}")
    print(f"• Услуг в базе:            {items_count:,}")
    print(f"• Общая выручка клиники:   {total_rev:,.2f} руб.")
    print(f"• Задач в contact_queue:   {queue_count:,}")

    print("\n--- СЕГМЕНТЫ (ИЗ ОБЕЗЛИЧЕННОГО VIEW v_analytics_patient_analytics) ---")
    for seg, cnt, avg_ltv, sum_ltv in cur.execute(
        """
        SELECT rfm_segment, count(*), round(avg(ltv_revenue), 2), round(sum(ltv_revenue), 2)
        FROM v_analytics_patient_analytics
        GROUP BY rfm_segment
        ORDER BY sum(ltv_revenue) DESC;
        """
    ).fetchall():
        print(f"  {seg:10s} | {cnt:5d} пац. | ср. LTV: {avg_ltv:10,.2f} | сумма: {sum_ltv:14,.2f}")

    print("\n--- ПРИМЕР ОЧЕРЕДИ ЗАБОТЫ (CONTACT_QUEUE) ---")
    for row in cur.execute(
        "SELECT task_id, patient_name, profile_type, clinical_reason, offer_text FROM contact_queue LIMIT 2;"
    ).fetchall():
        print(f"\n[Задача №{row[0]}] Пациент: {row[1]} | Профиль: {row[2]}")
        print(f"  Повод: {row[3]}")
        print(f"  Текст: \"{row[4][:110]}...\"")
    conn.close()


if __name__ == "__main__":
    test_sqlite()
