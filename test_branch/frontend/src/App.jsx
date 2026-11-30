import React, { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import * as api from "./api_true.js";
import Layout from "./components/Layout.jsx";
import NewClientModal from "./components/NewClientModal.jsx";
import Home from "./pages/Home.jsx";
import Clients from "./pages/Clients.jsx";
import Mailings from "./pages/Mailings.jsx";
import Settings from "./pages/Settings.jsx";

export default function App() {
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [newClientOpen, setNewClientOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [theme, setTheme] = useState(
    () => localStorage.getItem("ilfa_crm_theme") || localStorage.getItem("ilfa_design_lab_theme") || "light"
  );

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("ilfa_crm_theme", theme);
  }, [theme]);

  useEffect(() => {
    api
      .getMe()
      .then((u) => setUser(u))
      .catch(() => setUser(null))
      .finally(() => setCheckingAuth(false));
  }, []);

  if (checkingAuth) {
    return (
      <div style={{ padding: 40, textAlign: "center", color: "var(--text-muted)" }}>
        Загрузка клиники «Ильфа»...
      </div>
    );
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout user={user} onOpenNewClient={() => setNewClientOpen(true)} />}>
          <Route path="/" element={<Home user={user} refreshKey={refreshKey} />} />
          <Route
            path="/clients"
            element={
              <Clients
                user={user}
                refreshKey={refreshKey}
                onOpenNewClient={() => setNewClientOpen(true)}
              />
            }
          />
          <Route
            path="/mailings"
            element={
              <Mailings
                user={user}
                onTaskUpdated={() => setRefreshKey((k) => k + 1)}
              />
            }
          />
          <Route
            path="/settings"
            element={
              <Settings
                user={user}
                onUserChanged={setUser}
                onDataReset={() => setRefreshKey((k) => k + 1)}
                theme={theme}
                onThemeChange={setTheme}
              />
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>

      <NewClientModal
        open={newClientOpen}
        onClose={() => setNewClientOpen(false)}
        onCreated={() => setRefreshKey((k) => k + 1)}
      />
    </BrowserRouter>
  );
}
