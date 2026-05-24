const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1';

export async function fetchAlerts() {
  const r = await fetch(`${BASE_URL}/alerts`);
  return r.json();
}
