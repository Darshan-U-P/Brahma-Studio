const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';

export type TaskRecord = { id: string; name: string; agent: string; workspace_id: string; status: string; progress: number; retry_count: number; errors: string[]; result?: unknown };
export type ExecutionLog = { id: string; task_id?: string; source: string; level: string; message: string; timestamp: string };
export type ToolDiff = { id: string; tool_name: string; diff: string; ok: boolean; error?: string };

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) throw new Error(`Request failed: ${response.status}`);
  return response.json();
}

export const executionApi = {
  tasks: () => getJson<TaskRecord[]>('/tasks'),
  logs: () => getJson<ExecutionLog[]>('/logs'),
  diff: (taskId: string) => getJson<ToolDiff[]>(`/diff?task_id=${encodeURIComponent(taskId)}`),
};
