import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { workspaceApi } from '../../services/workspaces';

export function ContextInspector() {
  const [query, setQuery] = useState('workspace engine');
  const results = useQuery({ queryKey: ['search', query], queryFn: () => workspaceApi.search(query), enabled: query.length > 1 });
  return (
    <div className="panel-section">
      <h3>Context Inspector</h3>
      <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Semantic, symbol, text search" />
      {results.data?.map((result) => <div className="result" key={`${result.path}-${result.line}-${result.kind}`}><strong>{result.path}</strong><small>{result.kind} · score {result.score.toFixed(2)}</small><p>{result.snippet}</p></div>)}
    </div>
  );
}
