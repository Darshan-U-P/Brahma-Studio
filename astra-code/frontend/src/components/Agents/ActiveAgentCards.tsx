import { useQuery } from '@tanstack/react-query';
import { executionApi } from '../../services/execution';

export function ActiveAgentCards() {
  const tasks = useQuery({ queryKey: ['agent-active-tasks'], queryFn: executionApi.tasks, refetchInterval: 1500 });
  return <div className="agent-cards">{tasks.data?.filter((task) => ['queued', 'running', 'waiting'].includes(task.status)).map((task) => <div className="agent-card" key={task.id}><strong>{task.agent}</strong><span>{task.name}</span><progress value={task.progress} max={1} /></div>)}</div>;
}
