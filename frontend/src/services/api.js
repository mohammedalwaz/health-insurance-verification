const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => request('/api/health'),

  extractPolicyText: (rawText, filename) =>
    request('/api/policies/extract-text', {
      method: 'POST',
      body: JSON.stringify({ raw_text: rawText, filename }),
    }),

  extractPolicyPdfFallback: async (file) => {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${API_BASE}/api/policies/extract-pdf`, {
      method: 'POST',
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
  listTreatments: () => request('/api/treatments'),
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
    const res = await fetch(`${API_BASE}/api/reports/pdf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      throw new Error('Failed to generate PDF report');
    }
    return res.blob();
  },
};
