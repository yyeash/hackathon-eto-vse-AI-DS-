import React, { memo, useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import * as api from "../api_true.js";
import {
  GlyphCategory,
  IconAlertTriangle,
  IconArrowRight,
  IconCheck,
  IconCheckCircle,
  IconCopy,
  IconCrown,
  IconPhoneMissed,
  IconSparkle,
} from "../components/Icons.jsx";

const PROFILE_LABELS = {
  young_mother: "Заботливый (семья/дети)",
  elderly: "Уважительный (старшее поколение)",
  busy_pro: "Деловой (коротко и по делу)",
  unfinished_treatment: "Поддерживающий (незавершённый этап)",
};

const PatientQueueList = memo(function PatientQueueList({ tasks, selectedTaskId, onSelect }) {
  return (
    <div className="wave-patient-list">
      {tasks.map((t, i) => (
        <button
          key={t.task_id}
          type="button"
          className={`wave-patient-item ${selectedTaskId === t.task_id ? "is-active" : ""}`}
          onClick={() => onSelect(i)}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: 2, minWidth: 0 }}>
            <span className="wave-patient-name">
              {t.rfm_segment === "VIP" && <IconCrown size={13} />}
              <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{t.patient_name}</span>
            </span>
            <span className="wave-patient-sub">
              {t.phone}
              {t.call_attempts > 0 ? ` • ${t.call_attempts} поп.` : ""}
            </span>
          </div>
        </button>
      ))}
    </div>
  );
});

