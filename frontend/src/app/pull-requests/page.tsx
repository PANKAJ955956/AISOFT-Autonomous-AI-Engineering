"use client";

import React, { useEffect, useState } from "react";
import { GitPullRequest, ShieldCheck } from "lucide-react";
import { api } from "@/lib/api";
import type { ApprovalItem, PullRequestItem } from "@/lib/types";
import { Button, Card, StatusBadge } from "@/components/ui/primitives";

export default function PullRequestsPage() {
  const [prs, setPrs] = useState<PullRequestItem[]>([]);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [busyId, setBusyId] = useState<string>("");

  const load = () => {
    Promise.all([api.listPullRequests(), api.listApprovals()])
      .then(([prList, appList]) => {
        setPrs(prList);
        setApprovals(appList);
      })
      .catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const handleApproval = async (id: string, decision: string) => {
    setBusyId(id);
    try {
      await api.decideApproval(id, { decision });
      load();
    } finally {
      setBusyId("");
    }
  };

  const handleApproveMerge = async (prId: string) => {
    setBusyId(prId);
    try {
      await api.approvePullRequestMerge(prId);
      load();
    } finally {
      setBusyId("");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Pull Requests & Human Approvals</h1>
        <p className="text-sm text-slate-400">
          Human-in-the-loop governance: approve workflow gates and control pull request merges
        </p>
      </div>

      <Card>
        <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
          <ShieldCheck className="h-4 w-4 text-amber-400" /> Approval Checkpoints
        </h2>
        <div className="space-y-3">
          {approvals.map((app) => (
            <div
              key={app.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-slate-800 bg-slate-950 p-4"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-white">{app.title}</span>
                  <StatusBadge status={app.status} />
                </div>
                <p className="mt-1 text-xs text-slate-400">{app.description}</p>
              </div>
              {app.status === "pending" && (
                <div className="flex gap-2">
                  <Button disabled={busyId === app.id} onClick={() => handleApproval(app.id, "approved")}>
                    Approve
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={busyId === app.id}
                    onClick={() => handleApproval(app.id, "changes_requested")}
                  >
                    Request Changes
                  </Button>
                  <Button
                    variant="danger"
                    disabled={busyId === app.id}
                    onClick={() => handleApproval(app.id, "rejected")}
                  >
                    Reject
                  </Button>
                </div>
              )}
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
          <GitPullRequest className="h-4 w-4 text-indigo-400" /> Generated Pull Requests ({prs.length})
        </h2>
        <div className="space-y-4">
          {prs.map((pr) => (
            <div key={pr.id} className="rounded-lg border border-slate-800 bg-slate-950 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-white">{pr.title}</div>
                  <div className="mt-1 font-mono text-xs text-slate-400">
                    {pr.repo_full_name} · {pr.branch_name} → {pr.base_branch} · #{pr.pr_number}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {pr.is_simulated && <StatusBadge status="simulated_pr" />}
                  <StatusBadge status={pr.review_status} />
                </div>
              </div>
              <div className="mt-2 text-xs text-indigo-300">{pr.pr_url}</div>
              {pr.review_status === "awaiting_human_merge" && (
                <div className="mt-3">
                  <Button disabled={busyId === pr.id} onClick={() => handleApproveMerge(pr.id)}>
                    Approve Merge Readiness
                  </Button>
                </div>
              )}
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
