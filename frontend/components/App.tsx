"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { AiStatus, CompareSummary, SessionPayload } from "@/lib/api";
import * as api from "@/lib/api";
import FileCard from "./FileCard";
import MappingPanel, { initialMappingState, type MappingState } from "./MappingPanel";
import ResultsView from "./ResultsView";
import UploadZone from "./UploadZone";

export default function App() {
  const [session, setSession] = useState<SessionPayload | null>(null);
  const [mappingState, setMappingState] = useState<MappingState | null>(null);
  const [summary, setSummary] = useState<CompareSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [aiStatus, setAiStatus] = useState<AiStatus | null>(null);
  const resultsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.aiStatus().then(setAiStatus).catch(() => setAiStatus(null));
  }, []);

  const loadSession = useCallback((payload: SessionPayload) => {
    setSession(payload);
    setMappingState(initialMappingState(payload.mapping, payload.a.columns));
    setSummary(null);
  }, []);

  async function run<T>(task: () => Promise<T>): Promise<T | undefined> {
    setBusy(true);
    setError(null);
    try {
      return await task();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function onFiles(fileA: File, fileB: File) {
    await run(async () => loadSession(await api.createSession(fileA, fileB)));
  }

  async function onDemo() {
    await run(async () => loadSession(await api.createDemoSession()));
  }

  async function onSideChange(side: "a" | "b", body: { sheet?: string; header_row?: number }) {
    if (!session) return;
    await run(async () => loadSession(await api.updateSide(session.session_id, side, body)));
  }

  async function onCompare() {
    if (!session || !mappingState) return;
    await run(async () => {
      const result = await api.compare(session.session_id, {
        mappings: Object.entries(mappingState.pairs)
          .filter(([, right]) => right)
          .map(([left, right]) => ({ left, right })),
        key_cols: mappingState.keyCols,
        fuzzy_threshold: mappingState.threshold,
        group_col: mappingState.groupCol || undefined,
      });
      setSummary(result);
      setTimeout(() => resultsRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
    });
  }

  async function onReset() {
    if (session) void api.deleteSession(session.session_id);
    setSession(null);
    setMappingState(null);
    setSummary(null);
    setError(null);
  }

  const mappedColumns = mappingState
    ? session?.a.columns.filter((c) => mappingState.pairs[c]) ?? []
    : [];

  return (
    <main className="mx-auto max-w-6xl px-8 pb-24 pt-10">
      <header className="flex items-baseline justify-between border-b border-ink pb-4">
        <div className="flex items-baseline gap-4">
          <h1 className="font-serif text-2xl">ÉcartBE</h1>
          <span className="text-[11px] uppercase tracking-widest text-muted">
            Comparateur de fichiers Excel
          </span>
        </div>
        <div className="flex items-baseline gap-4">
          {aiStatus && (
            <span className="border border-rule px-2 py-1 font-mono text-[10px] uppercase tracking-widest text-muted"
              title={aiStatus.model ?? undefined}>
              {aiStatus.mode === "rules"
                ? "Synthèse par règles — sans clé API"
                : aiStatus.mode === "ollama"
                  ? "IA locale — gratuite, données sur la machine"
                  : `IA active — ${aiStatus.mode}`}
            </span>
          )}
          {session && (
            <button type="button" onClick={onReset}
              className="font-mono text-[11px] uppercase tracking-wider text-muted hover:text-ink">
              ← Nouvelle comparaison
            </button>
          )}
        </div>
      </header>

      {error && (
        <p role="alert"
          className="mt-4 border border-neg/40 bg-neg-bg px-4 py-2 text-sm text-neg">
          {error}
        </p>
      )}

      {!session ? (
        <UploadZone busy={busy} onFiles={onFiles} onDemo={onDemo} />
      ) : (
        <>
          <section className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
            <FileCard badge="A" side={session.a} busy={busy}
              onSheet={(sheet) => onSideChange("a", { sheet })}
              onHeaderRow={(header_row) => onSideChange("a", { header_row })} />
            <FileCard badge="B" side={session.b} busy={busy}
              onSheet={(sheet) => onSideChange("b", { sheet })}
              onHeaderRow={(header_row) => onSideChange("b", { header_row })} />
          </section>

          {mappingState && (
            <MappingPanel
              columnsA={session.a.columns}
              columnsB={session.b.columns}
              proposal={session.mapping}
              state={mappingState}
              busy={busy}
              onChange={setMappingState}
              onCompare={onCompare}
            />
          )}

          <div ref={resultsRef}>
            {summary && (
              <ResultsView
                sessionId={session.session_id}
                summary={summary}
                columns={mappedColumns}
                numericColumns={session.a.numeric_columns}
                roles={session.mapping.roles}
              />
            )}
          </div>
        </>
      )}
    </main>
  );
}
