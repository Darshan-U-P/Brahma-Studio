import { useQuery } from '@tanstack/react-query';
import { executionApi } from '../../services/execution';

export function TaskManagerPanel() {
  const tasks = useQuery({ queryKey: ['tasks'], queryFn: executionApi.tasks, refetchInterval: 2000 });
  return (
    <div className="panel-section">
      <h3>Task Manager</h3>
      {tasks.data?.map((task) => <div className="row" key={task.id}><span>{task.name}<small>{task.agent} · {task.status}</small></span><progress value={task.progress} max={1} /></div>)}
    </div>
  );
}
