import React, { useState } from "react";
import * as api from "../api_true.js";
import StaffAdminPanel from "../components/StaffAdminPanel.jsx";
import { getUserEmoji } from "../components/Layout.jsx";

export default function Settings({ user, onUserChanged, onDataReset, theme = "light", onThemeChange }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const showDemoHint = import.meta.env.VITE_DEMO_MODE === "true";

  async function handleLogin(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.loginUser(username.trim(), password);
      onUserChanged(res.user);
      setUsername("");
      setPassword("");
    } catch (err) {
      setError(err.message || "Ошибка входа");
    } finally {
      setLoading(false);
    }
  }

  async function handleLogout() {
    await api.logoutUser().catch(() => {});
    onUserChanged(null);
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="grid-2">
        <div className="card">
          <h3 className="card-title">Профиль и вход в систему</h3>

          {user ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                <span className="avatar-emoji" style={{ width: 48, height: 48, fontSize: 24 }}>
                  {getUserEmoji(user)}
                </span>
                <div>
                  <div style={{ fontSize: 16, fontWeight: 700 }}>{user.full_name}</div>
                  <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
                    {user.clinic_title || "Администратор"} • Логин: <code>{user.username}</code>
                  </div>
                </div>
              </div>

              <div style={{ display: "flex", gap: 10 }}>
                <button type="button" className="btn btn-secondary" onClick={handleLogout}>
                  Выйти из аккаунта
                </button>
              </div>
            </div>
          ) : (
            <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
              Вы сейчас не авторизованы. Введите логин и пароль справа.
            </div>
          )}
        </div>

        <div className="card">
          <h3 className="card-title">{user ? "Сменить аккаунт" : "Вход в аккаунт"}</h3>
          <form onSubmit={handleLogin} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <div>
              <label className="form-label">Логин</label>
              <input
                className="input"
                required
                placeholder="Например: admin"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
              />
            </div>
            <div>
              <label className="form-label">Пароль</label>
              <input
                className="input"
                type="password"
                required
                placeholder="••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            {error && <div style={{ color: "var(--lost-text)", fontSize: 13 }}>{error}</div>}

            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? "Входим..." : "Войти"}
            </button>

            {showDemoHint && (
              <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 4 }}>
                Тестовый вход для хакатона: <code>admin</code> / <code>admin</code> (Иванова Е.К.)
              </div>
            )}
          </form>
        </div>
      </div>

      {user?.role === "superadmin" && <StaffAdminPanel onDataReset={onDataReset} />}

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
          <div>
            <h3 className="card-title" style={{ marginBottom: 4 }}>Оформление интерфейса</h3>
            <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
              Переключение между мятно-голубой светлой и тёмно-зелёно-синей темой
            </div>
          </div>
          <div className="pill-row">
            <button
              type="button"
              className={`pill ${theme === "light" ? "active" : ""}`}
              onClick={() => onThemeChange?.("light")}
            >
              Светлая тема
            </button>
            <button
              type="button"
              className={`pill ${theme === "dark" ? "active" : ""}`}
              onClick={() => onThemeChange?.("dark")}
            >
              Тёмная тема
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
