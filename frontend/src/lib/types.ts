export interface User {
  id: string;
  organization_id: string;
  email: string;
  full_name: string;
  role: "admin" | "engineer" | "reviewer" | "viewer";
  is_active: boolean;
  created_at: string;
}

export interface Project {
  id: string;
  organization_id: string;
  name: string;
  description: string;
  requirements_text: string;
  clarification_answers: Record<string, string>;
  prd_markdown: string | null;
  tech_spec_markdown: string | null;
  architecture_markdown: string | null;
  status: string;
  target_repo: string | null;
  created_at: string;
  updated_at: string;
}

export interface Workflow {
  id: string;
  project_id: string;
  thread_id: string;
  status: string;
  current_stage: string;
  retry_count: number;
  max_retries: number;
  budget_limit_usd: number;
  total_cost_usd: number;
  total_tokens: number;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  created_at: string;
}

export interface Checkpoint {
  id: string;
  workflow_id: string;
  checkpoint_id: string;
  stage: string;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface AgentDefinition {
  role: string;
  name: string;
  description: string;
  prompt_version: string;
  allowed_tools: string[];
}

export interface AgentExecution {
  id: string;
  workflow_id: string;
  task_id: string | null;
  agent_role: string;
  stage: string;
  status: string;
  input_summary: string | null;
  output_summary: string | null;
  error_message: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  cost_usd: number;
  duration_ms: number;
  started_at: string | null;
  completed_at: string | null;
}

export interface TaskItem {
  id: string;
  project_id: string;
  workflow_id: string;
  title: string;
  description: string;
  assigned_agent: string;
  status: string;
  priority: string;
  acceptance_criteria: string[];
  retry_count: number;
  output_summary: string | null;
  error_message: string | null;
  depends_on: string[];
}

export interface ArtifactItem {
  id: string;
  project_id: string;
  workflow_id: string;
  created_by_agent: string;
  file_path: string;
  artifact_type: string;
  language: string;
  content: string;
  version: number;
  checksum: string;
}

export interface TestResultItem {
  id: string;
  workflow_id: string;
  suite_name: string;
  framework: string;
  passed: boolean;
  total_tests: number;
  passed_tests: number;
  failed_tests: number;
  duration_ms: number;
  stdout: string;
  stderr: string;
  is_simulated: boolean;
  sandbox_provider: string;
  created_at: string;
}

export interface SecurityFindingItem {
  id: string;
  workflow_id: string;
  title: string;
  severity: "critical" | "high" | "medium" | "low" | "info";
  category: string;
  file_path: string;
  line_number: number | null;
  description: string;
  remediation: string;
  resolved: boolean;
}

export interface ApprovalItem {
  id: string;
  workflow_id: string;
  project_id: string;
  approval_type: string;
  stage: string;
  title: string;
  description: string;
  payload_json: Record<string, unknown>;
  status: "pending" | "approved" | "rejected" | "changes_requested";
  requested_by_agent: string;
  decision_comment: string | null;
  created_at: string;
}

export interface PullRequestItem {
  id: string;
  project_id: string;
  workflow_id: string;
  repo_full_name: string;
  branch_name: string;
  base_branch: string;
  commit_sha: string;
  pr_number: number;
  pr_url: string;
  title: string;
  body: string;
  status: string;
  review_status: string;
  is_simulated: boolean;
  created_at: string;
}

export interface PlatformSettings {
  llm_mode: "mock" | "live";
  default_provider: "openai" | "anthropic" | "gemini" | "mock";
  default_model: string;
  openai_api_key_masked: string;
  anthropic_api_key_masked: string;
  gemini_api_key_masked: string;
  sandbox_mode: "mock" | "e2b";
  e2b_api_key_masked: string;
  github_mode: "mock" | "live";
  max_retries: number;
  default_budget_usd: number;
}

export interface DashboardMetrics {
  total_projects: number;
  active_workflows: number;
  completed_workflows: number;
  failed_workflows: number;
  total_cost_usd: number;
  total_tokens: number;
  agent_utilization: Array<{
    agent_role: string;
    executions: number;
    total_cost_usd: number;
    avg_duration_ms: number;
  }>;
  recent_activity: Array<{
    id: string;
    action: string;
    resource_type: string;
    resource_id: string | null;
    workflow_id: string | null;
    created_at: string;
  }>;
}
