import { useQuery } from '@tanstack/react-query';
import { executionApi } from '../../services/execution';

export function DiffViewer({ taskId }: { taskId?: string }) {
  const diffs = useQuery({ queryKey: ['diffs', taskId], queryFn: () => executionApi.diff(taskId ?? ''), enabled: Boolean(taskId) });
  return <div className="panel-section"><h3>Diff Preview</h3>{diffs.data?.map((diff) => <pre className="diff" key={diff.id}>{diff.diff}</pre>)}</div>;
}
