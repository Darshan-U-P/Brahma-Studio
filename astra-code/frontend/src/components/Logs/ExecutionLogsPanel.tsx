import { useQuery } from '@tanstack/react-query';
import { executionApi } from '../../services/execution';

export function ExecutionLogsPanel() {
  const logs = useQuery({ queryKey: ['execution-logs'], queryFn: executionApi.logs, refetchInterval: 2000 });
  return <div className="panel-section"><h3>Execution Logs</h3>{logs.data?.slice(-50).map((log) => <div className="log-row" key={log.id}>{log.level} · {log.source}: {log.message}</div>)}</div>;
}
