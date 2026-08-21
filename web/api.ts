export type Actor = {
  id: string;
  name: string;
  tenant: string;
  workspace: string;
  role: 'admin' | 'viewer';
};

export type Kind = 'prompt' | 'config';
export type Content = Record<string, string | number | boolean>;

export type Version = {
  number: number;
  actor: string;
  changed_at: string;
  content: Content;
  restored_from: number | null;
};

export type TraceStatus = 'ok' | 'error';

export type TraceSummary = {
  id: string;
  name: string;
  started_at: string;
  duration_ms: number;
  status: TraceStatus;
  span_count: number;
};

export type TraceDetail = Omit<TraceSummary, 'span_count'> & {
  spans: {
    id: string;
    parent_id: string | null;
    name: string;
    start_ms: number;
    duration_ms: number;
    status: TraceStatus;
    attributes: Content;
  }[];
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set('Content-Type', 'application/json');
  const response = await fetch('/api' + path, { ...init, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, typeof body?.detail === 'string'
      ? body.detail : 'The server could not process this request.');
  }
  return response.json() as Promise<T>;
}

const clockFormat = new Intl.DateTimeFormat('en-US', {
  month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
});

export function timeLabel(value: string) {
  return clockFormat.format(new Date(value));
}

export function durationLabel(value: number) {
  return value >= 1000 ? (value / 1000).toFixed(2) + ' s' : Math.round(value) + ' ms';
}