export default function Mailings({ user, onTaskUpdated }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialAudience = searchParams.get("audience") || "vip";
  const initialTab = searchParams.get("tab") === "declined" ? "declined" : "open";
  const initialPatientId = searchParams.get("patientId");

  const [tab, setTab] = useState(initialTab);
  const [audience, setAudience] = useState(initialAudience);
  const [audiences, setAudiences] = useState([]);
  const [declinedCount, setDeclinedCount] = useState(0);
  const [tasks, setTasks] = useState([]);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [editableText, setEditableText] = useState("");
  const [callScript, setCallScript] = useState("");

  const [loading, setLoading] = useState(true);
  const [copied, setCopied] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [variantIdx, setVariantIdx] = useState(1);
  const [savingStatus, setSavingStatus] = useState(false);
  const [feedback, setFeedback] = useState("");
  const navigate = useNavigate();

  const loadSeqRef = useRef(0);
  const lastWheelRef = useRef(0);
  const tasksRef = useRef(tasks);
  tasksRef.current = tasks;

  const selectedTask = tasks[selectedIndex] || null;

  async function loadAll(nextAudience = audience, nextTab = tab, preserveFeedback = false) {
    const seq = ++loadSeqRef.current;
    setLoading(true);
    if (!preserveFeedback) setFeedback("");
    try {
      const [audRes, qRes] = await Promise.all([
        api.getMailingAudiences(),
        api.getQueue({
          audience: nextTab === "declined" ? "all_open" : nextAudience,
          status: nextTab,
          patientId: initialPatientId ? Number(initialPatientId) : null,
          limit: 100,
        }),
      ]);
      if (seq !== loadSeqRef.current) return;
      setAudiences(audRes.audiences || []);
      setDeclinedCount(audRes.declined_count || 0);
      const list = qRes.tasks || [];
      setTasks(list);
      setSelectedIndex(0);
      if (list.length > 0) {
        setEditableText(list[0].offer_text || "");
        setCallScript(list[0].admin_call_script || "");
      } else {
        setEditableText("");
        setCallScript("");
      }
    } catch (err) {
      if (seq !== loadSeqRef.current) return;
      setFeedback(err.message || "Ошибка загрузки очереди");
    } finally {
      if (seq === loadSeqRef.current) {
        setLoading(false);
      }
    }
  }

  useEffect(() => {
    if (!user) return;
    loadAll(audience, tab);
  }, [user, audience, tab]);

  const pickTaskAt = useCallback((idx) => {
    const list = tasksRef.current;
    const safeIdx = Math.max(0, Math.min(list.length - 1, idx));
    const t = list[safeIdx];
    if (!t) return;
    setSelectedIndex(safeIdx);
    setEditableText(t.offer_text || "");
    setCallScript(t.admin_call_script || "");
    setVariantIdx(1);
    setCopied(false);
    setFeedback("");
  }, []);

  if (!user) {
    return (
      <div className="card">
        <p style={{ margin: "0 0 12px" }}>Войдите в систему, чтобы работать с очередью рассылок.</p>
        <button type="button" className="btn btn-primary" onClick={() => navigate("/settings")}>
          Перейти ко входу
          <IconArrowRight size={15} />
        </button>
      </div>
    );
  }

  const carouselItems = [
    ...audiences.map((a) => ({ ...a, tabMode: "open" })),
    { key: "declined", label: "Отказы — особый подход", count: declinedCount, tabMode: "declined" },
  ];

  const activeCarouselIdx = Math.max(
    0,
    carouselItems.findIndex((item) =>
      tab === "declined" ? item.key === "declined" : item.tabMode === "open" && item.key === audience
    )
  );

  function activateCarouselItem(item) {
    if (!item) return;
    if (item.tabMode === "declined") {
      setTab("declined");
      setSearchParams({ tab: "declined" });
    } else {
      setTab("open");
      setAudience(item.key);
      setSearchParams({ audience: item.key });
    }
  }

  function stepCarousel(delta) {
    if (carouselItems.length === 0) return;
    const nextIdx = (activeCarouselIdx + delta + carouselItems.length) % carouselItems.length;
    activateCarouselItem(carouselItems[nextIdx]);
  }

  function handleWheelCarousel(e) {
    if (Math.abs(e.deltaY) < 12) return;
    const nowMs = Date.now();
    if (nowMs - lastWheelRef.current < 220) return;
    lastWheelRef.current = nowMs;
    stepCarousel(e.deltaY > 0 ? 1 : -1);
  }

  async function handleCopy() {
    if (!editableText) return;
    try {
      await navigator.clipboard.writeText(editableText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setFeedback("Не удалось скопировать автоматически — выделите текст вручную.");
    }
  }

  async function handleRegenerate() {
    if (!selectedTask) return;
    setRegenerating(true);
    setFeedback("");
    try {
      const res = await api.generateOffer(
        selectedTask.patient_id,
        selectedTask.profile_type,
        selectedTask.trigger_code,
        variantIdx
      );
      setEditableText(res.offer_text);
      setCallScript(res.admin_call_script);
      setVariantIdx((v) => v + 1);
      setFeedback("Вариант сообщения обновлён ИИ-помощником.");
    } catch (err) {
      setFeedback(err.message || "Ошибка генерации");
    } finally {
      setRegenerating(false);
    }
  }

  async function handleOutcome(outcome) {
    if (!selectedTask) return;
    setSavingStatus(true);
    setFeedback("");
    try {
      await api.updateContactStatus(selectedTask.task_id, { status: outcome });
      onTaskUpdated?.();
      if (outcome === "booked") {
        setFeedback("Пациент записан — задача снята из активного списка.");
      } else if (outcome === "declined") {
        setFeedback("Отмечен отказ — перенесено в «Отказы — особый подход».");
      } else {
        setFeedback("Не дозвонились — пациент оставлен в списке.");
      }
      await loadAll(audience, tab, true);
    } catch (err) {
      setFeedback(err.message || "Не удалось обновить статус");
    } finally {
      setSavingStatus(false);
    }
  }

  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 23 }}>Волна заботы и рассылки</h2>
          <div style={{ fontSize: 13, color: "var(--text-muted)", marginTop: 2 }}>
            Листайте категории слева, выбирайте пациента и фиксируйте итог звонка в двух безелях
          </div>
        </div>
      </div>

      <div className="wave-stage">
        <div className="wave-left-rail">
          <div className="wave-carousel-panel" onWheel={handleWheelCarousel}>
            <div className="wave-carousel-header">
              <span style={{ fontSize: 13, fontWeight: 700, color: "var(--text-main)" }}>Категории клиентов</span>
              <div style={{ display: "flex", gap: 6 }}>
                <button type="button" className="btn btn-secondary" style={{ padding: "4px 10px" }} onClick={() => stepCarousel(-1)} aria-label="Предыдущая категория">
                  ↑
                </button>
                <button type="button" className="btn btn-secondary" style={{ padding: "4px 10px" }} onClick={() => stepCarousel(1)} aria-label="Следующая категория">
                  ↓
                </button>
              </div>
            </div>

            <div className="wave-carousel-wheel">
              {carouselItems.map((item, idx) => {
                const dist = Math.abs(idx - activeCarouselIdx);
                const distClass =
                  dist === 0 ? "is-active" : dist === 1 ? "dist-1" : dist === 2 ? "dist-2" : "dist-far";
                return (
                  <button
                    key={item.key}
                    type="button"
                    className={`wave-carousel-item ${distClass}`}
                    onClick={() => activateCarouselItem(item)}
                  >
                    <span style={{ display: "inline-flex", alignItems: "center", gap: 9 }}>
                      <GlyphCategory categoryKey={item.key} size={22} />
                      {item.label}
                    </span>
                    <span className="wave-count-pill">{item.count}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="wave-carousel-panel">
            <div className="wave-carousel-header">
              <span style={{ fontSize: 13, fontWeight: 700, color: "var(--text-main)" }}>Очередь пациентов</span>
              <span className="wave-count-pill">{tasks.length}</span>
            </div>

            {loading ? (
              <div className="skeleton" style={{ height: 56 }} />
            ) : tasks.length === 0 ? (
              <div style={{ fontSize: 12, color: "var(--text-muted)", padding: "4px 4px" }}>
                В категории нет открытых задач
              </div>
            ) : (
              <PatientQueueList
                tasks={tasks}
                selectedTaskId={selectedTask?.task_id}
                onSelect={pickTaskAt}
              />
            )}
          </div>
        </div>

        <div className="bezel-grid">
          <div className="bezel-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <h3 className="card-title" style={{ margin: 0 }}>Пациент и ИИ-помощник</h3>
              {tasks.length > 0 && (
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ padding: "5px 10px" }}
                    disabled={selectedIndex <= 0}
                    onClick={() => pickTaskAt(selectedIndex - 1)}
                  >
                    ←
                  </button>
                  <span style={{ fontSize: 12, color: "var(--text-muted)", fontWeight: 600 }}>
                    {selectedIndex + 1} / {tasks.length}
                  </span>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ padding: "5px 10px" }}
                    disabled={selectedIndex >= tasks.length - 1}
                    onClick={() => pickTaskAt(selectedIndex + 1)}
                  >
                    →
                  </button>
                </div>
              )}
            </div>

            {loading ? (
              <div className="skeleton" />
            ) : !selectedTask ? (
              <div style={{ color: "var(--text-muted)", fontSize: 14 }}>
                В этой категории сейчас нет открытых задач.
              </div>
            ) : (
              <>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                  <div>
                    <div style={{ fontSize: 16, fontWeight: 700, display: "flex", alignItems: "center", gap: 6 }}>
                      {selectedTask.rfm_segment === "VIP" && <IconCrown size={15} />}
                      {selectedTask.patient_name}
                    </div>
                    <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                      {selectedTask.phone}
                      {selectedTask.call_attempts > 0 ? ` • попыток: ${selectedTask.call_attempts}` : ""}
                    </div>
                  </div>
                  <span className="badge badge-loyal">
                    {PROFILE_LABELS[selectedTask.profile_type] || selectedTask.profile_type}
                  </span>
                </div>

                <div style={{ padding: 14, borderRadius: 14, background: "var(--bg-subtle)", fontSize: 14, fontWeight: 500, lineHeight: 1.65, color: "var(--text-main)" }}>
                  <div style={{ fontWeight: 600, marginBottom: 4 }}>Повод для контакта:</div>
                  <div>{selectedTask.clinical_reason}</div>
                  {callScript && (
                    <div style={{ marginTop: 8 }}>
                      <strong>Подсказка:</strong> {callScript}
                    </div>
                  )}
                </div>

                <div>
                  <label className="form-label">Текст сообщения (можно подправить вручную)</label>
                  <textarea
                    className="textarea"
                    rows={5}
                    value={editableText}
                    onChange={(e) => setEditableText(e.target.value)}
                  />
                </div>

                <button type="button" className="btn btn-secondary" disabled={regenerating} onClick={handleRegenerate}>
                  <IconSparkle size={15} />
                  {regenerating ? "Генерируем..." : "Обновить вариант текста"}
                </button>
              </>
            )}
          </div>

          <div className="bezel-card">
            <h3 className="card-title" style={{ margin: 0 }}>Готовое сообщение и итог</h3>

            {!selectedTask ? (
              <div style={{ color: "var(--text-muted)", fontSize: 14 }}>Нет выбранного сообщения.</div>
            ) : (
              <>
                <div
                  style={{
                    padding: 16,
                    borderRadius: 16,
                    background: "var(--bg-subtle)",
                    border: "1px solid var(--border-soft)",
                    fontSize: 14,
                    fontWeight: 500,
                    lineHeight: 1.65,
                    color: "var(--text-main)",
                    whiteSpace: "pre-wrap",
                    flex: 1,
                  }}
                >
                  {editableText}
                </div>

                <button type="button" className="btn btn-primary" onClick={handleCopy}>
                  {copied ? (
                    <>
                      <IconCheck size={15} /> Скопировано в буфер!
                    </>
                  ) : (
                    <>
                      <IconCopy size={15} /> Скопировать сообщение
                    </>
                  )}
                </button>

                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  Вставьте текст в мессенджер на {selectedTask.phone}, затем отметьте результат:
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ justifyContent: "flex-start" }}
                    disabled={savingStatus}
                    onClick={() => handleOutcome("booked")}
                  >
                    <IconCheckCircle size={16} />
                    Позвонили — записали (снять задачу)
                  </button>
                  <button
                    type="button"
                    className="btn btn-warn"
                    style={{ justifyContent: "flex-start" }}
                    disabled={savingStatus}
                    onClick={() => handleOutcome("declined")}
                  >
                    <IconAlertTriangle size={16} />
                    Позвонили — отказался (особый подход)
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ justifyContent: "flex-start" }}
                    disabled={savingStatus}
                    onClick={() => handleOutcome("no_answer")}
                  >
                    <IconPhoneMissed size={16} />
                    Позвонили — не дозвонились (оставить в списке)
                  </button>
                </div>

                {feedback && (
                  <div style={{ padding: 10, borderRadius: 10, background: "var(--accent-soft)", color: "var(--accent-hover)", fontSize: 12 }}>
                    {feedback}
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
