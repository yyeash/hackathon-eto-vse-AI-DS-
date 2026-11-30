import React, { useEffect, useState } from "react";
import * as api from "../api_true.js";
import { IconPlus, IconRefresh, IconShield } from "./Icons.jsx";

const CLINIC_TITLES = [
  "Врач",
  "Администратор",
  "Руководитель",
  "Ортодонт",
  "Стоматолог",
  "Детский стоматолог",
  "Ассистент врача",
];

export default function StaffAdminPanel({ onDataReset }) {
  const [users, setUsers] = useState([]);
  const [fullName, setFullName] = useState("");
  const [clinicTitle, setClinicTitle] = useState(CLINIC_TITLES[0]);
  const [age, setAge] = useState("29");
  const [gender, setGender] = useState("Женский");
  const [createdCreds, setCreatedCreds] = useState(null);
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");

  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [deleteLogin, setDeleteLogin] = useState("");
  const [deleteError, setDeleteError] = useState("");
  const [resetting, setResetting] = useState(false);

  async function loadUsers() {
    try {
      const res = await api.getStaffUsers();
      setUsers(res.users || []);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadUsers();
  }, []);

  async function handleCreateStaff(e) {
    e.preventDefault();
    setError("");
    setCreatedCreds(null);
    setStatusMsg("");
    try {
      const res = await api.createStaffUser({
        full_name: fullName.trim(),
        clinic_title: clinicTitle,
        age: Number(age),
        gender,
      });
      setCreatedCreds(res.user);
      setFullName("");
      await loadUsers();
    } catch (err) {
      setError(err.message || "Не удалось создать сотрудника");
    }
  }

  async function handleDeleteSubmit(e) {
    e.preventDefault();
    setError("");
    setDeleteError("");
    setStatusMsg("");
    try {
      const res = await api.deleteStaffUser(deleteLogin.trim());
      setStatusMsg(`Пользователь ${res.deleted_username} удалён.`);
      setDeleteLogin("");
      setDeleteError("");
      setDeleteModalOpen(false);
      await loadUsers();
    } catch (err) {
      setDeleteError(err.message || "Не удалось удалить пользователя");
    }
  }

  async function handleResetAdminChanges() {
    if (!window.confirm("Сбросить все изменения админа (пациентов и рассылки) к исходной базе?")) {
      return;
    }
    setResetting(true);
    setError("");
    setStatusMsg("");
    try {
      const res = await api.resetDemoData();
      setStatusMsg(
        `База возвращена в исходное состояние (пациентов: ${res.restored.patients}, задач в очереди: ${res.restored.contact_queue}).`
      );
      onDataReset?.();
    } catch (err) {
      setError(err.message || "Ошибка сброса базы");
    } finally {
      setResetting(false);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
          <div>
            <h3 className="card-title" style={{ marginBottom: 4, display: "flex", alignItems: "center", gap: 8 }}>
              <IconShield size={18} />
              Панель управления персоналом (Суперадмин)
            </h3>
            <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
              Регистрация врачей и администраторов с автогенерацией логина (например, <code>ivanova.EP</code>) и пароля
            </div>
          </div>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-danger"
              onClick={() => {
                setDeleteError("");
                setDeleteModalOpen(true);
              }}
            >
              Удалить пользователя
            </button>
            {import.meta.env.VITE_DEMO_MODE === "true" && (
              <button type="button" className="btn btn-warn" disabled={resetting} onClick={handleResetAdminChanges}>
                <IconRefresh size={14} />
                {resetting ? "Сброс..." : "Отменить изменения админа"}
              </button>
            )}
          </div>
        </div>

        <form onSubmit={handleCreateStaff} className="staff-form-grid">
          <div>
            <label className="form-label">ФИО сотрудника *</label>
            <input
              className="input"
              required
              placeholder="Иванова Елена Петровна"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
          </div>

          <div>
            <label className="form-label">Статус в клинике *</label>
            <select className="select" value={clinicTitle} onChange={(e) => setClinicTitle(e.target.value)}>
              {CLINIC_TITLES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="form-label">Возраст *</label>
            <input
              className="input"
              type="number"
              min={18}
              max={90}
              required
              value={age}
              onChange={(e) => setAge(e.target.value)}
            />
          </div>

          <div>
            <label className="form-label">Пол *</label>
            <select className="select" value={gender} onChange={(e) => setGender(e.target.value)}>
              <option value="Женский">Женский</option>
              <option value="Мужской">Мужской</option>
            </select>
          </div>

          <button type="submit" className="btn btn-primary">
            <IconPlus size={14} />
            Зарегистрировать
          </button>
        </form>

        {createdCreds && (
          <div style={{ marginTop: 14, padding: 14, borderRadius: 12, background: "var(--active-bg)", color: "var(--active-text)", fontSize: 13 }}>
            <strong>Сотрудник зарегистрирован! Сохраните данные для входа (пароль показывается 1 раз):</strong>
            <div style={{ marginTop: 6 }}>
              Логин: <code>{createdCreds.username}</code> • Пароль: <code>{createdCreds.generated_password}</code> • Должность:{" "}
              {createdCreds.clinic_title}
            </div>
          </div>
        )}

        {statusMsg && (
          <div style={{ marginTop: 12, padding: 10, borderRadius: 10, background: "var(--accent-soft)", color: "var(--accent-hover)", fontSize: 13 }}>
            {statusMsg}
          </div>
        )}
        {error && <div style={{ marginTop: 12, color: "var(--lost-text)", fontSize: 13 }}>{error}</div>}
      </div>

      <div className="card">
        <h3 className="card-title">Список сотрудников в системе ({users.length})</h3>
        <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Логин</th>
              <th>ФИО</th>
              <th>Статус в клинике</th>
              <th>Роль</th>
              <th>Возраст</th>
              <th>Пол</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.username}>
                <td>
                  <code>{u.username}</code>
                </td>
                <td>{u.full_name}</td>
                <td>{u.clinic_title || "Администратор"}</td>
                <td>
                  <span className="badge badge-neutral">{u.role}</span>
                </td>
                <td>{u.age ?? "—"}</td>
                <td>{u.gender ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </div>

      {deleteModalOpen && (
        <div
          className="modal-backdrop"
          onClick={() => {
            setDeleteError("");
            setDeleteModalOpen(false);
          }}
        >
          <div className="modal-card" style={{ width: 400 }} onClick={(e) => e.stopPropagation()}>
            <h3 style={{ marginTop: 0 }}>Удалить пользователя</h3>
            <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
              Введите точный логин сотрудника (например, <code>ivanova.EP</code>):
            </p>
            <form onSubmit={handleDeleteSubmit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <input
                className="input"
                required
                placeholder="Логин пользователя"
                value={deleteLogin}
                onChange={(e) => setDeleteLogin(e.target.value)}
              />
              {deleteError && (
                <div style={{ color: "var(--lost-text)", fontSize: 13 }}>{deleteError}</div>
              )}
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => {
                    setDeleteError("");
                    setDeleteModalOpen(false);
                  }}
                >
                  Отмена
                </button>
                <button type="submit" className="btn btn-danger">
                  Удалить
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
