import { useQuery } from '@tanstack/react-query';
import { orchestrationApi } from '../../services/orchestration';

export function AgentTimeline({ planId }: { planId?: string }) {
  const timeline = useQuery({ queryKey: ['agent-timeline', planId], queryFn: () => orchestrationApi.timeline(planId ?? ''), enabled: Boolean(planId), refetchInterval: 2000 });
  return <div className="panel-section"><h3>Agent Timeline</h3>{timeline.data?.map((event) => <div className="timeline-row" key={event.id}>{event.event_type}<small>{event.agent ?? 'system'} · {event.message}</small></div>)}</div>;
}
