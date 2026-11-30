import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as api from "../api_true.js";
import {
  IconAlertTriangle,
  IconArrowRight,
  IconCheck,
  IconCheckCircle,
  IconCrown,
  IconMail,
  IconPhoneMissed,
  IconReturnCycle,
  IconRuble,
  IconSparkle,
  IconUsers,
} from "../components/Icons.jsx";

const SEGMENT_COLORS = {
  VIP: "var(--chart-vip)",
  LOYAL: "var(--chart-loyal)",
  REGULAR: "var(--chart-regular)",
  ONE_TIME: "var(--chart-lost)",
};

const VIEW_SUBTITLES = {
  director: "Финансовая аналитика, возвращаемость и эффективность ИИ-службы",
  administrator: "Операционная сводка ресепшена: очередь обзвона и конверсия записи",
  doctor: "Клиническая непрерывность: незавершённые этапы и возврат пациентов",
};

function DonutChart({ total, segments }) {
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <svg width="144" height="144" viewBox="0 0 144 144" aria-label="Сегментация пациентов">
      <circle cx="72" cy="72" r={radius} fill="none" stroke="var(--chart-track)" strokeWidth="15" />
      {segments.map((seg) => {
        const dash = (seg.pct / 100) * circumference;
        const visibleDash = seg.pct > 0 ? Math.max(0, dash - 2.5) : 0;
        const el = (
          <circle
            key={seg.segment}
            cx="72"
            cy="72"
            r={radius}
            fill="none"
            stroke={SEGMENT_COLORS[seg.segment] || "var(--text-muted)"}
            strokeWidth="15"
            strokeDasharray={`${visibleDash} ${circumference - visibleDash}`}
            strokeDashoffset={-offset}
            transform="rotate(-90 72 72)"
          />
        );
        offset += dash;
        return el;
      })}
      <text x="72" y="68" textAnchor="middle" fontSize="20" fontWeight="700" fill="var(--text-main)">
        {total.toLocaleString("ru-RU")}
      </text>
      <text x="72" y="86" textAnchor="middle" fontSize="11" fill="var(--text-muted)">
        всего
      </text>
    </svg>
  );
}

function RevenueChart({ points }) {
  if (!points || points.length === 0) {
    return <div style={{ color: "var(--text-muted)", fontSize: 13 }}>Нет данных по месяцам</div>;
  }
  const width = 520;
  const height = 160;
  const padX = 24;
  const padY = 20;
  const maxVal = Math.max(...points.map((p) => p.revenue), 1);

  const coords = points.map((p, i) => {
    const x = padX + (i * (width - padX * 2)) / Math.max(points.length - 1, 1);
    const y = height - padY - ((p.revenue / maxVal) * (height - padY * 2));
    return { ...p, x, y };
  });

  const pathD = coords.map((c, idx) => `${idx === 0 ? "M" : "L"} ${c.x} ${c.y}`).join(" ");
  const areaD = `${pathD} L ${coords[coords.length - 1].x} ${height - padY} L ${coords[0].x} ${height - padY} Z`;

  return (
    <svg viewBox={`0 0 ${width} ${height + 24}`} style={{ width: "100%", height: "auto" }}>
      <path d={areaD} fill="var(--chart-area)" />
      <path d={pathD} fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
      {coords.map((c) => (
        <g key={c.month}>
          <circle cx={c.x} cy={c.y} r="4" fill="var(--bg-card)" stroke="var(--accent)" strokeWidth="2" />
          <text x={c.x} y={height + 14} textAnchor="middle" fontSize="10" fill="var(--text-muted)">
            {c.month.slice(5)}
          </text>
        </g>
      ))}
    </svg>
  );
}

function AiEfficiencyCard({ ai }) {
  return (
    <div className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <h3 className="card-title" style={{ marginBottom: 0 }}>Эффективность ИИ-службы</h3>
        <span className="badge badge-loyal">CR: {ai.conversion_pct}%</span>
      </div>

      <div style={{ marginTop: 12, display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10, fontSize: 13 }}>
        <div style={{ padding: 10, borderRadius: 10, background: "var(--bg-subtle)" }}>
          <div style={{ color: "var(--text-muted)", fontSize: 12 }}>Записано (booked)</div>
          <strong style={{ fontSize: 18 }}>{ai.booked_count}</strong>
        </div>
        <div style={{ padding: 10, borderRadius: 10, background: "var(--bg-subtle)" }}>
          <div style={{ color: "var(--text-muted)", fontSize: 12 }}>Обработано всего</div>
          <strong style={{ fontSize: 18 }}>{ai.processed_count}</strong>
        </div>
        <div style={{ padding: 10, borderRadius: 10, background: "var(--bg-subtle)" }}>
          <div style={{ color: "var(--text-muted)", fontSize: 12 }}>Недозвоны (в работе)</div>
          <strong style={{ fontSize: 18 }}>{ai.no_answer_count}</strong>
        </div>
        <div style={{ padding: 10, borderRadius: 10, background: "var(--bg-subtle)" }}>
          <div style={{ color: "var(--text-muted)", fontSize: 12 }}>Отказы (особый подход)</div>
          <strong style={{ fontSize: 18 }}>{ai.declined_count}</strong>
        </div>
      </div>

      <div style={{ marginTop: 10, fontSize: 12, color: "var(--text-muted)" }}>
        Прокси-метрика в реальном времени (booked / обработано). В проде проверяется стратифицированным A/B holdout (H₀ vs H₁).
      </div>
    </div>
  );
}

