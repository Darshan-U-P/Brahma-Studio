const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';

export type PlanNode = { id: string; title: string; agent: string; status: string; dependencies: string[]; retry_count: number };
export type ExecutionPlan = { id: string; goal: string; status: string; nodes: Record<string, PlanNode>; summary?: string };
export type TimelineEvent = { id: string; event_type: string; agent?: string; message: string; timestamp: string };

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) throw new Error(`Request failed: ${response.status}`);
  return response.json();
}

export const orchestrationApi = {
  plan: (planId: string) => getJson<ExecutionPlan>(`/orchestrations/${planId}`),
  timeline: (planId: string) => getJson<TimelineEvent[]>(`/orchestrations/${planId}/timeline`),
};
