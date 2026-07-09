"use client";

import { useState } from "react";
import type { SummaryResponse } from "@/lib/api";
import { generateSummary } from "@/lib/api";

const MODE_FR: Record<string, string> = {
  rules: "synthèse par règles",
  anthropic: "IA — Anthropic",
  openai: "IA — OpenAI",
  ollama: "IA locale — Ollama",
};

export default function SummaryPanel({ sessionId }: { sessionId: string }) {
  const [summary, setSummary] = useState<SummaryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function analyse() {
    setLoading(true);
    setError(null);
    try {
      setSummary(await generateSummary(sessionId));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  if (!summary) {
    return (
      <div className="mt-6 flex items-center gap-4 border-t border-rule pt-4">
        <button type="button" onClick={analyse} disabled={loading}
          className="border border-ink px-4 py-2 font-mono text-xs uppercase tracking-wider hover:bg-ink hover:text-paper disabled:opacity-50">
          {loading ? "Analyse en cours…" : "✦ Analyse IA"}
        </button>
        <p className="text-[11px] text-muted">
          Synthèse en français des évolutions — seuls des agrégats sont
          transmis à l'IA, jamais le contenu des fichiers.
        </p>
        {error && <p className="text-[11px] text-neg">{error}</p>}
      </div>
    );
  }

  return (
    <div className="mt-6 border border-rule bg-white/40 px-5 py-4">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="font-serif text-lg">Synthèse</h2>
        <span className="border border-rule px-2 py-0.5 font-mono text-[10px] uppercase tracking-widest text-muted"
          title={summary.model ?? undefined}>
          {MODE_FR[summary.mode]}
          {summary.model ? ` · ${summary.model}` : ""}
        </span>
      </div>
      {summary.fallback_from && (
        <p className="mt-2 text-[11px] text-mod">
          L'appel {MODE_FR[summary.fallback_from]} a échoué
          ({summary.fallback_reason}) — synthèse par règles affichée.
        </p>
      )}
      <div className="mt-3 max-w-prose space-y-3 text-[14px] leading-relaxed">
        {summary.text.split("\n\n").map((p, i) => (
          <p key={i}>{p}</p>
        ))}
      </div>
      <p className="mt-4 border-t border-rule pt-2 text-[10px] uppercase tracking-widest text-muted">
        Données transmises : agrégats et échantillon des écarts — jamais les fichiers
      </p>
    </div>
  );
}
