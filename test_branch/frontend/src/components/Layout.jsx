import React, { useEffect, useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  GlyphClients,
  GlyphHome,
  GlyphMailings,
  GlyphSettings,
  IconClock,
  IconHeadset,
  IconPlus,
  IconToothLogo,
} from "./Icons.jsx";

function formatClock(now) {
  const time = now.toLocaleTimeString("ru-RU", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
  const date = now.toLocaleDateString("ru-RU", {
    weekday: "short",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
  return { time, date };
}

export function getUserEmoji(user) {
  if (!user) return "👤";
  if (user.role === "superadmin") return "🛡️";
  return user.gender === "Мужской" ? "👨‍⚕️" : "👩‍⚕️";
}

function LiveClock() {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const { time, date } = formatClock(now);

  return (
    <div className="datetime-pill" title="Текущее локальное время">
      <IconClock size={15} />
      <span className="datetime-time">{time}</span>
      <span>•</span>
      <span>{date}</span>
    </div>
  );
}

export default function Layout({ user, onOpenNewClient }) {
  return (
    <>
      <div className="wave-backdrop" aria-hidden="true">
        <div className="wave-orb wave-orb-mint" />
        <div className="wave-orb wave-orb-blue" />
        <div className="wave-orb wave-orb-cyan" />
      </div>
      <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-top">
          <div className="brand-box">
            <IconToothLogo size={34} />
            <div>
              <div className="brand-title">Ильфа</div>
              <div className="brand-sub">Стоматологические клиники</div>
            </div>
          </div>

          <nav className="nav-list" aria-label="Главное меню">
            <NavLink to="/" end title="Главная" aria-label="Главная" className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
              <GlyphHome size={21} />
              <span className="nav-label">Главная</span>
            </NavLink>
            <NavLink to="/clients" title="База клиентов" aria-label="База клиентов" className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
              <GlyphClients size={21} />
              <span className="nav-label">База клиентов</span>
            </NavLink>
            <NavLink to="/mailings" title="Рассылки" aria-label="Рассылки" className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
              <GlyphMailings size={21} />
              <span className="nav-label">Рассылки</span>
            </NavLink>
            <NavLink to="/settings" title="Настройки" aria-label="Настройки" className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
              <GlyphSettings size={21} />
              <span className="nav-label">Настройки</span>
            </NavLink>
          </nav>
        </div>

        <div className="support-card">
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <IconHeadset size={15} />
            <span>Техническая поддержка</span>
          </div>
          <div className="support-phone">8 800 123-45-67</div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <LiveClock />

          <div className="topbar-right">
            {user && (
              <button type="button" className="btn btn-primary" onClick={onOpenNewClient}>
                <IconPlus size={15} />
                Новый клиент
              </button>
            )}

            <Link to="/settings" className="user-chip">
              <span className="avatar-emoji">{getUserEmoji(user)}</span>
              <div>
                <div className="user-name">{user ? user.full_name : "Гость (Войти)"}</div>
                <div className="user-role">{user ? user.clinic_title || "Администратор" : "Не авторизован"}</div>
              </div>
            </Link>
          </div>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
    </>
  );
}
