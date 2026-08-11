/**
 * REST API client for file operations and project management.
 * All endpoints are relative — Vite proxy handles routing to the backend.
 */

const BASE = '/api';

async function request(path, options = {}) {
  const url = `${BASE}${path}`;
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.text().catch(() => res.statusText);
    throw new Error(`API ${res.status}: ${err}`);
  }
  return res.json();
}

function safeEncodePath(filePath) {
  return filePath.split('/').map(encodeURIComponent).join('/');
}

// — Projects —
export const projects = {
  list: () => request('/projects'),
  create: (name) => request('/projects', { method: 'POST', body: JSON.stringify({ name }) }),
  delete: (id) => request(`/projects/${id}`, { method: 'DELETE' }),
};

// — Files —
export const files = {
  list: (projectId) => request(`/projects/${projectId}/files`),
  read: (projectId, filePath) => request(`/projects/${projectId}/files/${safeEncodePath(filePath)}`),
  write: (projectId, filePath, content) =>
    request(`/projects/${projectId}/files/${safeEncodePath(filePath)}`, {
      method: 'PUT',
      body: JSON.stringify({ content }),
    }),
  delete: (projectId, filePath) =>
    request(`/projects/${projectId}/files/${safeEncodePath(filePath)}`, { method: 'DELETE' }),
  rename: (projectId, oldPath, newPath) =>
    request(`/projects/${projectId}/files/${safeEncodePath(oldPath)}/rename`, {
      method: 'POST',
      body: JSON.stringify({ newPath }),
    }),
  upload: async (projectId, file) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${BASE}/projects/${projectId}/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) throw new Error(`Upload failed: ${res.statusText}`);
    return res.json();
  },
};

// — Terminal —
export const terminal = {
  run: (command, cwd) =>
    request('/terminal/run', {
      method: 'POST',
      body: JSON.stringify({ command, cwd }),
    }),
};

// — Web search —
export const search = {
  query: (q) => request('/search', { method: 'POST', body: JSON.stringify({ query: q }) }),
  readPage: (url) => request('/search/read', { method: 'POST', body: JSON.stringify({ url }) }),
};

// — Goals (Autonomous AI) —
export const goals = {
  list: () => request('/goals'),
  active: () => request('/goals/active'),
  get: (id) => request(`/goals/${id}`),
  create: (description, source = 'web') =>
    request('/goals', { method: 'POST', body: JSON.stringify({ description, source }) }),
  pause: (id) => request(`/goals/${id}/pause`, { method: 'PUT' }),
  resume: (id) => request(`/goals/${id}/resume`, { method: 'PUT' }),
  cancel: (id) => request(`/goals/${id}`, { method: 'DELETE' }),
};

export default { projects, files, terminal, search, goals };
