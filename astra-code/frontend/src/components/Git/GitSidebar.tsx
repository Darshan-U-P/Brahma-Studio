import { useQuery } from '@tanstack/react-query';
import { gitApi } from '../../services/git';

export function GitSidebar() {
  const status = useQuery({ queryKey: ['git-status'], queryFn: gitApi.status, refetchInterval: 2500 });
  return <div className="panel-section"><h3>Git</h3><div className="git-pill">{status.data?.current_branch ?? 'No branch'} {status.data?.dirty ? '●' : '✓'}</div><small>Ahead {status.data?.ahead ?? 0} · Behind {status.data?.behind ?? 0}</small><h4>Changes</h4>{[...(status.data?.staged ?? []), ...(status.data?.unstaged ?? []), ...(status.data?.untracked ?? [])].map((file) => <div className="file-row" key={file}>{file}</div>)}</div>;
}
