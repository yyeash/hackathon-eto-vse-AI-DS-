const BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api";

function getCsrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

async function request(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = { ...(options.headers || {}) };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (["POST", "PATCH", "PUT", "DELETE"].includes(method)) {
    const csrf = getCsrfToken();
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let detail = `Ошибка сервера (${res.status})`;
    try {
      const errData = await res.json();
      if (typeof errData?.detail === "string") {
        detail = errData.detail;
      } else if (Array.isArray(errData?.detail)) {
        detail = errData.detail.map((e) => e.msg || JSON.stringify(e)).join("; ");
      }
    } catch {
      // ignore non-json error
    }
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export const loginUser = (username, password) =>
  request("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });

export const getMe = () => request("/auth/me");

export const logoutUser = () => request("/auth/logout", { method: "POST" });

export const getDashboardSummary = (period = "all") =>
  request(`/dashboard/summary?period=${encodeURIComponent(period)}`);

export const getServicesCatalog = () => request("/services/catalog");

export const getPatients = ({ q = "", segment = "ALL", limit = 50, offset = 0 } = {}) => {
  const params = new URLSearchParams({ q, segment, limit: String(limit), offset: String(offset) });
  return request(`/patients?${params.toString()}`);
};

export const getPatientDetail = (patientId) =>
  request(`/patients/${encodeURIComponent(patientId)}`);

export const createPatient = (payload) =>
  request("/patients", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const getMailingAudiences = () => request("/mailings/audiences");

export const getQueue = ({ audience = "vip", status = "open", patientId = null, limit = 100 } = {}) => {
  const params = new URLSearchParams({ audience, status, limit: String(limit) });
  if (patientId) params.set("patient_id", String(patientId));
  return request(`/admin/queue?${params.toString()}`);
};

export const generateOffer = (
  patientId,
  profileType = null,
  triggerCode = null,
  variantIndex = 0
) =>
  request("/offers/generate", {
    method: "POST",
    body: JSON.stringify({
      patient_id: patientId,
      profile_type: profileType,
      trigger_code: triggerCode,
      variant_index: variantIndex,
    }),
  });

export const updateContactStatus = (taskId, patchData) =>
  request(`/contacts/${encodeURIComponent(taskId)}`, {
    method: "PATCH",
    body: JSON.stringify(patchData),
  });

export const getStaffUsers = () => request("/admin/users");

export const createStaffUser = (payload) =>
  request("/admin/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const deleteStaffUser = (username) =>
  request(`/admin/users/${encodeURIComponent(username)}`, {
    method: "DELETE",
  });

export const resetDemoData = () => request("/admin/reset-demo", { method: "POST" });
