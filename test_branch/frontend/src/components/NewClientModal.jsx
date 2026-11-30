import React, { useEffect, useState } from "react";
import * as api from "../api_true.js";
import { IconClose } from "./Icons.jsx";

export default function NewClientModal({ open, onClose, onCreated }) {
  const [fullName, setFullName] = useState("");
  const [gender, setGender] = useState("Женский");
  const [age, setAge] = useState("32");
  const [phone, setPhone] = useState("+7 (9");
  const [includeVisit, setIncludeVisit] = useState(true);
  const [visitDate, setVisitDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [serviceName, setServiceName] = useState("");
  const [doctor, setDoctor] = useState("");
  const [amount, setAmount] = useState("5500");
  const [comment, setComment] = useState("");

  const [catalog, setCatalog] = useState({ services: [], doctors: [] });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    api
      .getServicesCatalog()
      .then((res) => {
        setCatalog(res);
        if (!serviceName && res.services.length > 0) {
          setServiceName(res.services[0].service_name);
        }
        if (!doctor && res.doctors.length > 0) {
          setDoctor(res.doctors[0]);
        }
      })
      .catch(() => {});
  }, [open]);

  if (!open) return null;

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const payload = {
        full_name: fullName.trim(),
        gender,
        age: Number(age) || 30,
        phone: phone.trim(),
        first_visit: includeVisit
          ? {
              visit_date: visitDate,
              service_name: serviceName.trim() || "Прием (осмотр, консультация) врача-стоматолога первичный",
              doctor: doctor.trim() || "Дежурный врач",
              amount: Number(amount) || 0,
              comment: comment.trim(),
            }
          : null,
      };
      const res = await api.createPatient(payload);
      setFullName("");
      setComment("");
      onCreated?.(res.patient);
      onClose();
    } catch (err) {
      setError(err.message || "Не удалось сохранить клиента");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
          <h3 style={{ margin: 0 }}>Новый клиент и первый визит</h3>
          <button type="button" className="btn btn-secondary" onClick={onClose} aria-label="Закрыть окно">
            <IconClose size={15} />
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div>
            <label className="form-label">ФИО пациента *</label>
            <input
              className="input"
              required
              placeholder="Например: Морозова Анна Дмитриевна"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
          </div>

          <div className="grid-2">
            <div>
              <label className="form-label">Пол *</label>
              <select className="select" value={gender} onChange={(e) => setGender(e.target.value)}>
                <option value="Женский">Женский</option>
                <option value="Мужской">Мужской</option>
              </select>
            </div>
            <div>
              <label className="form-label">Возраст *</label>
              <input
                className="input"
                type="number"
                min={1}
                max={120}
                required
                value={age}
                onChange={(e) => setAge(e.target.value)}
              />
            </div>
          </div>

          <div>
            <label className="form-label">Телефон *</label>
            <input
              className="input"
              required
              placeholder="+7 (999) 123-45-67"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>

          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={includeVisit}
              onChange={(e) => setIncludeVisit(e.target.checked)}
            />
            Сразу оформить первый визит (обновит выручку и счётчики)
          </label>

          {includeVisit && (
            <div style={{ display: "flex", flexDirection: "column", gap: 10, padding: 12, borderRadius: 12, background: "var(--bg-subtle)" }}>
              <div className="grid-2">
                <div>
                  <label className="form-label">Дата первого визита</label>
                  <input
                    className="input"
                    type="date"
                    required
                    value={visitDate}
                    onChange={(e) => setVisitDate(e.target.value)}
                  />
                </div>
                <div>
                  <label className="form-label">Сумма визита (₽)</label>
                  <input
                    className="input"
                    type="number"
                    min={0}
                    step="100"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                  />
                </div>
              </div>

              <div>
                <label className="form-label">Тип приёма / услуга (можно выбрать из базы или ввести свою)</label>
                <input
                  className="input"
                  list="ilfa-services-list"
                  placeholder="Выберите из списка или введите свой вариант..."
                  value={serviceName}
                  onChange={(e) => setServiceName(e.target.value)}
                  required
                />
                <datalist id="ilfa-services-list">
                  {catalog.services.map((s, idx) => (
                    <option key={idx} value={s.service_name}>
                      {s.category}
                    </option>
                  ))}
                </datalist>
              </div>

              <div>
                <label className="form-label">Врач</label>
                <input
                  className="input"
                  list="ilfa-doctors-list"
                  value={doctor}
                  onChange={(e) => setDoctor(e.target.value)}
                />
                <datalist id="ilfa-doctors-list">
                  {catalog.doctors.map((d, idx) => (
                    <option key={idx} value={d} />
                  ))}
                </datalist>
              </div>

              <div>
                <label className="form-label">Комментарий врача</label>
                <textarea
                  className="textarea"
                  rows={2}
                  placeholder="Например: профгигиена через 6 месяцев"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                />
              </div>
            </div>
          )}

          {error && <div style={{ color: "var(--lost-text)", fontSize: 13 }}>{error}</div>}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 4 }}>
            <button type="button" className="btn btn-secondary" onClick={onClose}>
              Отмена
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Сохраняем..." : "Сохранить клиента"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
