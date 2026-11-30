const BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: {
      ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || data.message || detail;
    } catch {
      try { detail = await res.text() || detail; } catch {}
    }
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }

  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) return res.json();
  return res;
}

export const api = {
  health: () => request('/api/health'),
  settings: () => request('/api/settings'),

  listDatasets: () => request('/api/datasets'),
  getDataset: (id) => request(`/api/datasets/${id}`),
  getProfile: (id) => request(`/api/datasets/${id}/profile`),
  getPreview: (id, limit = 20) => request(`/api/datasets/${id}/preview?limit=${limit}`),
  uploadDataset: async (file, onProgress) => {
    // Use XHR for progress
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${BASE}/api/datasets/upload`);
      xhr.responseType = 'json';
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100));
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) resolve(xhr.response);
        else reject(new Error(xhr.response?.detail || `Upload failed (${xhr.status})`));
      };
      xhr.onerror = () => reject(new Error('Network error during upload.'));
      const fd = new FormData();
      fd.append('file', file);
      xhr.send(fd);
    });
  },
  deleteDataset: (id) => request(`/api/datasets/${id}`, { method: 'DELETE' }),

  query: (datasetId, question) => request('/api/analytics/query', {
    method: 'POST',
    body: JSON.stringify({ dataset_id: datasetId, question }),
  }),
  getHistory: (limit = 50) => request(`/api/analytics/history?limit=${limit}`),
  getHistoryItem: (id) => request(`/api/analytics/history/${id}`),
  deleteHistoryItem: (id) => request(`/api/analytics/history/${id}`, { method: 'DELETE' }),

  exportReport: async (payload) => {
    const res = await fetch(`${BASE}/api/reports/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let detail = 'Export failed';
      try { const d = await res.json(); detail = d.detail || detail; } catch {}
      throw new Error(detail);
    }
    const blob = await res.blob();
    const disposition = res.headers.get('content-disposition') || '';
    const match = disposition.match(/filename="?([^"]+)"?/);
    const filename = match ? match[1] : 'export';
    return { blob, filename };
  },
};

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
