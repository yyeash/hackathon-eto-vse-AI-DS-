import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as api from "../api_true.js";
import PatientDrawer, { getPatientEmoji } from "../components/PatientDrawer.jsx";
import { IconArrowRight, IconCrown, IconPlus, IconSearch } from "../components/Icons.jsx";

const FILTERS = [
  { key: "ALL", label: "Все" },
  { key: "VIP", label: "VIP" },
  { key: "LOYAL", label: "Активные" },
  { key: "REGULAR", label: "Потенциальные" },
  { key: "ONE_TIME", label: "Потерянные" },
];

export default function Clients({ user, refreshKey, onOpenNewClient }) {
  const [segment, setSegment] = useState("ALL");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedPatientId, setSelectedPatientId] = useState(null);
  const navigate = useNavigate();

  function loadPatients() {
    setLoading(true);
    setError("");
    api
      .getPatients({ q: query, segment, limit: 60 })
      .then((res) => {
        setItems(res.items || []);
        setTotal(res.total || 0);
      })
      .catch((err) => setError(err.message || "Ошибка загрузки пациентов"))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    if (!user) return;
    const t = setTimeout(loadPatients, 180);
    return () => clearTimeout(t);
  }, [user, segment, query, refreshKey]);

  if (!user) {
    return (
      <div className="card">
        <p style={{ margin: "0 0 12px" }}>Войдите в систему, чтобы открыть базу клиентов.</p>
        <button type="button" className="btn btn-primary" onClick={() => navigate("/settings")}>
          Перейти ко входу
          <IconArrowRight size={15} />
        </button>
      </div>
    );
  }

  return (
    <>
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap", marginBottom: 14 }}>
          <div>
            <h2 style={{ margin: 0, fontSize: 22 }}>База клиентов ({total.toLocaleString("ru-RU")})</h2>
            <div style={{ fontSize: 13, color: "var(--text-muted)", marginTop: 2 }}>
              Нажмите на строку пациента, чтобы открыть историю лечения и рекомендации ИИ
            </div>
          </div>

          <button type="button" className="btn btn-primary" onClick={onOpenNewClient}>
            <IconPlus size={15} />
            Новый клиент
          </button>
        </div>

        <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center", marginBottom: 14 }}>
          <div style={{ position: "relative", flex: "1 1 260px", maxWidth: 320 }}>
            <span style={{ position: "absolute", left: 11, top: "50%", transform: "translateY(-50%)", color: "var(--text-muted)", display: "inline-flex" }}>
              <IconSearch size={15} />
            </span>
            <input
              className="input"
              style={{ paddingLeft: 34 }}
              placeholder="Поиск по ФИО или телефону..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>

          <div className="pill-row">
            {FILTERS.map((f) => (
              <button
                key={f.key}
                type="button"
                className={`pill ${segment === f.key ? "active" : ""}`}
                onClick={() => setSegment(f.key)}
              >
                {f.key === "VIP" && <IconCrown size={13} />}
                {f.label}
              </button>
            ))}
          </div>
        </div>

        {loading && <div className="skeleton" />}
        {error && <div style={{ color: "var(--lost-text)", fontSize: 13 }}>{error}</div>}

        {!loading && !error && items.length === 0 && (
          <div style={{ padding: 24, textAlign: "center", color: "var(--text-muted)" }}>
            По вашему запросу пациенты не найдены.
          </div>
        )}

        {!loading && !error && items.length > 0 && (() => {
          const showLtv = items.some((p) => p.ltv_revenue != null);
          return (
          <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Пациент</th>
                <th>Сегмент</th>
                <th>Последний визит</th>
                <th>Визитов</th>
                {showLtv && <th>Сумма (LTV)</th>}
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.patient_id} onClick={() => setSelectedPatientId(p.patient_id)}>
                  <td>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <span className="avatar-emoji">{getPatientEmoji(p.gender, p.rfm_segment)}</span>
                      <div>
                        <div style={{ fontWeight: 600 }}>{p.full_name}</div>
                        <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{p.phone}</div>
                      </div>
                    </div>
                  </td>
                  <td>
                    <span className={`badge badge-${p.rfm_segment.toLowerCase()}`}>
                      {p.rfm_segment === "VIP" && <IconCrown size={12} />}
                      {p.segment_label}
                    </span>
                  </td>
                  <td>{p.last_visit_date || "—"}</td>
                  <td>{p.total_visits}</td>
                  {showLtv && (
                    <td>
                      <strong>{Number(p.ltv_revenue).toLocaleString("ru-RU")} ₽</strong>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          </div>
          );
        })()}
      </div>

      <PatientDrawer patientId={selectedPatientId} onClose={() => setSelectedPatientId(null)} />
    </>
  );
}
