"use client";

import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { api } from "@/lib/api";
import type { PlatformSettings } from "@/lib/types";
import { Button, Card } from "@/components/ui/primitives";

export default function SettingsPage() {
  const [settings, setSettings] = useState<PlatformSettings | null>(null);
  const [openaiKey, setOpenaiKey] = useState("");
  const [e2bKey, setE2bKey] = useState("");
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    api.getSettings().then(setSettings).catch(() => {});
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSavedMsg("");
    const updated = await api.updateSettings({
      llm_mode: settings.llm_mode,
      default_provider: settings.default_provider,
      default_model: settings.default_model,
      sandbox_mode: settings.sandbox_mode,
      github_mode: settings.github_mode,
      max_retries: settings.max_retries,
      default_budget_usd: settings.default_budget_usd,
      ...(openaiKey ? { openai_api_key: openaiKey } : {}),
      ...(e2bKey ? { e2b_api_key: e2bKey } : {}),
    });
    setSettings(updated);
    setOpenaiKey("");
    setE2bKey("");
    setSavedMsg("Encrypted configuration saved.");
  };

  if (!settings) return <div className="text-sm text-slate-400">Loading settings...</div>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Platform Settings & Credentials</h1>
        <p className="text-sm text-slate-400">
          Configure LLM providers, E2B sandbox isolation, GitHub publishing mode, and execution budgets
        </p>
      </div>

      <Card>
        <form onSubmit={handleSave} className="space-y-5">
          <div className="grid gap-4 md:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">LLM Mode</label>
              <select
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={settings.llm_mode}
                onChange={(e) =>
                  setSettings({ ...settings, llm_mode: e.target.value as "mock" | "live" })
                }
              >
                <option value="mock">Deterministic Mock (No API Key)</option>
                <option value="live">Live Provider API</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Default Provider</label>
              <select
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={settings.default_provider}
                onChange={(e) =>
                  setSettings({
                    ...settings,
                    default_provider: e.target.value as PlatformSettings["default_provider"],
                  })
                }
              >
                <option value="openai">OpenAI</option>
                <option value="anthropic">Anthropic</option>
                <option value="gemini">Google Gemini</option>
                <option value="mock">Mock</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Default Model</label>
              <input
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={settings.default_model}
                onChange={(e) => setSettings({ ...settings, default_model: e.target.value })}
              />
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-slate-400">
                OpenAI API Key (Stored: {settings.openai_api_key_masked || "None"})
              </label>
              <input
                type="password"
                placeholder="Enter new key to update (encrypted at rest)"
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={openaiKey}
                onChange={(e) => setOpenaiKey(e.target.value)}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">
                E2B Sandbox Key (Stored: {settings.e2b_api_key_masked || "None"})
              </label>
              <input
                type="password"
                placeholder="Enter E2B API key"
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={e2bKey}
                onChange={(e) => setE2bKey(e.target.value)}
              />
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-4">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Sandbox Mode</label>
              <select
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={settings.sandbox_mode}
                onChange={(e) =>
                  setSettings({ ...settings, sandbox_mode: e.target.value as "mock" | "e2b" })
                }
              >
                <option value="mock">Mock (Simulated Flagged)</option>
                <option value="e2b">E2B Firecracker MicroVM</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">GitHub Mode</label>
              <select
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={settings.github_mode}
                onChange={(e) =>
                  setSettings({ ...settings, github_mode: e.target.value as "mock" | "live" })
                }
              >
                <option value="mock">Mock PR Simulation</option>
                <option value="live">Live GitHub REST API</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Max Repair Retries</label>
              <input
                type="number"
                min={0}
                max={10}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={settings.max_retries}
                onChange={(e) => setSettings({ ...settings, max_retries: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Budget Limit (USD)</label>
              <input
                type="number"
                step="0.5"
                min={0.5}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={settings.default_budget_usd}
                onChange={(e) =>
                  setSettings({ ...settings, default_budget_usd: Number(e.target.value) })
                }
              />
            </div>
          </div>

          {savedMsg && <p className="text-xs text-emerald-400">{savedMsg}</p>}
          <Button type="submit">
            <Save className="h-4 w-4" /> Save Configuration
          </Button>
        </form>
      </Card>
    </div>
  );
}
