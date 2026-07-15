const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';

export type GitStatus = { current_branch?: string; dirty: boolean; staged: string[]; unstaged: string[]; untracked: string[]; ahead: number; behind: number; last_commit?: string };
export type CommitInfo = { hash: string; author: string; date: string; title: string; files: string[] };
export type GitDiff = { diff: string; stats: { changed_files: number; added_lines: number; deleted_lines: number }; review: Array<{ severity: string; category: string; message: string }> };

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) throw new Error(`Request failed: ${response.status}`);
  return response.json();
}

export const gitApi = {
  status: () => getJson<GitStatus>('/git/status'),
  history: () => getJson<CommitInfo[]>('/git/history'),
  diff: () => getJson<GitDiff>('/git/diff'),
};
