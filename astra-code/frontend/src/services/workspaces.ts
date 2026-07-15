export type Workspace = {
  id: string;
  name: string;
  location: string;
  language?: string;
  framework?: string;
  last_indexed_at?: string;
  file_count: number;
  dependency_count: number;
  favorite: boolean;
  open: boolean;
};

export type SymbolRecord = {
  id: string;
  name: string;
  kind: string;
  language: string;
  file_path: string;
  line: number;
  signature?: string;
};

export type SearchResult = {
  path: string;
  score: number;
  kind: string;
  snippet: string;
  line: number;
  symbol?: string;
};

const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) throw new Error(`Request failed: ${response.status}`);
  return response.json();
}

export const workspaceApi = {
  list: () => getJson<Workspace[]>('/workspaces'),
  files: () => getJson<Array<{ relative_path: string; language: string; size: number }>>('/workspace/files'),
  symbols: (query = '') => getJson<SymbolRecord[]>(`/symbols?query=${encodeURIComponent(query)}`),
  search: (query: string, type = 'hybrid') => getJson<SearchResult[]>(`/search?query=${encodeURIComponent(query)}&type=${encodeURIComponent(type)}`),
  dependencies: () => getJson<{ edges: unknown[]; cycles: string[][] }>('/dependencies'),
  status: () => getJson<Record<string, unknown>>('/workspace/status'),
};
