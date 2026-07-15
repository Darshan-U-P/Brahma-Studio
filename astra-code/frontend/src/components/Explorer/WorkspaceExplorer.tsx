import { useQuery } from '@tanstack/react-query';
import { workspaceApi } from '../../services/workspaces';

export function WorkspaceExplorer() {
  const workspaces = useQuery({ queryKey: ['workspaces'], queryFn: workspaceApi.list });
  const files = useQuery({ queryKey: ['workspace-files'], queryFn: workspaceApi.files });
  return (
    <div className="panel-section">
      <h3>Workspaces</h3>
      {workspaces.data?.map((workspace) => <div className="row" key={workspace.id}>{workspace.name}<span>{workspace.file_count}</span></div>)}
      <h3>Repository Tree</h3>
      {files.data?.slice(0, 80).map((file) => <div className="file-row" key={file.relative_path}>{file.relative_path}<small>{file.language}</small></div>)}
    </div>
  );
}
