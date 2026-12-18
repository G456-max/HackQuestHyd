import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  timeout: 35000,
});

export const fetchDashboard = () => api.get('/api/dashboard').then((r) => r.data);
export const fetchDeployments = () => api.get('/api/deployments').then((r) => r.data);
export const analyzeDeployment = (payload) =>
  api.post('/api/deployments/analyze', payload).then((r) => r.data);
export const compareMemoryToggle = (payload) =>
  api.post('/api/demo/memory-toggle', payload).then((r) => r.data);
export const updateDeploymentOutcome = (id, payload) =>
  api.post(`/api/deployments/${id}/outcome`, payload).then((r) => r.data);

export const fetchIncidents = () => api.get('/api/incidents').then((r) => r.data);
export const fetchIncidentDetail = (id) => api.get(`/api/incidents/${id}`).then((r) => r.data);
export const simulateIncident = (payload) =>
  api.post('/api/incidents/simulate', payload).then((r) => r.data);
export const resolveIncident = (id, payload) =>
  api.post(`/api/incidents/${id}/resolve`, payload).then((r) => r.data);

export const recallMemory = (q, service) =>
  api.get('/api/memory/recall', { params: { q, service: service || undefined } }).then((r) => r.data);
export const reflectPatterns = (query) =>
  api.post('/api/memory/reflect', query ? { query } : {}).then((r) => r.data);
export const fetchMemoryStats = () => api.get('/api/memory/stats').then((r) => r.data);
export const seedHindsight = () => api.post('/api/memory/seed').then((r) => r.data);

export default api;
