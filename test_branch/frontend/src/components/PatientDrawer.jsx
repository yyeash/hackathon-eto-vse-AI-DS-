import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as api from "../api_true.js";
import { IconArrowRight, IconClose, IconCrown } from "./Icons.jsx";

export function getPatientEmoji(gender, rfm) {
  if (rfm === "VIP") return gender === "Мужской" ? "🧑‍💼" : "👩‍💼";
  return gender === "Мужской" ? "👨" : "👩";
}

export default function PatientDrawer({ patientId, onClose }) {
  const [tab, setTab] = useState("info");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    if (!patientId) return;
    setLoading(true);
    setError("");
    api
      .getPatientDetail(patientId)
      .then((res) => setData(res))
      .catch((err) => setError(err.message || "Ошибка загрузки карточки"))
      .finally(() => setLoading(false));
  }, [patientId]);

  if (!patientId) return null;

  const p = data?.patient;

  return (
    <div className="overlay" onClick={onClose}>
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: 12, color: "var(--text-muted)" }}>Карточка пациента #{patientId}</span>
          <button type="button" className="btn btn-secondary" onClick={onClose} aria-label="Закрыть карточку">
            <IconClose size={15} />
          </button>
        </div>

        {loading && <div className="skeleton" style={{ marginTop: 16 }} />}
        {error && <div style={{ marginTop: 16, color: "var(--lost-text)" }}>{error}</div>}

        {!loading && p && (
          <div style={{ marginTop: 14 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div className="avatar-emoji" style={{ width: 52, height: 52, fontSize: 26 }}>
                {getPatientEmoji(p.gender, p.rfm_segment)}
              </div>
              <div>
                <h3 style={{ margin: 0, fontSize: 18 }}>{p.full_name}</h3>
                <div style={{ fontSize: 13, color: "var(--text-muted)", marginTop: 3 }}>
                  {p.age ? `${p.age} лет • ` : ""}
                  {p.phone}
                </div>
                <div style={{ marginTop: 6 }}>
                  <span className={`badge badge-${p.rfm_segment.toLowerCase()}`}>
                    {p.rfm_segment === "VIP" && <IconCrown size={12} />}
                    {p.segment_label}
                  </span>
                </div>
              </div>
            </div>

            <div className="pill-row" style={{ marginTop: 16 }}>
              <button
                type="button"
                className={`pill ${tab === "info" ? "active" : ""}`}
                onClick={() => setTab("info")}
              >
                О пациенте
              </button>
              <button
                type="button"
                className={`pill ${tab === "visits" ? "active" : ""}`}
                onClick={() => setTab("visits")}
              >
                История ({data.visits.length})
              </button>
              <button
                type="button"
                className={`pill ${tab === "ai" ? "active" : ""}`}
                onClick={() => setTab("ai")}
              >
                Рекомендации ИИ ({data.recommendations.length})
              </button>
            </div>

            {tab === "info" && (
              <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 10, fontSize: 14 }}>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--text-muted)" }}>Пол</span>
                  <strong>{p.gender}</strong>
                </div>
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--text-muted)" }}>Всего визитов</span>
                  <strong>{p.total_visits}</strong>
                </div>
                {p.ltv_revenue != null && (
                  <div style={{ display: "flex", justifyContent: "space-between" }}>
                    <span style={{ color: "var(--text-muted)" }}>Общая сумма (LTV)</span>
                    <strong>{Number(p.ltv_revenue).toLocaleString("ru-RU")} ₽</strong>
                  </div>
                )}
                <div style={{ display: "flex", justifyContent: "space-between" }}>
                  <span style={{ color: "var(--text-muted)" }}>Последний визит</span>
                  <strong>{p.last_visit_date || "—"}</strong>
                </div>
              </div>
            )}

            {tab === "visits" && (
              <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 10 }}>
                {data.visits.length === 0 ? (
                  <div style={{ color: "var(--text-muted)", fontSize: 13 }}>Визитов пока нет.</div>
                ) : (
                  data.visits.map((v) => (
                    <div
                      key={v.visit_id}
                      style={{ padding: 12, borderRadius: 12, background: "var(--bg-subtle)", fontSize: 13 }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 600 }}>
                        <span>{v.visit_date}</span>
                        {v.total_amount != null && (
                          <span>{Number(v.total_amount).toLocaleString("ru-RU")} ₽</span>
                        )}
                      </div>
                      {v.items.map((it, i) => (
                        <div key={i} style={{ marginTop: 4, color: "var(--text-secondary)" }}>
                          • {it.service_name} {it.doctor ? `(${it.doctor})` : ""}
                        </div>
                      ))}
                      {v.comment && (
                        <div style={{ marginTop: 6, fontSize: 12, color: "var(--text-muted)" }}>
                          Заметка: {v.comment}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}

            {tab === "ai" && (
              <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 10 }}>
                {data.recommendations.length === 0 ? (
                  <div style={{ color: "var(--text-muted)", fontSize: 13 }}>
                    Персональных рекомендаций ИИ для этого пациента нет.
                  </div>
                ) : (
                  data.recommendations.map((rec) => (
                    <div
                      key={rec.task_id}
                      style={{ padding: 12, borderRadius: 12, background: "var(--accent-soft)", fontSize: 13 }}
                    >
                      <div style={{ fontWeight: 600 }}>{rec.clinical_reason}</div>
                      <p style={{ margin: "6px 0", color: "var(--text-secondary)" }}>{rec.offer_text}</p>
                      <button
                        type="button"
                        className="btn btn-primary"
                        onClick={() => {
                          onClose();
                          navigate(`/mailings?patientId=${p.patient_id}`);
                        }}
                      >
                        Открыть в Рассылках
                        <IconArrowRight size={14} />
                      </button>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
