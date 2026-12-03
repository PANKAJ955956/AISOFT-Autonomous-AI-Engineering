"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Play, Plus } from "lucide-react";
import { api } from "@/lib/api";
import type { Project } from "@/lib/types";
import { Button, Card, StatusBadge } from "@/components/ui/primitives";

const DEFAULT_PROMPT =
  "Build a complete e-commerce application with user authentication, product catalog, shopping cart, Stripe payment integration, order management, admin dashboard, PostgreSQL database, and responsive UI.";

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [name, setName] = useState("NovaMart E-Commerce");
  const [description, setDescription] = useState("Autonomous full-stack e-commerce platform");
  const [requirements, setRequirements] = useState(DEFAULT_PROMPT);
  const [targetRepo, setTargetRepo] = useState("aisoft-org/novamart-app");
  const [autoClarify, setAutoClarify] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = () => {
    api.listProjects().then(setProjects).catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreateAndStart = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const proj = await api.createProject({
        name,
        description,
        requirements_text: requirements,
        target_repo: targetRepo,
      });
      await api.startWorkflow({
        project_id: proj.id,
        auto_approve_clarifications: autoClarify,
      });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start project");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Project Workspace</h1>
        <p className="text-sm text-slate-400">
          Submit natural-language software specifications to launch an autonomous engineering team
        </p>
      </div>

      <Card>
        <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
          <Plus className="h-4 w-4 text-indigo-400" /> Launch Autonomous Engineering Project
        </h2>
        <form onSubmit={handleCreateAndStart} className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Project Name</label>
              <input
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Target GitHub Repo (owner/repo)</label>
              <input
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={targetRepo}
                onChange={(e) => setTargetRepo(e.target.value)}
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Short Description</label>
            <input
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Software Requirements Prompt</label>
            <textarea
              rows={4}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              value={requirements}
              onChange={(e) => setRequirements(e.target.value)}
              required
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={autoClarify}
              onChange={(e) => setAutoClarify(e.target.checked)}
            />
            Auto-approve clarification gate (still pauses before GitHub PR creation)
          </label>
          {error && <p className="text-xs text-rose-400">{error}</p>}
          <Button type="submit" disabled={busy}>
            <Play className="h-4 w-4" /> {busy ? "Running Multi-Agent Workflow..." : "Create & Run Workflow"}
          </Button>
        </form>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        {projects.map((p) => (
          <Link key={p.id} href={`/projects/${p.id}`}>
            <Card className="h-full transition hover:border-indigo-500/50">
              <div className="flex items-start justify-between gap-2">
                <h3 className="text-base font-semibold text-white">{p.name}</h3>
                <StatusBadge status={p.status} />
              </div>
              <p className="mt-2 text-xs text-slate-400 line-clamp-2">{p.description}</p>
              <div className="mt-4 flex items-center justify-between text-[11px] text-slate-500">
                <span>Repo: {p.target_repo || "Unlinked"}</span>
                <span>{new Date(p.created_at).toLocaleDateString()}</span>
              </div>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}
