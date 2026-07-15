import { useQuery } from '@tanstack/react-query';
import { gitApi } from '../../services/git';

export function HistoryView() {
  const history = useQuery({ queryKey: ['git-history'], queryFn: gitApi.history });
  return <div className="panel-section"><h3>History</h3>{history.data?.slice(0, 20).map((commit) => <div className="file-row" key={commit.hash}><strong>{commit.title}</strong><small>{commit.hash.slice(0, 7)} · {commit.author}</small></div>)}</div>;
}
