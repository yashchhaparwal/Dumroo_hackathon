import type { Concept, CountQuery, CountResult, Kind, Report } from './types.ts';

async function request<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error('Cannot reach the platform. Check that “python -m clinical serve” is still running.');
  }
  const data = await response.json().catch(() => null);
  if (response.ok) return data as T;
  throw new Error(typeof data?.detail === 'string' ? data.detail : 'The platform could not read this question.');
}

export const countPatients = (query: CountQuery) => request<CountResult>('count', query);
export const getReport = () => request<Report>('report');
export const searchConcepts = (kind: Kind, search: string) =>
  request<Concept[]>(`concepts?${new URLSearchParams({ kind, search })}`);
