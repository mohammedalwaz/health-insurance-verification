import { formatApiError } from './formatApiError.js';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const TOKEN_KEY = 'hv_access_token';

export function getAuthToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setAuthToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  }
}

export function clearAuthToken() {
  localStorage.removeItem(TOKEN_KEY);
}

function getAuthHeaders() {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request(path, options = {}) {
  const authHeaders = getAuthHeaders();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders,
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = formatApiError(err.detail, detail);
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => request('/api/health'),

  register: (fullName, email, password, confirmPassword) =>
    request('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({
        full_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
      }),
    }),

  login: (email, password) =>
    request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  getMe: () => request('/api/auth/me'),
  updateProfile: (fullName) =>
    request('/api/auth/profile', {
      method: 'PUT',
      body: JSON.stringify({ full_name: fullName }),
    }),

  extractPolicyText: (rawText, filename) =>
    request('/api/policies/extract-text', {
      method: 'POST',
      body: JSON.stringify({ raw_text: rawText, filename }),
    }),

  extractPolicyPdfFallback: async (file) => {
    const authHeaders = getAuthHeaders();
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${API_BASE}/api/policies/extract-pdf`, {
      method: 'POST',
      headers: authHeaders,
      body: form,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'PDF upload failed');
    }
    return res.json();
  },

  savePolicy: (policy) =>
    request('/api/policies', {
      method: 'POST',
      body: JSON.stringify(policy),
    }),

  updatePolicy: (id, policy) =>
    request(`/api/policies/${id}`, {
      method: 'PUT',
      body: JSON.stringify(policy),
    }),

  listPolicies: () => request('/api/policies'),
  policyRisks: (policy) => request('/api/policies/risks', {
    method: 'POST', body: JSON.stringify(policy),
  }),
  listTreatments: () => request('/api/treatments'),
  listExpenseCategories: () => request('/api/expense-categories'),
  getTreatmentCosts: (treatmentId) => request(`/api/treatments/${treatmentId}/costs`),

  verifyClaim: (payload) =>
    request('/api/verify', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  simulateScenarios: (payload) =>
    request('/api/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listSimulations: () => request('/api/simulations'),

  downloadPdfReport: async (payload) => {
    const authHeaders = getAuthHeaders();
    const res = await fetch(`${API_BASE}/api/reports/pdf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      throw new Error('Failed to generate PDF report');
    }
    return res.blob();
  },

  // Administrator APIs
  adminGetDashboard: () => request('/api/admin/dashboard'),
  adminListUsers: (search = '') =>
    request(`/api/admin/users${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  adminUpdateUser: (userId, payload) =>
    request(`/api/admin/users/${userId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  adminCreateTreatment: (payload) =>
    request('/api/admin/treatments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  adminUpdateTreatment: (id, payload) =>
    request(`/api/admin/treatments/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  adminDeleteTreatment: (id) =>
    request(`/api/admin/treatments/${id}`, { method: 'DELETE' }),
  adminCreateExpenseCategory: (payload) =>
    request('/api/admin/expense-categories', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  adminUpsertCost: (payload) =>
    request('/api/admin/costs', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  adminListRules: () => request('/api/admin/rules'),
  adminCreateRule: (payload) =>
    request('/api/admin/rules', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  adminUpdateRule: (id, payload) =>
    request(`/api/admin/rules/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  adminDeleteRule: (id) =>
    request(`/api/admin/rules/${id}`, { method: 'DELETE' }),

  adminListVerifications: (search = '', z3Status = 'ALL') => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (z3Status && z3Status !== 'ALL') params.set('z3_status', z3Status);
    const qs = params.toString();
    return request(`/api/admin/verifications${qs ? `?${qs}` : ''}`);
  },
  adminListPolicies: () => request('/api/admin/policies'),
  adminGetAnalytics: (days = 90) => request(`/api/admin/analytics?days=${days}`),
};
