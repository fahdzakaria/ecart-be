"use client";

import { useState } from "react";
import type { SidePayload } from "@/lib/api";
import { fmtCell } from "@/lib/format";

type Props = {
  badge: "A" | "B";
  side: SidePayload;
  busy: boolean;
  onSheet: (sheet: string) => void;
  onHeaderRow: (headerRow: number) => void;
};

export default function FileCard({ badge, side, busy, onSheet, onHeaderRow }: Props) {
  const [showPreview, setShowPreview] = useState(false);

  return (
    <div className="border border-rule bg-white/40 px-4 py-3">
      <div className="flex items-center gap-3">
        <span className="flex h-6 w-6 shrink-0 items-center justify-center border border-ink font-mono text-xs">
          {badge}
        </span>
        <div className="min-w-0">
          <p className="truncate font-mono text-sm">{side.filename}</p>
          <p className="text-[11px] text-muted">
            {side.row_count} lignes · {side.columns.length} colonnes
          </p>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs">
        {side.sheets.length > 1 && (
          <label className="flex items-center gap-2">
            <span className="text-muted">Feuille</span>
            <select
              value={side.sheet ?? ""}
              disabled={busy}
              onChange={(e) => onSheet(e.target.value)}
              className="border border-rule bg-paper px-1 py-0.5 font-mono text-xs"
            >
              {side.sheets.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </label>
        )}
        <label className="flex items-center gap-2">
          <span className="text-muted">En-têtes ligne</span>
          <input
            type="number"
            min={1}
            max={50}
            value={side.header_row + 1}
            disabled={busy}
            onChange={(e) => {
              const line = Number(e.target.value);
              if (line >= 1) onHeaderRow(line - 1);
            }}
            className="w-14 border border-rule bg-paper px-1 py-0.5 font-mono text-xs"
          />
          <span className="text-muted">(détectée automatiquement)</span>
        </label>
        <button
          type="button"
          onClick={() => setShowPreview((v) => !v)}
          className="ml-auto font-mono text-[11px] uppercase tracking-wider text-muted hover:text-ink"
        >
          {showPreview ? "Masquer l'aperçu" : "Aperçu"}
        </button>
      </div>

      {showPreview && (
        <div className="mt-3 overflow-x-auto border-t border-rule pt-2">
          <table className="w-full text-[11px]">
            <thead>
              <tr>
                {side.columns.map((c) => (
                  <th key={c} className="whitespace-nowrap border-b border-rule py-1 pr-3 text-left font-mono font-normal text-muted">
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {side.preview.map((row, i) => (
                <tr key={i}>
                  {side.columns.map((c) => (
                    <td key={c} className="whitespace-nowrap py-0.5 pr-3">
                      {fmtCell(row[c])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
