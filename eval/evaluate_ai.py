"""
Честный стенд оценки ИИ-пайплайна (Evaluation Harness): Baseline (rules_v1) vs Hybrid (rules_v2 + PyTorch DentalTriggerNet).
Без скрытых фолбэков и без подгонки под 100%.
Считает:
1. Per-class Precision / Recall / F1, Macro-F1, F2 для критичных этапов (GINGIVA_FORMER, CROWN_SCAN) и Confusion Matrix.
2. Точность дат (Exact Match +-0д, Tolerance +-3д, MAE в днях).
3. Точность определения психотипа (Accuracy, Macro-F1).
4. Детерминированный гейт качества сгенерированных текстов (падеж, отсутствие цифр/Фамилия, длина, отсутствие скидок 2-5%).
5. Производительность (latency мс/запись, размер весов, стоимость OPEX).
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from engine.ai_pipeline import ClinicAIEngine
from engine.temporal_parser import TemporalParser
from eval.synthetic_benchmark import OUT_JSON, save_synthetic_dataset

CLASSES = ["GINGIVA_FORMER", "CROWN_SCAN", "HYGIENE_RECALL", "ROUTINE_CHECKUP", "NONE"]
PROFILES = ["young_mother", "elderly", "busy_pro", "unfinished_treatment"]
REPORT_PATH = os.path.join(PROJECT_ROOT, "data", "eval_metrics_report.json")


def _classification_metrics(y_true: List[str], y_pred: List[str], labels: List[str]) -> Dict[str, Any]:
    per_class: Dict[str, Dict[str, Any]] = {}
    matrix = {t: {p: 0 for p in labels} for t in labels}
    for t, p in zip(y_true, y_pred):
        matrix.setdefault(t, {lbl: 0 for lbl in labels})
        matrix[t][p] = matrix[t].get(p, 0) + 1

    f1_list = []
    for cls in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == cls and p == cls)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != cls and p == cls)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == cls and p != cls)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        f2 = (5 * prec * rec / (4 * prec + rec)) if (4 * prec + rec) > 0 else 0.0
        support = tp + fn
        per_class[cls] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "f2": round(f2, 4),
            "support": support,
        }
        if support > 0:
            f1_list.append(f1)

    accuracy = sum(1 for t, p in zip(y_true, y_pred) if t == p) / max(1, len(y_true))
    macro_f1 = sum(f1_list) / max(1, len(f1_list))
    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": per_class,
        "confusion_matrix": matrix,
    }


def _check_text_quality(offer_text: str, admin_script: str, doctor_name: str, is_anonymized: bool) -> Dict[str, Any]:
    """Детерминированная проверка качества текста (Слой 1)."""
    reasons = []
    if not (120 <= len(offer_text) <= 850):
        reasons.append(f"length_out_of_range({len(offer_text)})")
    if "{" in offer_text or "}" in offer_text or "None" in offer_text:
        reasons.append("unformatted_placeholder")
    first_line = offer_text.splitlines()[0] if offer_text else ""
    if "Фамилия" in first_line or "Фамилия" in admin_script or any(c.isdigit() for c in first_line):
        reasons.append("anonymized_token_leak")
    if re.search(r"скидк[ауи]\s+[2-5]\s*%", offer_text.lower()):
        reasons.append("forbidden_small_discount")

    # Проверка, что ФИО врача не осталось в именительном падеже после 'доктора ' / 'хирурга '
    doc_parts = (doctor_name or "").strip().split()
    if len(doc_parts) >= 2:
        raw_surname = doc_parts[0]
        if f"доктора {raw_surname} " in offer_text or f"хирурга {raw_surname} " in offer_text or f"доктора {raw_surname} " in admin_script:
            if not raw_surname.lower().endswith(("ко", "енко", "их", "ых")):
                reasons.append("uninflected_doctor_surname")

    return {"passed": len(reasons) == 0, "reasons": reasons}


def evaluate_engine(mode: str, dataset: List[Dict[str, Any]]) -> Dict[str, Any]:
    engine = ClinicAIEngine(mode=mode)
    y_true_trig, y_pred_trig = [], []
    y_true_prof, y_pred_prof = [], []
    date_errors: List[int] = []
    exact_dates = 0
    tol3_dates = 0
    weekday_ok = 0
    actionable_count = 0
    text_passed = 0
    text_failures: List[Dict[str, Any]] = []
    misclassified: List[Dict[str, Any]] = []

    t_start = time.perf_counter()
    for case in dataset:
        trig_info = engine.detect_clinical_trigger(case["comment"], case["services_text"])
        pred_trig = trig_info["trigger_code"]
        gold_trig = case["gold_trigger"]

        y_true_trig.append(gold_trig)
        y_pred_trig.append(pred_trig)

        if pred_trig != gold_trig:
            misclassified.append({
                "id": case["id"],
                "difficulty": case["difficulty"],
                "gold": gold_trig,
                "pred": pred_trig,
                "comment": case["comment"],
                "services": case["services_text"],
            })

        pred_prof = engine.profile_patient(
            {"gender": case["gender"], "ltv_revenue": case["ltv_revenue"]},
            pred_trig,
            case["comment"],
            case["services_text"],
        )
        y_true_prof.append(case["gold_profile"])
        y_pred_prof.append(pred_prof)

        if gold_trig != "NONE":
            actionable_count += 1
            base_d = datetime.strptime(case["visit_date"], "%Y-%m-%d").date()
            gold_target = base_d + timedelta(days=int(case["gold_offset_days"]))
            pred_target, contact_date, _ = TemporalParser.calculate_contact_schedule(
                visit_date_str=case["visit_date"],
                default_interval_days=trig_info["default_interval"] or 180,
                lead_days=trig_info["lead_days"] or 7,
                note_text=case["comment"],
            )
            err_days = abs((pred_target - gold_target).days)
            date_errors.append(err_days)
            if err_days == 0:
                exact_dates += 1
            if err_days <= 3:
                tol3_dates += 1
            if contact_date.weekday() < 5 and contact_date <= pred_target:
                weekday_ok += 1

            offer_text = engine.generate_personalized_offer(
                patient_name=case["patient_name"],
                gender=case["gender"],
                profile_type=pred_prof,
                trigger_info=trig_info,
                doctor_name=case["doctor"],
            )
            admin_script = engine.generate_admin_script(
                patient_name=case["patient_name"],
                profile_type=pred_prof,
                trigger_info=trig_info,
                doctor_name=case["doctor"],
                target_date=pred_target,
                note_text=case["comment"],
                patient_id=case["id"],
            )
            is_anon = "Фамилия" in case["patient_name"]
            t_chk = _check_text_quality(offer_text, admin_script, case["doctor"], is_anon)
            if t_chk["passed"]:
                text_passed += 1
            else:
                text_failures.append({"id": case["id"], "reasons": t_chk["reasons"]})

    elapsed_ms = (time.perf_counter() - t_start) * 1000.0
    trig_metrics = _classification_metrics(y_true_trig, y_pred_trig, CLASSES)
    prof_metrics = _classification_metrics(y_true_prof, y_pred_prof, PROFILES)

    return {
        "mode": mode,
        "dataset_size": len(dataset),
        "latency_total_ms": round(elapsed_ms, 2),
        "latency_per_record_ms": round(elapsed_ms / max(1, len(dataset)), 3),
        "trigger_metrics": trig_metrics,
        "profile_metrics": {
            "accuracy": prof_metrics["accuracy"],
            "macro_f1": prof_metrics["macro_f1"],
        },
        "date_metrics": {
            "evaluated_actionable": actionable_count,
            "exact_match_pct": round(exact_dates / max(1, actionable_count) * 100, 1),
            "tolerance_3d_pct": round(tol3_dates / max(1, actionable_count) * 100, 1),
            "mae_days": round(sum(date_errors) / max(1, len(date_errors)), 2),
            "weekday_invariant_pct": round(weekday_ok / max(1, actionable_count) * 100, 1),
        },
        "text_quality_gate": {
            "evaluated_offers": actionable_count,
            "passed": text_passed,
            "pass_rate_pct": round(text_passed / max(1, actionable_count) * 100, 1),
            "failures": text_failures,
        },
        "errors_count": len(misclassified),
        "sample_errors": misclassified[:8],
    }


def main():
    if not os.path.exists(OUT_JSON):
        save_synthetic_dataset()
    with open(OUT_JSON, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    baseline = evaluate_engine("rules_v1", dataset)
    hybrid = evaluate_engine("hybrid", dataset)

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "dataset_size": len(dataset),
        "baseline_rules_v1": baseline,
        "hybrid_rules_plus_pytorch": hybrid,
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("=" * 72)
    print(f" ОЦЕНКА НА СИНТЕТИЧЕСКОМ ДАТАСЕТЕ ({len(dataset)} незаученных кейсов)")
    print("=" * 72)
    for name, res in [("Baseline (rules_v1)", baseline), ("Hybrid (Rules + PyTorch NN)", hybrid)]:
        tm = res["trigger_metrics"]
        dm = res["date_metrics"]
        tg = res["text_quality_gate"]
        gf = tm["per_class"]["GINGIVA_FORMER"]
        cs = tm["per_class"]["CROWN_SCAN"]
        none_m = tm["per_class"]["NONE"]
        print(f"\n[{name}]")
        print(f"  • Trigger Accuracy: {tm['accuracy']*100:.1f}% | Macro-F1: {tm['macro_f1']*100:.1f}% | Ошибок: {res['errors_count']}/{len(dataset)}")
        print(f"  • GINGIVA_FORMER:   Precision={gf['precision']*100:.1f}% | Recall={gf['recall']*100:.1f}% | F2={gf['f2']*100:.1f}%")
        print(f"  • CROWN_SCAN:       Precision={cs['precision']*100:.1f}% | Recall={cs['recall']*100:.1f}% | F2={cs['f2']*100:.1f}%")
        print(f"  • NONE (отказы):    Precision={none_m['precision']*100:.1f}% | Recall={none_m['recall']*100:.1f}% | F1={none_m['f1']*100:.1f}%")
        print(f"  • Психотип:         Accuracy={res['profile_metrics']['accuracy']*100:.1f}% | Macro-F1={res['profile_metrics']['macro_f1']*100:.1f}%")
        print(f"  • Даты контакта:    Exact={dm['exact_match_pct']}% | ±3д={dm['tolerance_3d_pct']}% | MAE={dm['mae_days']} дн.")
        print(f"  • Качество текста:  {tg['passed']}/{tg['evaluated_offers']} ({tg['pass_rate_pct']}%)")
        print(f"  • Скорость CPU:     {res['latency_per_record_ms']} мс/запись ({res['latency_total_ms']} мс всего)")
    print("\n[+] Отчет сохранен в:", REPORT_PATH)


if __name__ == "__main__":
    main()
