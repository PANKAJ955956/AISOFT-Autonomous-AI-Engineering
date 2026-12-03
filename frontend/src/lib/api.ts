import type {
  AgentDefinition,
  AgentExecution,
  ApprovalItem,
  ArtifactItem,
  Checkpoint,
  DashboardMetrics,
  PlatformSettings,
  Project,
  PullRequestItem,
  SecurityFindingItem,
  TaskItem,
  TestResultItem,
  User,
  Workflow,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("aisoft_token");
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) localStorage.setItem("aisoft_token", token);
  else localStorage.removeItem("aisoft_token");
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const errText = await res.text();
    let message = `Request failed (${res.status})`;
    try {
      const parsed = JSON.parse(errText);
      message = parsed.detail || message;
    } catch {
      if (errText) message = errText;
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => apiFetch<Record<string, unknown>>("/health"),
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    organization_name: string;
  }) => apiFetch<{ access_token: string; user: User }>("/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload: { email: string; password: string }) =>
    apiFetch<{ access_token: string; user: User }>("/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  me: () => apiFetch<User>("/auth/me"),

  dashboardMetrics: () => apiFetch<DashboardMetrics>("/metrics/dashboard"),

  listProjects: () => apiFetch<Project[]>("/projects"),
  getProject: (id: string) => apiFetch<Project>(`/projects/${id}`),
  createProject: (payload: {
    name: string;
    description: string;
    requirements_text: string;
    target_repo?: string;
    config_json?: Record<string, unknown>;
  }) => apiFetch<Project>("/projects", { method: "POST", body: JSON.stringify(payload) }),

  listWorkflows: (projectId?: string) =>
    apiFetch<Workflow[]>(projectId ? `/workflows?project_id=${projectId}` : "/workflows"),
  startWorkflow: (payload: {
    project_id: string;
    max_retries?: number;
    budget_limit_usd?: number;
    auto_approve_clarifications?: boolean;
  }) => apiFetch<Workflow>("/workflows", { method: "POST", body: JSON.stringify(payload) }),
  listCheckpoints: (workflowId: string) => apiFetch<Checkpoint[]>(`/workflows/${workflowId}/checkpoints`),

  listAgents: () => apiFetch<AgentDefinition[]>("/agents"),
  listAgentExecutions: (workflowId?: string) =>
    apiFetch<AgentExecution[]>(workflowId ? `/agents/executions?workflow_id=${workflowId}` : "/agents/executions"),

  listTasks: (projectId?: string) =>
    apiFetch<TaskItem[]>(projectId ? `/tasks?project_id=${projectId}` : "/tasks"),

  listArtifacts: (projectId?: string) =>
    apiFetch<ArtifactItem[]>(projectId ? `/artifacts?project_id=${projectId}` : "/artifacts"),
  getQualityReports: (projectId?: string) =>
    apiFetch<{ test_results: TestResultItem[]; security_findings: SecurityFindingItem[] }>(
      projectId ? `/artifacts/quality?project_id=${projectId}` : "/artifacts/quality"
    ),

  listApprovals: (workflowId?: string) =>
    apiFetch<ApprovalItem[]>(workflowId ? `/approvals?workflow_id=${workflowId}` : "/approvals"),
  decideApproval: (
    approvalId: string,
    payload: { decision: string; comment?: string; clarification_answers?: Record<string, string> }
  ) => apiFetch<ApprovalItem>(`/approvals/${approvalId}/decide`, { method: "POST", body: JSON.stringify(payload) }),

  connectGithub: (payload: {
    project_id?: string;
    owner: string;
    repo_name: string;
    default_branch?: string;
    access_token?: string;
  }) => apiFetch("/github/connect", { method: "POST", body: JSON.stringify(payload) }),
  listPullRequests: (projectId?: string) =>
    apiFetch<PullRequestItem[]>(projectId ? `/github/pull-requests?project_id=${projectId}` : "/github/pull-requests"),
  approvePullRequestMerge: (prId: string) =>
    apiFetch<PullRequestItem>(`/github/pull-requests/${prId}/approve-merge`, { method: "POST" }),

  getSettings: () => apiFetch<PlatformSettings>("/settings"),
  updateSettings: (payload: Record<string, unknown>) =>
    apiFetch<PlatformSettings>("/settings", { method: "PUT", body: JSON.stringify(payload) }),
};
