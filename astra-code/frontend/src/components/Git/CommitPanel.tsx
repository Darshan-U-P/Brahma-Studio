import { useQuery } from '@tanstack/react-query';
import { gitApi } from '../../services/git';

export function CommitPanel() {
  const diff = useQuery({ queryKey: ['git-diff'], queryFn: gitApi.diff, refetchInterval: 3000 });
  return <div className="panel-section"><h3>Commit Intelligence</h3><div className="row"><span>Files</span><strong>{diff.data?.stats.changed_files ?? 0}</strong></div><div className="row"><span>+{diff.data?.stats.added_lines ?? 0}</span><span>-{diff.data?.stats.deleted_lines ?? 0}</span></div>{diff.data?.review.map((finding, index) => <div className="review-finding" key={index}>{finding.severity} · {finding.category}: {finding.message}</div>)}</div>;
}
