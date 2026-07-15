import { useQuery } from '@tanstack/react-query';
import { orchestrationApi } from '../../services/orchestration';

export function PlanningGraph({ planId }: { planId?: string }) {
  const plan = useQuery({ queryKey: ['plan', planId], queryFn: () => orchestrationApi.plan(planId ?? ''), enabled: Boolean(planId), refetchInterval: 2000 });
  const nodes = plan.data ? Object.values(plan.data.nodes) : [];
  return <div className="panel-section"><h3>Planning Graph</h3>{nodes.map((node) => <div className="plan-node" key={node.id}><strong>{node.title}</strong><small>{node.agent} · {node.status} · retries {node.retry_count}</small></div>)}</div>;
}
