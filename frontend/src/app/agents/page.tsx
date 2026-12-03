"use client";

import React, { useEffect, useState } from "react";
import { Bot } from "lucide-react";
import { api } from "@/lib/api";
import type { AgentDefinition, AgentExecution } from "@/lib/types";
import { Card, StatusBadge } from "@/components/ui/primitives";

export default function LiveAgentsPage() {
  const [agents, setAgents] = useState<AgentDefinition[]>([]);
  const [executions, setExecutions] = useState<AgentExecution[]>([]);

  useEffect(() => {
    const load = () => {
      Promise.all([api.listAgents(), api.listAgentExecutions()])
        .then(([defs, execs]) => {
          setAgents(defs);
          setExecutions(execs);
        })
        .catch(() => {});
    };
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Live Agent Monitoring</h1>
        <p className="text-sm text-slate-400">
          Real-time status, tool permissions, token consumption, and outputs across all 10 specialist agents
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {agents.map((ag) => {
          const latest = executions.find((e) => e.agent_role === ag.role);
          return (
            <Card key={ag.role}>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <Bot className="h-5 w-5 text-indigo-400" />
                  <div>
                    <h2 className="text-sm font-semibold text-white">{ag.name}</h2>
                    <div className="text-[11px] text-slate-500">Prompt {ag.prompt_version}</div>
                  </div>
                </div>
                <StatusBadge status={latest?.status || "idle"} />
              </div>

              <p className="mt-2 text-xs text-slate-400">{ag.description}</p>

              <div className="mt-3 flex flex-wrap gap-1.5">
                {ag.allowed_tools.map((tool) => (
                  <span
                    key={tool}
                    className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300"
                  >
                    {tool}
                  </span>
                ))}
              </div>

              {latest && (
                <div className="mt-4 space-y-1.5 rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
                  <div className="flex justify-between text-slate-400">
                    <span>Stage: {latest.stage}</span>
                    <span>{latest.duration_ms}ms</span>
                  </div>
                  <div className="text-slate-200">{latest.output_summary || latest.input_summary}</div>
                  {latest.error_message && (
                    <div className="text-rose-400">Error: {latest.error_message}</div>
                  )}
                  <div className="flex justify-between text-[11px] text-slate-500">
                    <span>
                      Tokens: {(latest.prompt_tokens + latest.completion_tokens).toLocaleString()}
                    </span>
                    <span>Cost: ${latest.cost_usd.toFixed(4)}</span>
                  </div>
                </div>
              )}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
