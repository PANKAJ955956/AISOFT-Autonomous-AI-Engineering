"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";
import type { ApprovalItem, ArtifactItem, Project, TaskItem, Workflow } from "@/lib/types";
import { Button, Card, StatusBadge } from "@/components/ui/primitives";

export default function ProjectDetailPage() {
  const params = useParams<{ id: string }>();
  const projectId = params?.id || "";
  const [project, setProject] = useState<Project | null>(null);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [artifacts, setArtifacts] = useState<ArtifactItem[]>([]);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!projectId) return;
    const [p, wfs, tks, arts] = await Promise.all([
      api.getProject(projectId),
      api.listWorkflows(projectId),
      api.listTasks(projectId),
      api.listArtifacts(projectId),
    ]);
    setProject(p);
    setWorkflows(wfs);
    setTasks(tks);
    setArtifacts(arts);
    if (wfs[0]) {
      const apps = await api.listApprovals(wfs[0].id);
      setApprovals(apps);
    }
  };

  useEffect(() => {
    load().catch(() => {});
  }, [projectId]);

  const handleDecision = async (approvalId: string, decision: string) => {
    setBusy(true);
    try {
      await api.decideApproval(approvalId, { decision, comment });
      setComment("");
      await load();
    } finally {
      setBusy(false);
    }
  };

  if (!project) return <div className="text-sm text-slate-400">Loading project workspace...</div>;

  const pendingApprovals = approvals.filter((a) => a.status === "pending");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">{project.name}</h1>
          <p className="text-sm text-slate-400">{project.description}</p>
        </div>
        <StatusBadge status={project.status} />
      </div>

      {pendingApprovals.map((app) => (
        <Card key={app.id} className="border-amber-500/50 bg-amber-950/20">
          <div className="flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-amber-200">{app.title}</h2>
              <StatusBadge status={app.status} />
            </div>
            <p className="text-xs text-slate-300">{app.description}</p>
            <input
              placeholder="Optional review comment or clarification notes..."
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy} onClick={() => handleDecision(app.id, "approved")}>
                Approve & Resume
              </Button>
              <Button
                variant="secondary"
                disabled={busy}
                onClick={() => handleDecision(app.id, "changes_requested")}
              >
                Request Changes
              </Button>
              <Button
                variant="danger"
                disabled={busy}
                onClick={() => handleDecision(app.id, "rejected")}
              >
                Reject
              </Button>
            </div>
          </div>
        </Card>
      ))}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-base font-semibold text-white">Requirements & PRD</h2>
          <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-lg bg-slate-950 p-3 text-xs text-slate-300">
            {project.prd_markdown || project.requirements_text}
          </pre>
        </Card>
        <Card>
          <h2 className="mb-3 text-base font-semibold text-white">Technical Architecture</h2>
          <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-lg bg-slate-950 p-3 text-xs text-slate-300">
            {project.architecture_markdown || "Architecture pending execution..."}
          </pre>
        </Card>
      </div>

      <Card>
        <h2 className="mb-4 text-base font-semibold text-white">Development Task Board ({tasks.length})</h2>
        <div className="grid gap-3 md:grid-cols-2">
          {tasks.map((t) => (
            <div key={t.id} className="rounded-lg border border-slate-800 bg-slate-950/60 p-3.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-white">{t.title}</span>
                <StatusBadge status={t.status} />
              </div>
              <p className="mt-1 text-xs text-slate-400">{t.description}</p>
              <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                <span className="uppercase text-indigo-300">{t.assigned_agent} agent</span>
                <span>Priority: {t.priority}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <h2 className="mb-3 text-base font-semibold text-white">
          Generated Artifacts ({artifacts.length}) · Latest Workflow:{" "}
          <span className="font-mono text-xs text-indigo-300">{workflows[0]?.current_stage}</span>
        </h2>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {artifacts.map((a) => (
            <div
              key={a.id}
              className="rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs"
            >
              <div className="truncate font-mono text-slate-200">{a.file_path}</div>
              <div className="mt-1 flex justify-between text-[11px] text-slate-500">
                <span>by {a.created_by_agent}</span>
                <span>v{a.version}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
