"""
Аналитический инструментарий клиники «Ильфа» (Data Analyst Toolkit)
Работает строго через обезличенные SQL VIEW (без ПДн по 152-ФЗ) в единой БД SQLite.
Запуск:
    python analytics/analyst_toolkit.py
"""
import os
import sqlite3
import pandas as pd

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.environ["MPLCONFIGDIR"] = os.path.join(PROJECT_ROOT, "data", ".matplotlib")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = "#CBD5E1"
plt.rcParams["axes.linewidth"] = 0.8


def run_analytics():
    charts_dir = os.path.join(PROJECT_ROOT, "analytics", "charts")
    os.makedirs(charts_dir, exist_ok=True)
    db_path = os.path.join(PROJECT_ROOT, "databases", "crm.db")
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        _run_analytics_with_con(con, charts_dir)
    finally:
        con.close()


def _run_analytics_with_con(con: sqlite3.Connection, charts_dir: str):

    print("=" * 70)
    print(" 📊 АНАЛИТИЧЕСКИЙ ОТЧЕТ ДЛЯ ЗАЩИТЫ В ЖЮРИ: КЛИНИКА «ИЛЬФА»")
    print("=" * 70)

    # 1. Сезонность и динамика выручки по месяцам (строго без ПДн через v_analytics_visits)
    print("\n[1/4] Расчет помесячной динамики и сезонности...")
    df_monthly = pd.read_sql_query(
        """
        SELECT
            substr(visit_date, 1, 7) AS month,
            COUNT(visit_id) AS total_visits,
            SUM(has_paid_services) AS paid_visits,
            ROUND(SUM(total_amount), 2) AS revenue,
            ROUND(AVG(CASE WHEN has_paid_services = 1 THEN total_amount END), 2) AS avg_check
        FROM v_analytics_visits
        WHERE visit_date IS NOT NULL AND visit_date >= '2024-01-01'
        GROUP BY month
        ORDER BY month ASC;
        """,
        con,
    )

    plt.figure(figsize=(10, 4.5))
    plt.plot(
        df_monthly["month"],
        df_monthly["revenue"] / 1e6,
        marker="o",
        color="#0F766E",
        linewidth=2.5,
        markersize=6,
    )
    plt.title("Динамика выручки клиники по месяцам (млн руб.)", fontsize=14, fontweight="bold", pad=15)
    plt.xlabel("Месяц", fontsize=11)
    plt.ylabel("Выручка (млн руб.)", fontsize=11)
    plt.grid(True, linestyle="--", alpha=0.5)
    plt.xticks(rotation=45)
    plt.tight_layout()
    chart_rev_path = os.path.join(charts_dir, "1_monthly_revenue.png")
    plt.savefig(chart_rev_path, dpi=200)
    plt.close()
    print(f"  [+] График сезонности сохранен в: {chart_rev_path}")

    # 2. Сегментация базы пациентов (через v_analytics_patient_analytics)
    print("\n[2/4] Сегментация базы пациентов (LTV / Frequency)...")
    df_segments = pd.read_sql_query(
        """
        SELECT
            rfm_segment,
            COUNT(*) AS patients_count,
            ROUND(SUM(ltv_revenue), 2) AS total_revenue,
            ROUND(AVG(ltv_revenue), 2) AS avg_ltv,
            ROUND(AVG(total_visits), 1) AS avg_visits
        FROM v_analytics_patient_analytics
        GROUP BY rfm_segment
        ORDER BY total_revenue DESC;
        """,
        con,
    )

    plt.figure(figsize=(8, 5))
    colors = ["#0F766E", "#1D4ED8", "#F59E0B", "#94A3B8"]
    plt.pie(
        df_segments["total_revenue"],
        labels=df_segments["rfm_segment"],
        autopct="%1.1f%%",
        colors=colors[: len(df_segments)],
        startangle=140,
        explode=[0.05] + [0] * max(0, len(df_segments) - 1),
    )
    plt.title("Доли выручки по сегментам пациентов (LTV)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    chart_seg_path = os.path.join(charts_dir, "2_segments_pie.png")
    plt.savefig(chart_seg_path, dpi=200)
    plt.close()
    print(f"  [+] Диаграмма сегментов сохранена в: {chart_seg_path}")

    # 3. Недолеченные пациенты и просроченная гигиена (через обезличенные VIEW)
    print("\n[3/4] Поиск недолеченных пациентов (обрывы воронки, без ПДн)...")
    df_abutments = pd.read_sql_query(
        """
        SELECT
            patient_id,
            target_event_date,
            scheduled_contact_date,
            confidence
        FROM v_analytics_contact_queue
        WHERE trigger_code = 'GINGIVA_FORMER' AND status != 'booked';
        """,
        con,
    )

    df_hygiene_due = pd.read_sql_query(
        """
        SELECT
            patient_id,
            last_visit_date,
            ltv_revenue,
            ROUND(julianday('now') - julianday(last_visit_date), 0) AS days_since_last_visit
        FROM v_analytics_patient_analytics
        WHERE last_visit_date IS NOT NULL
          AND (julianday('now') - julianday(last_visit_date)) >= 180
          AND total_visits >= 2;
        """,
        con,
    )

    print(f"  • Найдено пациентов с формирователями без коронок: {len(df_abutments)}")
    print(f"  • Найдено постоянных пациентов с просроченной гигиеной (>6 мес): {len(df_hygiene_due)}")

    # 4. Финансовый потенциал
    avg_crown_price = 32000.0
    avg_hygiene_price = 5000.0
    potential_abutments = len(df_abutments) * avg_crown_price
    potential_hygiene = len(df_hygiene_due) * avg_hygiene_price
    total_potential = potential_abutments + potential_hygiene

    roi_data = []
    for conv_rate in [0.05, 0.10, 0.15, 0.20]:
        recovered_revenue = total_potential * conv_rate
        roi_data.append(
            {
                "Сценарий конверсии": f"{int(conv_rate * 100)}% пациентов вернулись",
                "Вернувшихся пациентов": int((len(df_abutments) + len(df_hygiene_due)) * conv_rate),
                "Дополнительная выручка клиники": f"{recovered_revenue:,.0f} руб.",
            }
        )
    df_roi = pd.DataFrame(roi_data)

    excel_path = os.path.join(PROJECT_ROOT, "analytics", "clinic_analytics_report.xlsx")
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        df_monthly.to_excel(writer, sheet_name="Помесячная динамика", index=False)
        df_segments.to_excel(writer, sheet_name="Сегменты LTV", index=False)
        df_abutments.to_excel(writer, sheet_name="Формирователи без коронок", index=False)
        df_hygiene_due.to_excel(writer, sheet_name="Просроченная гигиена", index=False)
        df_roi.to_excel(writer, sheet_name="Потенциал возврата", index=False)

    print(f"\n[+] Полный Excel-отчет сохранен в: {excel_path}")


if __name__ == "__main__":
    run_analytics()