export default function Home({ user, refreshKey }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  function loadSummary() {
    setLoading(true);
    setError("");
    api
      .getDashboardSummary("all")
      .then((res) => setData(res))
      .catch((err) => setError(err.message || "Не удалось загрузить статистику"))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    if (!user) return;
    loadSummary();
  }, [user, refreshKey]);

  if (!user) {
    return (
      <div className="card">
        <h2 className="card-title">Добро пожаловать в клинику «Ильфа»</h2>
        <p style={{ color: "var(--text-secondary)", fontSize: 14 }}>
          Для просмотра статистики и работы с базой войдите в систему на вкладке «Настройки».
        </p>
        <button type="button" className="btn btn-primary" onClick={() => navigate("/settings")}>
          Перейти ко входу
          <IconArrowRight size={15} />
        </button>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="kpi-grid">
        <div className="skeleton" />
        <div className="skeleton" />
        <div className="skeleton" />
        <div className="skeleton" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="card">
        <div style={{ color: "var(--lost-text)", marginBottom: 10 }}>{error}</div>
        <button type="button" className="btn btn-secondary" onClick={loadSummary}>
          Повторить
        </button>
      </div>
    );
  }

  const {
    dashboard_view: view = "director",
    kpis,
    segments,
    top_services,
    monthly_revenue,
    ai_efficiency,
    clinical_triggers = [],
    action_card,
  } = data;

  const maxTriggerCount = Math.max(...clinical_triggers.map((t) => t.count), 1);

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 24 }}>Добро пожаловать, {user.full_name}!</h1>
          <div style={{ fontSize: 13, color: "var(--text-muted)", marginTop: 4 }}>
            {VIEW_SUBTITLES[view] || VIEW_SUBTITLES.director}
          </div>
        </div>
        <span className="badge badge-neutral">{user.clinic_title || "Администратор"}</span>
      </div>

      {view === "director" && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-icon-box"><IconUsers size={19} /></div>
            <div className="kpi-value">{kpis.total_patients.toLocaleString("ru-RU")}</div>
            <div className="kpi-label">Пациенты в базе</div>
            <div className="kpi-sub">Одноразовых: {kpis.lost_patients_count}</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box vip"><IconCrown size={19} /></div>
            <div className="kpi-value">{kpis.vip_count.toLocaleString("ru-RU")}</div>
            <div className="kpi-label">VIP-клиентов</div>
            <div className="kpi-sub">Основной вклад в выручку</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box"><IconRuble size={19} /></div>
            <div className="kpi-value">{(kpis.total_revenue / 1_000_000).toFixed(1)} млн ₽</div>
            <div className="kpi-label">Общая выручка</div>
            <div className="kpi-sub">{Number(kpis.total_revenue).toLocaleString("ru-RU")} ₽</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box"><IconReturnCycle size={19} /></div>
            <div className="kpi-value">{kpis.return_rate_pct}%</div>
            <div className="kpi-label">Возвращаемость</div>
            <div className="kpi-sub">ИИ-CR: {ai_efficiency.conversion_pct}% ({ai_efficiency.booked_count} зап.)</div>
          </div>
        </div>
      )}

      {view === "administrator" && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-icon-box"><IconMail size={19} /></div>
            <div className="kpi-value">{kpis.open_tasks_count.toLocaleString("ru-RU")}</div>
            <div className="kpi-label">Открытые задачи</div>
            <div className="kpi-sub">База клиентов: {kpis.total_patients}</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box"><IconCheckCircle size={19} /></div>
            <div className="kpi-value">{ai_efficiency.conversion_pct}%</div>
            <div className="kpi-label">Эффективность ИИ (CR)</div>
            <div className="kpi-sub">Записано: {kpis.booked_count}</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box"><IconPhoneMissed size={19} /></div>
            <div className="kpi-value">{kpis.no_answer_count}</div>
            <div className="kpi-label">Недозвоны (повтор)</div>
            <div className="kpi-sub">Остаются в очереди</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box vip"><IconAlertTriangle size={19} /></div>
            <div className="kpi-value">{kpis.declined_special_approach_count}</div>
            <div className="kpi-label">Отказы (особый подход)</div>
            <div className="kpi-sub">Нужен мягкий контакт</div>
          </div>
        </div>
      )}

      {view === "doctor" && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-icon-box vip"><IconAlertTriangle size={19} /></div>
            <div className="kpi-value">{kpis.unfinished_stages_count}</div>
            <div className="kpi-label">Незавершённые этапы</div>
            <div className="kpi-sub">Формирователи и коронки</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box"><IconCheckCircle size={19} /></div>
            <div className="kpi-value">{kpis.booked_count}</div>
            <div className="kpi-label">Записано на визит</div>
            <div className="kpi-sub">Конверсия ИИ: {ai_efficiency.conversion_pct}%</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box"><IconReturnCycle size={19} /></div>
            <div className="kpi-value">{kpis.return_rate_pct}%</div>
            <div className="kpi-label">Возвращаемость</div>
            <div className="kpi-sub">Повторные визиты в клинике</div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon-box"><IconUsers size={19} /></div>
            <div className="kpi-value">{kpis.total_patients.toLocaleString("ru-RU")}</div>
            <div className="kpi-label">Пациенты в базе</div>
            <div className="kpi-sub">Отказы: {kpis.declined_special_approach_count}</div>
          </div>
        </div>
      )}

      <div className="grid-2">
        {view === "doctor" ? (
          <div className="card">
            <h3 className="card-title">Контроль клинических этапов (очередь ИИ)</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {clinical_triggers.map((tr) => (
                <div key={tr.code}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, marginBottom: 4 }}>
                    <span>{tr.label}</span>
                    <strong>{tr.count}</strong>
                  </div>
                  <div style={{ height: 8, background: "var(--bg-subtle)", borderRadius: 999, overflow: "hidden" }}>
                    <div
                      style={{
                        height: "100%",
                        width: `${Math.min(100, (tr.count / maxTriggerCount) * 100)}%`,
                        background: "var(--accent)",
                        borderRadius: 999,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <h3 className="card-title" style={{ marginBottom: 0 }}>Сегментация пациентов</h3>
              {kpis.declined_special_approach_count > 0 && (
                <button
                  type="button"
                  className="badge badge-one_time"
                  style={{ border: "none", cursor: "pointer" }}
                  onClick={() => navigate("/mailings?tab=declined")}
                >
                  Отказы (особый подход): {kpis.declined_special_approach_count}
                  <IconArrowRight size={12} />
                </button>
              )}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 24, marginTop: 14, flexWrap: "wrap" }}>
              <DonutChart total={kpis.total_patients} segments={segments} />
              <div style={{ display: "flex", flexDirection: "column", gap: 10, flex: 1 }}>
                {segments.map((seg) => (
                  <div key={seg.segment} style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                      <span
                        style={{
                          width: 10,
                          height: 10,
                          borderRadius: "50%",
                          background: SEGMENT_COLORS[seg.segment] || "var(--text-muted)",
                        }}
                      />
                      {seg.segment === "VIP" && <IconCrown size={13} />}
                      {seg.label} ({seg.count})
                    </span>
                    <strong>{seg.pct}%</strong>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {view === "director" ? (
          <div className="card">
            <h3 className="card-title">Топ-5 направлений услуг</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {top_services.map((srv) => (
                <div key={srv.category}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, marginBottom: 4 }}>
                    <span>{srv.category}</span>
                    <strong>{srv.pct}%</strong>
                  </div>
                  <div style={{ height: 8, background: "var(--bg-subtle)", borderRadius: 999, overflow: "hidden" }}>
                    <div
                      style={{
                        height: "100%",
                        width: `${Math.min(100, srv.pct * 2)}%`,
                        background: "var(--accent)",
                        borderRadius: 999,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <AiEfficiencyCard ai={ai_efficiency} />
        )}
      </div>

      <div className="grid-home-bottom">
        {view === "director" ? (
          <div className="card">
            <h3 className="card-title">Динамика выручки по месяцам</h3>
            <RevenueChart points={monthly_revenue} />
          </div>
        ) : (
          <div className="card">
            <h3 className="card-title">Топ-5 направлений услуг</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {top_services.map((srv) => (
                <div key={srv.category}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, marginBottom: 4 }}>
                    <span>{srv.category}</span>
                    <strong>{srv.pct}%</strong>
                  </div>
                  <div style={{ height: 8, background: "var(--bg-subtle)", borderRadius: 999, overflow: "hidden" }}>
                    <div
                      style={{
                        height: "100%",
                        width: `${Math.min(100, srv.pct * 2)}%`,
                        background: "var(--accent)",
                        borderRadius: 999,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="action-card">
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
              <span className="badge badge-vip">
                {action_card.state === "empty" ? (
                  <>
                    <IconCheck size={13} /> Всё выполнено
                  </>
                ) : (
                  <>
                    <IconSparkle size={13} /> Важная задача
                  </>
                )}
              </span>
              {action_card.total_open_count > 0 && (
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  Всего открытых: {action_card.total_open_count}
                </span>
              )}
            </div>
            <h3 className="action-card-title">{action_card.title}</h3>
            <p className="action-card-sub">{action_card.subtitle}</p>
          </div>

          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
            {action_card.state !== "empty" ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => navigate(`/mailings?audience=${encodeURIComponent(action_card.filter_key)}`)}
              >
                Посмотреть
                <IconArrowRight size={15} />
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate("/mailings?tab=declined")}
              >
                Отказы и история
              </button>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
