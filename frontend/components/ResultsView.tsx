"use client";

import { useEffect, useMemo, useState } from "react";
import type { CompareSummary, RowDiffDto, Status } from "@/lib/api";
import { exportUrl, fetchRows } from "@/lib/api";
import { fmtNum, fmtSigned, moneySuffix } from "@/lib/format";
import DiffTable from "./DiffTable";
import SummaryPanel from "./SummaryPanel";

const PAGE = 200;
const STATUS_FILTERS: { value: Status | ""; label: string }[] = [
  { value: "", label: "Tous" },
  { value: "added", label: "Ajoutés" },
  { value: "removed", label: "Supprimés" },
  { value: "modified", label: "Modifiés" },
  { value: "unchanged", label: "Inchangés" },
];

const COUNTER_COLORS: Record<Status, string> = {
  added: "text-pos", removed: "text-neg", modified: "text-mod", unchanged: "",
};

type Props = {
  sessionId: string;
  summary: CompareSummary;
  columns: string[];
  numericColumns: string[];
  roles: Record<string, string>;
};

export default function ResultsView({
  sessionId, summary, columns, numericColumns, roles,
}: Props) {
  const [status, setStatus] = useState<Status | "">("");
  const [group, setGroup] = useState("");
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<RowDiffDto[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [rowsError, setRowsError] = useState<string | null>(null);

  const totalCol = roles.total && columns.includes(roles.total) ? roles.total : null;
  const impactCol = totalCol ?? Object.keys(summary.impact_by_column)[0] ?? null;
  const impact = impactCol ? summary.impact_by_column[impactCol] : null;

  const groups = useMemo(
    () => summary.by_group.map((g) => g.group).filter((g) => g !== "(tout)"),
    [summary],
  );

  // recherche débouncée pour ne pas mitrailler l'API
  useEffect(() => {
    const t = setTimeout(() => setQ(search), 300);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setRowsError(null);
    fetchRows(sessionId, { status, group, q, offset: 0, limit: PAGE })
      .then((res) => {
        if (cancelled) return;
        setRows(res.rows);
        setTotal(res.total);
      })
      .catch((e: Error) => !cancelled && setRowsError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, [sessionId, summary, status, group, q]);

  async function loadMore() {
    setLoading(true);
    try {
      const res = await fetchRows(sessionId, {
        status, group, q, offset: rows.length, limit: PAGE,
      });
      setRows((prev) => [...prev, ...res.rows]);
      setTotal(res.total);
    } catch (e) {
      setRowsError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  const anomalies = [...summary.anomalies].sort(
    (a, b) => Number(a.severity !== "error") - Number(b.severity !== "error"),
  );

  return (
    <section className="mt-10">
      {/* ---- synthèse ------------------------------------------------- */}
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div className="flex gap-8">
          {(["added", "removed", "modified", "unchanged"] as Status[]).map((s) => (
            <button key={s} type="button"
              onClick={() => setStatus(status === s ? "" : s)}
              className={`border-l pl-4 text-left ${status === s ? "border-ink" : "border-rule"}`}>
              <span className={`font-mono text-2xl ${COUNTER_COLORS[s]}`}>
                {summary.counts[s]}
              </span>
              <span className="ml-2 text-[11px] uppercase tracking-widest text-muted">
                {STATUS_FILTERS.find((f) => f.value === s)?.label}
              </span>
            </button>
          ))}
        </div>
        {impact && impactCol && (
          <div className="text-right">
            <p className="text-[11px] uppercase tracking-widest text-muted">
              Impact — colonne {impactCol}
            </p>
            <p className={`whitespace-nowrap font-mono text-3xl ${
              impact.delta > 0 ? "text-pos" : impact.delta < 0 ? "text-neg" : ""}`}>
              {fmtSigned(impact.delta)}{moneySuffix(impactCol)}
            </p>
            <p className="font-mono text-[11px] text-muted">
              {fmtNum(summary.pct_touched)} % des lignes touchées
            </p>
          </div>
        )}
      </div>

      {/* ---- impact par groupe ---------------------------------------- */}
      {groups.length > 1 && impactCol && (
        <div className="mt-6 flex flex-wrap gap-x-6 gap-y-1 border-t border-rule pt-3">
          {summary.by_group.map((g) => (
            <button key={g.group} type="button"
              onClick={() => setGroup(group === g.group ? "" : g.group)}
              className={`font-mono text-[11px] ${group === g.group ? "underline" : ""} ${
                (g.delta_by_column[impactCol] ?? 0) === 0 ? "text-muted" : ""}`}>
              {g.group}
              <span className={`ml-2 ${
                (g.delta_by_column[impactCol] ?? 0) > 0 ? "text-pos"
                  : (g.delta_by_column[impactCol] ?? 0) < 0 ? "text-neg" : ""}`}>
                {fmtSigned(g.delta_by_column[impactCol] ?? 0)}
              </span>
            </button>
          ))}
        </div>
      )}

      {/* ---- synthèse IA / règles ---------------------------------------- */}
      <SummaryPanel key={sessionId} sessionId={sessionId} />

      {/* ---- filtres ---------------------------------------------------- */}
      <div className="mt-6 flex flex-wrap items-center gap-2 border-y border-rule py-2 font-mono text-[11px] uppercase tracking-wider">
        {STATUS_FILTERS.map((f) => (
          <button key={f.value} type="button"
            onClick={() => setStatus(f.value)}
            className={`px-2 py-0.5 ${status === f.value ? "border border-ink" : "text-muted hover:text-ink"}`}>
            {f.label}
          </button>
        ))}
        {groups.length > 0 && (
          <select value={group} onChange={(e) => setGroup(e.target.value)}
            className="ml-4 border-l border-rule bg-paper pl-4 text-[11px] uppercase">
            <option value="">Lot : tous</option>
            {groups.map((g) => (
              <option key={g} value={g}>{g}</option>
            ))}
          </select>
        )}
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Rechercher un poste…"
          className="ml-auto w-56 bg-transparent text-right text-[12px] normal-case tracking-normal placeholder:text-rule focus:outline-none"
        />
      </div>

      {/* ---- tableau ---------------------------------------------------- */}
      {rowsError ? (
        <p className="py-6 text-center text-sm text-neg">{rowsError}</p>
      ) : (
        <DiffTable rows={rows} columns={columns}
          numericColumns={numericColumns} totalCol={totalCol} />
      )}
      <div className="flex items-center justify-between py-3 text-[11px] text-muted">
        <span className="font-mono">
          {rows.length} / {total} ligne{total > 1 ? "s" : ""} affichée{rows.length > 1 ? "s" : ""}
        </span>
        {rows.length < total && (
          <button type="button" onClick={loadMore} disabled={loading}
            className="border border-rule px-3 py-1 font-mono uppercase tracking-wider hover:border-ink disabled:opacity-50">
            {loading ? "Chargement…" : `Charger ${Math.min(PAGE, total - rows.length)} de plus`}
          </button>
        )}
      </div>

      {/* ---- anomalies + exports ---------------------------------------- */}
      <div className="mt-8 grid grid-cols-1 gap-10 md:grid-cols-[1fr_260px]">
        <div>
          <h2 className="font-serif text-lg">
            Anomalies détectées
            <span className="ml-2 font-mono text-sm text-muted">{anomalies.length}</span>
          </h2>
          {anomalies.length === 0 ? (
            <p className="mt-3 text-sm text-muted">Aucune anomalie détectée.</p>
          ) : (
            <ul className="mt-3 text-[13px]">
              {anomalies.map((a, i) => (
                <li key={i} className="flex gap-3 border-b border-rule py-2">
                  <span className={`mt-0.5 shrink-0 font-mono text-[10px] tracking-widest ${
                    a.severity === "error" ? "text-neg" : "text-mod"}`}>
                    {a.severity === "error" ? "ERREUR" : "ALERTE"}
                  </span>
                  <span className="font-mono text-[11px] text-muted">{a.side}</span>
                  <span>{a.message}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h2 className="font-serif text-lg">Exports</h2>
          <div className="mt-3 space-y-2">
            <a href={exportUrl(sessionId, "xlsx")} download
              className="block border border-ink px-3 py-2 font-mono text-[12px] uppercase tracking-wider hover:bg-ink hover:text-paper">
              ↓ Rapport Excel (.xlsx)
            </a>
            <a href={exportUrl(sessionId, "csv")} download
              className="block border border-rule px-3 py-2 font-mono text-[12px] uppercase tracking-wider text-muted hover:border-ink hover:text-ink">
              ↓ Écarts bruts (.csv)
            </a>
          </div>
          <p className="mt-4 text-[11px] leading-relaxed text-muted">
            Rapport Excel : onglets Synthèse, Écarts (avant → après) et
            Anomalies. CSV : une ligne par cellule modifiée.
          </p>
        </div>
      </div>
    </section>
  );
}
