import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import DashboardPage from "../src/app/page";

vi.mock("next/link", () => ({
  default: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

vi.mock("../src/lib/api", () => ({
  api: {
    dashboardMetrics: vi.fn().mockResolvedValue({
      total_projects: 3,
      active_workflows: 1,
      completed_workflows: 2,
      failed_workflows: 0,
      total_cost_usd: 0.0425,
      total_tokens: 12400,
      agent_utilization: [
        { agent_role: "backend", executions: 4, total_cost_usd: 0.02, avg_duration_ms: 140 },
      ],
      recent_activity: [
        {
          id: "ev-1",
          action: "workflow.started",
          resource_type: "workflow",
          resource_id: "wf-1",
          workflow_id: "wf-1",
          created_at: "2026-12-03T06:00:00Z",
        },
      ],
    }),
    listApprovals: vi.fn().mockResolvedValue([]),
  },
}));

describe("DashboardPage", () => {
  it("renders KPI metrics and agent utilization", async () => {
    render(<DashboardPage />);
    await waitFor(() => {
      expect(screen.getByText("Engineering Control Center")).toBeInTheDocument();
      expect(screen.getByText("3")).toBeInTheDocument();
      expect(screen.getByText("$0.0425")).toBeInTheDocument();
      expect(screen.getByText("backend")).toBeInTheDocument();
    });
  });
});
