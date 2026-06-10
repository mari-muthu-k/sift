declare global {
  interface Window {
    __APP_CONFIG__?: { apiUrl: string };
  }
}

function getApiBase(): string {
  return window.__APP_CONFIG__?.apiUrl ?? 'http://localhost:8000/api/v1';
}

export class ApiError extends Error {
  constructor(public status: number, text: string) {
    super(`${status} ${text}`);
  }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${getApiBase()}${path}`, init);
  if (!res.ok) throw new ApiError(res.status, res.statusText);
  return res.json() as Promise<T>;
}

export { req };