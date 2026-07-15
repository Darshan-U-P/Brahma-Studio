import React from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { WorkspaceExplorer } from '../components/Explorer/WorkspaceExplorer';
import { GitSidebar } from '../components/Git/GitSidebar';
import { CommitPanel } from '../components/Git/CommitPanel';
import { SymbolExplorer } from '../components/Explorer/SymbolExplorer';
import { ContextInspector } from '../components/Memory/ContextInspector';
import { TaskManagerPanel } from '../components/Agents/TaskManagerPanel';
import { ActiveAgentCards } from '../components/Agents/ActiveAgentCards';
import { ExecutionLogsPanel } from '../components/Logs/ExecutionLogsPanel';
import { LiveTerminal } from '../components/Terminal/LiveTerminal';
import '../assets/styles.css';

const queryClient = new QueryClient();

function App() {
  return (
    <main className="ide-shell">
      <aside className="sidebar"><h2>Brahma Studio</h2><WorkspaceExplorer /><GitSidebar /></aside>
      <section className="editor"><div className="tab">Autonomous Orchestration</div><ActiveAgentCards /><div className="canvas"><SymbolExplorer /><div className="graph-placeholder">Planning graph and task dependency graph stream from /ws/orchestrations/:planId.</div></div></section>
      <aside className="chat"><h3>AI Context</h3><p className="status">File watcher, indexing, and task events stream over WebSockets.</p><TaskManagerPanel /><CommitPanel /><ContextInspector /></aside>
      <footer className="terminal"><LiveTerminal /><ExecutionLogsPanel /></footer>
    </main>
  );
}

createRoot(document.getElementById('root')!).render(
  <React.StrictMode><QueryClientProvider client={queryClient}><App /></QueryClientProvider></React.StrictMode>,
);
