"use client";

import type { MappingDto } from "@/lib/api";

export type MappingState = {
  pairs: Record<string, string>; // colonne A -> colonne B ('' = ignorée)
  keyCols: string[];
  threshold: number;
  groupCol: string;
};

type Props = {
  columnsA: string[];
  columnsB: string[];
  proposal: MappingDto;
  state: MappingState;
  busy: boolean;
  onChange: (state: MappingState) => void;
  onCompare: () => void;
};

const METHOD_FR: Record<string, string> = {
  exact: "identique",
  synonym: "synonyme",
  fuzzy: "rapproché",
  user: "manuel",
};

export function initialMappingState(proposal: MappingDto, columnsA: string[]): MappingState {
  const pairs: Record<string, string> = {};
  for (const col of columnsA) pairs[col] = "";
  for (const m of proposal.mappings) pairs[m.left] = m.right;
  return {
    pairs,
    keyCols: proposal.suggested_keys.slice(0, 1),
    threshold: 85,
    groupCol: proposal.roles.group ?? "",
  };
}

export default function MappingPanel({
  columnsA, columnsB, proposal, state, busy, onChange, onCompare,
}: Props) {
  const methodByLeft: Record<string, string> = {};
  const scoreByLeft: Record<string, number> = {};
  for (const m of proposal.mappings) {
    if (state.pairs[m.left] === m.right) {
      methodByLeft[m.left] = m.method;
      scoreByLeft[m.left] = m.score;
    }
  }

  const mappedCols = columnsA.filter((c) => state.pairs[c]);
  const keysOk = state.keyCols.length > 0 &&
    state.keyCols.every((k) => state.pairs[k]);

  function toggleKey(col: string) {
    const keyCols = state.keyCols.includes(col)
      ? state.keyCols.filter((k) => k !== col)
      : [...state.keyCols, col];
    onChange({ ...state, keyCols });
  }

  return (
    <section className="mt-8">
      <h2 className="font-serif text-lg">Correspondance des colonnes</h2>
      <p className="mt-1 text-xs text-muted">
        Proposition automatique — corrigez si besoin, puis cochez la ou les
        colonnes qui identifient une ligne (la clé).
      </p>

      <table className="mt-4 w-full text-[13px]">
        <thead>
          <tr className="text-left text-[10px] uppercase tracking-widest text-muted">
            <th className="border-b border-ink py-2 pr-3 font-normal">Clé</th>
            <th className="border-b border-ink py-2 pr-3 font-normal">Fichier A</th>
            <th className="border-b border-ink py-2 pr-3 font-normal">Fichier B</th>
            <th className="border-b border-ink py-2 font-normal">Appariement</th>
          </tr>
        </thead>
        <tbody>
          {columnsA.map((col) => {
            const right = state.pairs[col];
            const isKey = state.keyCols.includes(col);
            return (
              <tr key={col} className={isKey ? "bg-mod-bg/60" : ""}>
                <td className="border-b border-rule py-1.5 pr-3">
                  <input
                    type="checkbox"
                    checked={isKey}
                    disabled={busy || !right}
                    onChange={() => toggleKey(col)}
                    aria-label={`Utiliser ${col} comme clé`}
                  />
                </td>
                <td className="border-b border-rule py-1.5 pr-3 font-mono">{col}</td>
                <td className="border-b border-rule py-1.5 pr-3">
                  <select
                    value={right}
                    disabled={busy}
                    onChange={(e) => onChange({
                      ...state,
                      pairs: { ...state.pairs, [col]: e.target.value },
                      keyCols: e.target.value
                        ? state.keyCols
                        : state.keyCols.filter((k) => k !== col),
                    })}
                    className="w-full max-w-56 border border-rule bg-paper px-1 py-0.5 font-mono text-xs"
                  >
                    <option value="">— ignorer —</option>
                    {columnsB.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </td>
                <td className="border-b border-rule py-1.5 text-[11px] text-muted">
                  {right ? (
                    <span className="font-mono">
                      {METHOD_FR[methodByLeft[col] ?? "user"]}
                      {scoreByLeft[col] !== undefined && methodByLeft[col] === "fuzzy"
                        ? ` · ${Math.round(scoreByLeft[col])} %` : ""}
                    </span>
                  ) : (
                    "ignorée"
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <div className="mt-4 flex flex-wrap items-end gap-x-8 gap-y-3">
        <label className="flex items-center gap-2 text-xs">
          <span className="text-muted">Regrouper par</span>
          <select
            value={state.groupCol}
            disabled={busy}
            onChange={(e) => onChange({ ...state, groupCol: e.target.value })}
            className="border border-rule bg-paper px-1 py-0.5 font-mono text-xs"
          >
            {mappedCols.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-xs">
          <span className="text-muted">Seuil de rapprochement flou</span>
          <input
            type="range" min={60} max={100} step={1}
            value={state.threshold}
            disabled={busy}
            onChange={(e) => onChange({ ...state, threshold: Number(e.target.value) })}
          />
          <span className="w-10 font-mono">{state.threshold} %</span>
        </label>
        <button
          type="button"
          onClick={onCompare}
          disabled={busy || !keysOk}
          className="ml-auto border border-ink bg-ink px-6 py-2 font-mono text-xs uppercase tracking-wider text-paper hover:bg-paper hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy ? "Comparaison…" : "Comparer"}
        </button>
      </div>
      {!keysOk && (
        <p className="mt-2 text-right text-[11px] text-neg">
          Sélectionnez au moins une colonne-clé mappée des deux côtés.
        </p>
      )}
    </section>
  );
}
