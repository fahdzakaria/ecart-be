"use client";

import type { RowDiffDto, Status } from "@/lib/api";
import { fmtCell, fmtNum, fmtSigned } from "@/lib/format";

const STATUS_META: Record<Status, { label: string; text: string; bg: string }> = {
  added: { label: "AJOUTÉ", text: "text-pos", bg: "bg-pos-bg" },
  removed: { label: "SUPPRIMÉ", text: "text-neg", bg: "bg-neg-bg" },
  modified: { label: "MODIFIÉ", text: "text-mod", bg: "bg-mod-bg" },
  unchanged: { label: "—", text: "text-muted", bg: "" },
};

type Props = {
  rows: RowDiffDto[];
  columns: string[];
  numericColumns: string[];
  totalCol: string | null;
};

function deltaFor(row: RowDiffDto, totalCol: string | null): number | null {
  if (!totalCol) return null;
  if (row.status === "modified") {
    return row.changes.find((c) => c.column === totalCol)?.delta ?? 0;
  }
  const value = row.data[totalCol];
  if (typeof value !== "number") return null;
  if (row.status === "added") return value;
  if (row.status === "removed") return -value;
  return null;
}

export default function DiffTable({ rows, columns, numericColumns, totalCol }: Props) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-[13px]">
        <thead>
          <tr className="text-left text-[10px] uppercase tracking-widest text-muted">
            <th className="border-b border-ink py-2 pr-3 font-normal">Écart</th>
            {columns.map((c) => (
              <th key={c}
                className={`whitespace-nowrap border-b border-ink py-2 pr-3 font-normal ${
                  numericColumns.includes(c) ? "text-right" : ""}`}>
                {c}
              </th>
            ))}
            {totalCol && (
              <th className="border-b border-ink py-2 text-right font-normal">Δ</th>
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            const meta = STATUS_META[row.status];
            const changed = new Map(row.changes.map((c) => [c.column, c]));
            const delta = deltaFor(row, totalCol);
            return (
              <tr key={`${row.key}-${i}`} className={meta.bg}>
                <td className="whitespace-nowrap border-b border-rule py-1.5 pr-3">
                  <span className={`font-mono text-[10px] tracking-widest ${meta.text}`}>
                    {meta.label}
                  </span>
                  {row.match_method === "fuzzy" && (
                    <span className="ml-1 font-mono text-[10px] text-muted"
                      title={`Rapproché par libellé (${Math.round(row.similarity ?? 0)} %)`}>
                      ≈{Math.round(row.similarity ?? 0)} %
                    </span>
                  )}
                </td>
                {columns.map((col) => {
                  const change = changed.get(col);
                  const numeric = numericColumns.includes(col);
                  if (change) {
                    return (
                      <td key={col}
                        className={`border-b border-rule py-1 pr-3 font-mono ${numeric ? "text-right" : ""}`}
                        title={change.delta_pct != null ? `${fmtSigned(change.delta)} (${fmtSigned(change.delta_pct)} %)` : undefined}>
                        <span className="block text-[11px] text-muted line-through decoration-neg/40">
                          {fmtCell(change.before)}
                        </span>
                        <span className="block font-medium">{fmtCell(change.after)}</span>
                      </td>
                    );
                  }
                  return (
                    <td key={col}
                      className={`border-b border-rule py-1.5 pr-3 ${
                        numeric ? "whitespace-nowrap text-right font-mono" : ""} ${
                        row.status === "removed" ? "text-muted" : ""}`}>
                      {fmtCell(row.data[col])}
                    </td>
                  );
                })}
                {totalCol && (
                  <td className={`whitespace-nowrap border-b border-rule py-1.5 text-right font-mono ${
                    delta == null || delta === 0 ? "text-muted"
                      : delta > 0 ? "text-pos" : "text-neg"}`}>
                    {delta == null ? "" : delta === 0 ? "0" : fmtSigned(delta)}
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
      {rows.length === 0 && (
        <p className="border-b border-rule py-6 text-center text-sm text-muted">
          Aucune ligne ne correspond aux filtres.
        </p>
      )}
    </div>
  );
}
