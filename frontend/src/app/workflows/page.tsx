"use client";

import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Checkpoint, Workflow } from "@/lib/types";
import { Card, StatusBadge } from "@/components/ui/primitives";

const STAGES = [
  { id: "requirements_analysis", label: "Requirements Analysis" },
  { id: "clarification_gate", label: "Clarification Gate (HITL)" },
  { id: "architecture_design", label: "Architecture Design" },
  { id: "task_planning", label: "Task Planning" },
  { id: "specialist_execution", label: "Parallel Specialist Execution" },
  { id: "sandbox_testing", label: "Sandbox Testing" },
  { id: "debug_and_repair", label: "Debug & Repair Loop" },
  { id: "security_and_review", label: "Security & Code Review" },
  { id: "quality_gate", label: "Quality Gate" },
  { id: "human_approval", label: "Human Approval (HITL)" },
  { id: "github_publish", label: "GitHub Pull Request" },
  { id: "completed", label: "Completed" },
];

export default function WorkflowsPage() {
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [checkpoints, setCheckpoints] = useState<Checkpoint[]>([]);

  useEffect(() => {
    api.listWorkflows().then((list) => {
      setWorkflows(list);
      if (list[0]) setSelectedId(list[0].id);
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    api.listCheckpoints(selectedId).then(setCheckpoints).catch(() => {});
  }, [selectedId]);

  const active = workflows.find((w) => w.id === selectedId);
  const visitedStages = new Set(checkpoints.map((c) => c.stage));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Workflow Graph & Checkpoints</h1>
          <p className="text-sm text-slate-400">
            LangGraph state machine stages, retry paths, HITL interrupts, and persisted checkpoints
          </p>
        </div>
        {workflows.length > 0 && (
          <select
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
          >
            {workflows.map((w) => (
              <option key={w.id} value={w.id}>
                Workflow {w.id.slice(0, 8)} ({w.current_stage})
              </option>
            ))}
          </select>
        )}
      </div>

      <Card>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-semibold text-white">State Machine Execution Graph</h2>
          {active && (
            <div className="flex items-center gap-3 text-xs">
              <span className="text-slate-400">Retries: {active.retry_count}/{active.max_retries}</span>
              <StatusBadge status={active.status} />
            </div>
          )}
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {STAGES.map((stage, idx) => {
            const isCurrent = active?.current_stage === stage.id;
            const isVisited = visitedStages.has(stage.id);
            const isGate = stage.id.includes("gate") || stage.id === "human_approval";
            const style = isCurrent
              ? "border-indigo-400 bg-indigo-950/50 text-white ring-1 ring-indigo-500/40"
              : isVisited
              ? "border-emerald-500/40 bg-emerald-950/20 text-emerald-200"
              : isGate
              ? "border-amber-500/30 bg-slate-950 text-amber-200/80"
              : "border-slate-800 bg-slate-950 text-slate-400";
            return (
              <div key={stage.id} className={`rounded-xl border p-3.5 text-xs ${style}`}>
                <div className="flex items-center justify-between text-[10px] uppercase tracking-wider opacity-75">
                  <span>Step {idx + 1}</span>
                  <span>{isCurrent ? "ACTIVE" : isVisited ? "CHECKPOINTED" : "PENDING"}</span>
                </div>
                <div className="mt-1.5 font-semibold">{stage.label}</div>
              </div>
            );
          })}
        </div>
      </Card>

      <Card>
        <h2 className="mb-3 text-base font-semibold text-white">
          Persisted SQL Checkpoints ({checkpoints.length})
        </h2>
        <div className="space-y-2">
          {checkpoints.map((cp) => (
            <div
              key={cp.id}
              className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3.5 py-2 text-xs"
            >
              <div>
                <span className="font-mono text-indigo-300">{cp.checkpoint_id.slice(0, 12)}</span>
                <span className="ml-3 font-medium text-slate-200">{cp.stage}</span>
              </div>
              <span className="text-slate-500">{new Date(cp.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
