import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { workspaceApi } from '../../services/workspaces';

export function SymbolExplorer() {
  const [query, setQuery] = useState('');
  const symbols = useQuery({ queryKey: ['symbols', query], queryFn: () => workspaceApi.symbols(query) });
  return (
    <div className="panel-section">
      <h3>Symbols</h3>
      <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Find class, function, import..." />
      {symbols.data?.slice(0, 100).map((symbol) => <div className="file-row" key={symbol.id}>{symbol.name}<small>{symbol.kind} · {symbol.file_path}:{symbol.line}</small></div>)}
    </div>
  );
}
