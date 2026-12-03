"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, AlertTriangle, CheckCircle2, Coins, FolderPlus, Play } from "lucide-react";
import { api } from "@/lib/api";
import type { ApprovalItem, DashboardMetrics } from "@/lib/types";
import { Button, Card, StatusBadge } from "@/components/ui/primitives";

export default function DashboardPage() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const [m, appList] = await Promise.all([api.dashboardMetrics(), api.listApprovals()]);
      setMetrics(m);
      setApprovals(appList.filter((a) => a.status === "pending"));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load dashboard");
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Engineering Control Center</h1>
          <p className="text-sm text-slate-400">
            Autonomous multi-agent orchestration, quality gates, and cost telemetry
          </p>
        </div>
        <div className="flex gap-3">
          <Link href="/projects">
            <Button>
              <FolderPlus className="h-4 w-4" /> New Project
            </Button>
          </Link>
          <Link href="/workflows">
            <Button variant="secondary">
              <Play className="h-4 w-4" /> View Workflows
            </Button>
          </Link>
        </div>
      </div>

      {error && (
        <Card className="border-rose-500/40 bg-rose-950/20 text-sm text-rose-300">{error}</Card>
      )}

      {approvals.length > 0 && (
        <Card className="border-amber-500/40 bg-amber-950/20">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <AlertTriangle className="h-5 w-5 text-amber-400" />
              <div>
                <div className="text-sm font-semibold text-amber-200">
                  {approvals.length} Pending Human Approval Gate(s)
                </div>
                <div className="text-xs text-amber-300/80">
                  Workflows are paused at checkpoints awaiting your review before continuing.
                </div>
              </div>
            </div>
            <Link href="/pull-requests">
              <Button variant="secondary">Review Approvals</Button>
            </Link>
          </div>
        </Card>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <Card>
          <div className="text-xs text-slate-400">Total Projects</div>
          <div className="mt-2 text-3xl font-bold text-white">{metrics?.total_projects ?? 0}</div>
        </Card>
        <Card>
          <div className="text-xs text-slate-400">Active Workflows</div>
          <div className="mt-2 flex items-center gap-2 text-3xl font-bold text-sky-400">
            <Activity className="h-6 w-6" /> {metrics?.active_workflows ?? 0}
          </div>
        </Card>
        <Card>
          <div className="text-xs text-slate-400">Completed Workflows</div>
          <div className="mt-2 flex items-center gap-2 text-3xl font-bold text-emerald-400">
            <CheckCircle2 className="h-6 w-6" /> {metrics?.completed_workflows ?? 0}
          </div>
        </Card>
        <Card>
          <div className="text-xs text-slate-400">Failed Workflows</div>
          <div className="mt-2 text-3xl font-bold text-rose-400">{metrics?.failed_workflows ?? 0}</div>
        </Card>
        <Card>
          <div className="text-xs text-slate-400">Execution Cost</div>
          <div className="mt-2 flex items-center gap-2 text-3xl font-bold text-indigo-300">
            <Coins className="h-6 w-6" /> ${(metrics?.total_cost_usd ?? 0).toFixed(4)}
          </div>
          <div className="mt-1 text-[11px] text-slate-400">
            {(metrics?.total_tokens ?? 0).toLocaleString()} tokens
          </div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-4 text-base font-semibold text-white">Agent Utilization & Latency</h2>
          {!metrics?.agent_utilization.length ? (
            <p className="text-sm text-slate-400">
              No agent executions recorded yet. Create a project and start a workflow to populate metrics.
            </p>
          ) : (
            <div className="space-y-3">
              {metrics.agent_utilization.map((item) => (
                <div
                  key={item.agent_role}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3.5 py-2.5 text-sm"
                >
                  <div>
                    <span className="font-semibold capitalize text-slate-200">
                      {item.agent_role}
                    </span>
                    <span className="ml-2 text-xs text-slate-400">
                      {item.executions} runs · avg {item.avg_duration_ms}ms
                    </span>
                  </div>
                  <span className="font-mono text-xs text-indigo-300">
                    ${item.total_cost_usd.toFixed(4)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <h2 className="mb-4 text-base font-semibold text-white">Recent Audit Activity</h2>
          {!metrics?.recent_activity.length ? (
            <p className="text-sm text-slate-400">No audit events recorded yet.</p>
          ) : (
            <div className="space-y-2.5">
              {metrics.recent_activity.map((ev) => (
                <div
                  key={ev.id}
                  className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/50 px-3 py-2 text-xs"
                >
                  <div className="flex items-center gap-2">
                    <StatusBadge status={ev.resource_type} />
                    <span className="font-mono text-slate-200">{ev.action}</span>
                  </div>
                  <span className="text-slate-500">
                    {new Date(ev.created_at).toLocaleTimeString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
