import { isSupabaseConfigured, supabase } from "./supabase";

function resolveApiBase() {
  const configured = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/$/, "");
  if (typeof window !== "undefined") {
    const isViteDev = window.location.port === "5173" || window.location.port === "4173";
    if (!isViteDev) {
      return "";
    }
  }
  return configured || "http://localhost:8000";
}

export const API_BASE = resolveApiBase();
export const LOCAL_TOKEN_KEY = "spendsense_token";
export const LOCAL_USER_KEY = "spendsense_user";

async function getAccessToken() {
  if (isSupabaseConfigured && supabase) {
    const { data } = await supabase.auth.getSession();
    return data?.session?.access_token || null;
  }
  return localStorage.getItem(LOCAL_TOKEN_KEY);
}

async function apiRequest(path, options = {}) {
  const token = await getAccessToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error(
      `Cannot connect to backend server at ${API_BASE}. Make sure the FastAPI backend is running.`
    );
  }

  const text = await response.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = null;
  }

  if (!response.ok) {
    const detailMsg = Array.isArray(json?.detail?.details) && json.detail.details.length > 0
      ? json.detail.details[0]?.msg
      : null;
    const message =
      detailMsg ||
      json?.detail?.message ||
      (typeof json?.detail === "string" ? json.detail : null) ||
      json?.message ||
      `Request failed (${response.status})`;
    const err = new Error(message);
    err.status = response.status;
    err.payload = json;
    throw err;
  }

  return json;
}

export const api = {
  auth: {
    mode: () => apiRequest("/api/auth/mode"),
    signUp: ({ email, password, fullName }) =>
      apiRequest("/api/auth/signup", {
        method: "POST",
        body: JSON.stringify({ email, password, full_name: fullName }),
      }),
    signIn: ({ email, password }) =>
      apiRequest("/api/auth/signin", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }),
    me: () => apiRequest("/api/auth/me"),
  },
  chat: {
    send: (message, clientMessageId) =>
      apiRequest("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          message,
          client_message_id: clientMessageId,
        }),
      }),
    history: (limit = 60) => apiRequest(`/api/chat/history?limit=${limit}`),
    clear: () => apiRequest("/api/chat/history", { method: "DELETE" }),
  },
  finance: {
    balance: () => apiRequest("/api/balance"),
    categories: () => apiRequest("/api/categories"),
    transactions: (params = {}) => {
      const qs = new URLSearchParams();
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
      });
      const q = qs.toString();
      return apiRequest(`/api/transactions${q ? `?${q}` : ""}`);
    },
    createTransaction: (payload) =>
      apiRequest("/api/transactions", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    updateTransaction: (id, payload) =>
      apiRequest(`/api/transactions/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    deleteTransaction: (id) =>
      apiRequest(`/api/transactions/${id}`, { method: "DELETE" }),
    summary: (period = "month", category = "") => {
      const qs = new URLSearchParams({ period });
      if (category) qs.set("category", category);
      return apiRequest(`/api/analytics/summary?${qs.toString()}`);
    },
    insights: () => apiRequest("/api/analytics/insights"),
    budgets: () => apiRequest("/api/budgets"),
    upsertBudget: (payload) =>
      apiRequest("/api/budgets", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    deleteBudget: (id) => apiRequest(`/api/budgets/${id}`, { method: "DELETE" }),
    survival: () => apiRequest("/api/survival"),
    calculateSurvival: (payload) =>
      apiRequest("/api/survival/calculate", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    simulatePurchase: (payload) =>
      apiRequest("/api/simulate-purchase", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    savingsSuggestions: (targetAmount) =>
      apiRequest(
        `/api/savings/suggestions${targetAmount ? `?target_amount=${targetAmount}` : ""}`
      ),
    savingsGoals: () => apiRequest("/api/savings/goals"),
    createSavingsGoal: (payload) =>
      apiRequest("/api/savings/goals", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    contributeSavingsGoal: (id, amount) =>
      apiRequest(`/api/savings/goals/${id}/contribute`, {
        method: "POST",
        body: JSON.stringify({ amount }),
      }),
    deleteSavingsGoal: (id) =>
      apiRequest(`/api/savings/goals/${id}`, { method: "DELETE" }),
    notifications: () => apiRequest("/api/notifications"),
    markNotificationRead: (id) =>
      apiRequest(`/api/notifications/${id}/read`, { method: "POST" }),
  },
};
