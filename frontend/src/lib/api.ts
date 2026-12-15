const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, '') || 'http://127.0.0.1:8000/api';

const ACCESS_KEY = 'pos_access_token';
const REFRESH_KEY = 'pos_refresh_token';
const SUCURSAL_KEY = 'pos_sucursal_id';

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(message: string, status: number, data: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export function getAccessToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(REFRESH_KEY);
}

export function setTokens(access: string, refresh: string) {
  if (typeof window === 'undefined') return;
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens() {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export function getSucursalId(): number | null {
  if (typeof window === 'undefined') return null;
  const raw = localStorage.getItem(SUCURSAL_KEY);
  if (!raw) return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}

export function setSucursalId(id: number | null) {
  if (typeof window === 'undefined') return;
  if (id) {
    localStorage.setItem(SUCURSAL_KEY, String(id));
  } else {
    localStorage.removeItem(SUCURSAL_KEY);
  }
}

function extractErrorMessage(data: unknown, fallback: string): string {
  if (!data) return fallback;
  if (typeof data === 'string') return data;
  if (typeof data === 'object') {
    const obj = data as Record<string, unknown>;
    if (typeof obj.detail === 'string') return obj.detail;
    for (const [key, val] of Object.entries(obj)) {
      if (Array.isArray(val) && val.length > 0) {
        return key === 'non_field_errors' ? String(val[0]) : `${key}: ${String(val[0])}`;
      }
      if (typeof val === 'string') return `${key}: ${val}`;
    }
  }
  return fallback;
}

let refreshInFlight: Promise<string | null> | null = null;

async function intentarRefreshToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;
  const refresh = getRefreshToken();
  if (!refresh) return null;

  refreshInFlight = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh }),
      });
      if (!res.ok) {
        clearTokens();
        return null;
      }
      const data = (await res.json()) as { access: string; refresh?: string };
      setTokens(data.access, data.refresh || refresh);
      return data.access;
    } catch {
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth, headers, ...rest } = options;
  const url = path.startsWith('http') ? path : `${API_BASE}${path.startsWith('/') ? '' : '/'}${path}`;

  const buildHeaders = (token: string | null): HeadersInit => {
    const h: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(headers as Record<string, string>),
    };
    if (!skipAuth && token) {
      h['Authorization'] = `Bearer ${token}`;
    }
    const sucursalId = getSucursalId();
    if (sucursalId && !h['X-Sucursal-ID']) {
      h['X-Sucursal-ID'] = String(sucursalId);
    }
    return h;
  };

  let res = await fetch(url, {
    ...rest,
    headers: buildHeaders(getAccessToken()),
  });

  if (res.status === 401 && !skipAuth && getRefreshToken()) {
    const newToken = await intentarRefreshToken();
    if (newToken) {
      res = await fetch(url, {
        ...rest,
        headers: buildHeaders(newToken),
      });
    }
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const contentType = res.headers.get('content-type') || '';
  const body = contentType.includes('application/json') ? await res.json() : await res.text();

  if (!res.ok) {
    throw new ApiError(extractErrorMessage(body, `Error HTTP ${res.status}`), res.status, body);
  }

  return body as T;
}

export async function abrirTicketPdf(ventaId: number, ancho: 58 | 80 = 80): Promise<void> {
  const token = getAccessToken();
  const sucursalId = getSucursalId();
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (sucursalId) headers['X-Sucursal-ID'] = String(sucursalId);

  const res = await fetch(`${API_BASE}/ventas/${ventaId}/ticket-pdf/?ancho=${ancho}`, {
    headers,
  });
  if (!res.ok) {
    throw new Error('No se pudo generar el PDF del ticket.');
  }
  const blob = await res.blob();
  const blobUrl = URL.createObjectURL(blob);
  window.open(blobUrl, '_blank', 'noopener,noreferrer');
  setTimeout(() => URL.revokeObjectURL(blobUrl), 60_000);
}

export function formatMoney(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  if (!Number.isFinite(num)) return '$0.00';
  return new Intl.NumberFormat('es-MX', {
    style: 'currency',
    currency: 'MXN',
  }).format(num);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat('es-MX', {
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(d);
}
