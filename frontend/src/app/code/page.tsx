"use client";

import React, { useEffect, useState } from "react";
import { FileCode2, ShieldAlert, TestTube2 } from "lucide-react";
import { api } from "@/lib/api";
import type { ArtifactItem, SecurityFindingItem, TestResultItem } from "@/lib/types";
import { Card, StatusBadge } from "@/components/ui/primitives";

export default function CodeWorkspacePage() {
  const [artifacts, setArtifacts] = useState<ArtifactItem[]>([]);
  const [selected, setSelected] = useState<ArtifactItem | null>(null);
  const [tests, setTests] = useState<TestResultItem[]>([]);
  const [findings, setFindings] = useState<SecurityFindingItem[]>([]);

  useEffect(() => {
    Promise.all([api.listArtifacts(), api.getQualityReports()])
      .then(([arts, q]) => {
        setArtifacts(arts);
        if (arts[0]) setSelected(arts[0]);
        setTests(q.test_results);
        setFindings(q.security_findings);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Code Workspace & Quality Gates</h1>
        <p className="text-sm text-slate-400">
          Inspect generated source files, sandbox test execution logs, and static security findings
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-4">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
            <FileCode2 className="h-4 w-4 text-indigo-400" /> Generated File Tree ({artifacts.length})
          </h2>
          <div className="max-h-96 space-y-1 overflow-y-auto">
            {artifacts.map((a) => (
              <button
                key={a.id}
                onClick={() => setSelected(a)}
                className={`w-full rounded-lg px-2.5 py-2 text-left font-mono text-xs transition ${
                  selected?.id === a.id
                    ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30"
                    : "text-slate-400 hover:bg-slate-800/60"
                }`}
              >
                {a.file_path}
              </button>
            ))}
          </div>
        </Card>

        <Card className="lg:col-span-8">
          <div className="mb-3 flex items-center justify-between">
            <span className="font-mono text-sm font-semibold text-white">
              {selected?.file_path || "Select a file"}
            </span>
            {selected && <StatusBadge status={selected.created_by_agent} />}
          </div>
          <pre className="max-h-96 overflow-auto rounded-lg bg-slate-950 p-4 font-mono text-xs text-slate-200">
            {selected?.content || "No generated artifact selected."}
          </pre>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
            <TestTube2 className="h-4 w-4 text-emerald-400" /> Sandbox Test Results
          </h2>
          <div className="space-y-3">
            {tests.map((t) => (
              <div key={t.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{t.suite_name}</span>
                  <div className="flex gap-2">
                    <StatusBadge status={t.is_simulated ? "simulated_mock" : t.sandbox_provider} />
                    <StatusBadge status={t.passed ? "completed" : "failed"} />
                  </div>
                </div>
                <div className="mt-2 text-slate-400">
                  Passed: {t.passed_tests}/{t.total_tests} · Provider: {t.sandbox_provider} · {t.duration_ms}ms
                </div>
                <pre className="mt-2 max-h-28 overflow-auto rounded bg-slate-900 p-2 text-[11px] text-slate-300">
                  {t.stderr || t.stdout}
                </pre>
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
            <ShieldAlert className="h-4 w-4 text-amber-400" /> Security Findings ({findings.length})
          </h2>
          {findings.length === 0 ? (
            <p className="text-xs text-emerald-400">
              0 critical or high security findings detected in the latest scan.
            </p>
          ) : (
            <div className="space-y-2.5">
              {findings.map((f) => (
                <div key={f.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-white">{f.title}</span>
                    <StatusBadge status={f.severity} />
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-slate-400">
                    {f.file_path}{f.line_number ? `:${f.line_number}` : ""}
                  </div>
                  <p className="mt-1 text-slate-300">{f.remediation}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
