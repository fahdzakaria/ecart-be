"""Exports du résultat de comparaison : rapport Excel stylé et CSV brut.

Le rapport Excel vise un lecteur BTP : onglet Synthèse (chiffres clés,
impact par lot), onglet Écarts (une ligne par poste, code couleur
vert/rouge/ambre, « avant → après » dans les cellules modifiées),
onglet Anomalies. Aucune formule n'est écrite — valeurs uniquement.
"""

import csv
import io
import re
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .models import ADDED, MODIFIED, REMOVED, UNCHANGED, CompareResult
from .normalize import to_number

_INK = "1C1B18"
_MUTED = "6E6A61"
_GREEN, _GREEN_BG = "2F6B46", "DFF0E3"
_RED, _RED_BG = "A3332E", "F8E4E2"
_AMBER, _AMBER_BG = "8A6D1F", "F5EFDD"
_RULE = Side(style="thin", color="D8D5CC")

_STATUS_FR = {ADDED: "Ajouté", REMOVED: "Supprimé",
              MODIFIED: "Modifié", UNCHANGED: "Inchangé"}
_STATUS_STYLE = {ADDED: (_GREEN, _GREEN_BG), REMOVED: (_RED, _RED_BG),
                 MODIFIED: (_AMBER, _AMBER_BG), UNCHANGED: (None, None)}
_STATUS_ORDER = {ADDED: 0, REMOVED: 1, MODIFIED: 2, UNCHANGED: 3}


def fmt_num(value: float) -> str:
    """1234.5 -> « 1 234,50 » ; entiers sans décimales."""
    if value == int(value):
        text = f"{int(value):,}"
    else:
        text = f"{value:,.2f}"
    return text.replace(",", " ").replace(".", ",")


def _natural(key: str):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", key)]


def _sorted_rows(result: CompareResult, include_unchanged: bool = True):
    rows = [r for r in result.rows
            if include_unchanged or r.status != UNCHANGED]
    return sorted(rows, key=lambda r: (_STATUS_ORDER[r.status], _natural(r.key)))


# --------------------------------------------------------------------------
# Rapport Excel
# --------------------------------------------------------------------------

def build_xlsx(result: CompareResult, meta: dict) -> bytes:
    wb = Workbook()
    _sheet_synthese(wb.active, result, meta)
    _sheet_ecarts(wb.create_sheet("Écarts"), result)
    _sheet_anomalies(wb.create_sheet("Anomalies"), result)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _title(ws, cell: str, text: str, size: int = 11) -> None:
    ws[cell] = text
    ws[cell].font = Font(bold=True, size=size, color=_INK)


def _header_row(ws, row: int, headers: list[str]) -> None:
    for j, h in enumerate(headers, start=1):
        c = ws.cell(row=row, column=j, value=h)
        c.font = Font(bold=True, size=9, color=_MUTED)
        c.border = Border(bottom=Side(style="thin", color=_INK))


def _sheet_synthese(ws, result: CompareResult, meta: dict) -> None:
    ws.title = "Synthèse"
    _title(ws, "A1", "ÉcartBE — Rapport de comparaison", size=14)
    ws["A2"] = (f"Fichier A : {meta.get('filename_a', '?')}"
                + (f" · feuille « {meta['sheet_a']} »" if meta.get("sheet_a") else ""))
    ws["A3"] = (f"Fichier B : {meta.get('filename_b', '?')}"
                + (f" · feuille « {meta['sheet_b']} »" if meta.get("sheet_b") else ""))
    ws["A4"] = ("Généré le "
                + datetime.now(timezone.utc).astimezone().strftime("%d/%m/%Y à %H:%M")
                + f" · {result.pct_touched} % des lignes touchées")
    for cell in ("A2", "A3", "A4"):
        ws[cell].font = Font(size=10, color=_MUTED)

    _title(ws, "A6", "Écarts")
    _header_row(ws, 7, ["Ajoutés", "Supprimés", "Modifiés", "Inchangés"])
    for j, (status, color) in enumerate(
            [(ADDED, _GREEN), (REMOVED, _RED), (MODIFIED, _AMBER),
             (UNCHANGED, _MUTED)], start=1):
        c = ws.cell(row=8, column=j, value=result.counts[status])
        c.font = Font(bold=True, size=13, color=color)

    row = 10
    _title(ws, f"A{row}", "Impact par colonne numérique")
    _header_row(ws, row + 1, ["Colonne", "Avant", "Après", "Delta"])
    for i, (col, imp) in enumerate(result.impact_by_column.items()):
        r = row + 2 + i
        ws.cell(row=r, column=1, value=col)
        for j, k in enumerate(("before", "after", "delta"), start=2):
            c = ws.cell(row=r, column=j, value=imp[k])
            c.number_format = "#,##0.00"
            if k == "delta" and imp[k]:
                c.font = Font(color=_GREEN if imp[k] > 0 else _RED, bold=True)

    row += 3 + len(result.impact_by_column)
    if result.by_group:
        _title(ws, f"A{row}", "Impact par groupe")
        numeric_cols = list(result.by_group[0].delta_by_column)
        _header_row(ws, row + 1,
                    ["Groupe", "Ajoutés", "Supprimés", "Modifiés"]
                    + [f"Δ {c}" for c in numeric_cols])
        for i, g in enumerate(result.by_group):
            r = row + 2 + i
            ws.cell(row=r, column=1, value=g.group)
            ws.cell(row=r, column=2, value=g.counts[ADDED])
            ws.cell(row=r, column=3, value=g.counts[REMOVED])
            ws.cell(row=r, column=4, value=g.counts[MODIFIED])
            for j, col in enumerate(numeric_cols, start=5):
                c = ws.cell(row=r, column=j, value=g.delta_by_column[col])
                c.number_format = "#,##0.00"

    for col, width in (("A", 38), ("B", 14), ("C", 14), ("D", 14), ("E", 14),
                       ("F", 14), ("G", 14)):
        ws.column_dimensions[col].width = width


def _sheet_ecarts(ws, result: CompareResult) -> None:
    data_cols = list(result.rows[0].data) if result.rows else []
    headers = ["Écart", "Clé"] + data_cols + ["Détail des modifications"]
    _header_row(ws, 1, headers)

    for i, r in enumerate(_sorted_rows(result), start=2):
        color, bg = _STATUS_STYLE[r.status]
        fill = PatternFill("solid", fgColor=bg) if bg else None
        changed = {c.column: c for c in r.changes}

        c0 = ws.cell(row=i, column=1, value=_STATUS_FR[r.status])
        if color:
            c0.font = Font(bold=True, size=9, color=color)
        ws.cell(row=i, column=2, value=r.key)

        for j, col in enumerate(data_cols, start=3):
            change = changed.get(col)
            if change is not None:
                before = (fmt_num(v) if (v := to_number(change.before)) is not None
                          else str(change.before or "—"))
                after = (fmt_num(v) if (v := to_number(change.after)) is not None
                         else str(change.after or "—"))
                c = ws.cell(row=i, column=j, value=f"{before} → {after}")
                c.font = Font(color=_AMBER, bold=True, size=10)
            else:
                c = ws.cell(row=i, column=j, value=r.data.get(col))
                if isinstance(r.data.get(col), float):
                    c.number_format = "#,##0.00"

        details = "; ".join(
            f"{c.column} : {c.delta:+g}" + (f" ({c.delta_pct:+.1f} %)" if c.delta_pct is not None else "")
            for c in r.changes if c.delta is not None)
        if r.match_method == "fuzzy":
            details = (f"rapproché par libellé ({r.similarity:.0f} %)"
                       + (" ; " + details if details else ""))
        ws.cell(row=i, column=len(headers), value=details or None)

        for j in range(1, len(headers) + 1):
            cell = ws.cell(row=i, column=j)
            cell.border = Border(bottom=_RULE)
            if fill:
                cell.fill = fill

    widths = [11, 10] + [18] * len(data_cols) + [40]
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "A2"
    if result.rows:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(result.rows) + 1}"


def _sheet_anomalies(ws, result: CompareResult) -> None:
    _header_row(ws, 1, ["Sévérité", "Type", "Fichier", "Clé", "Colonne", "Message"])
    severities = {"error": ("ERREUR", _RED, _RED_BG),
                  "warning": ("Alerte", _AMBER, None)}
    ordered = sorted(result.anomalies, key=lambda a: (a.severity != "error", a.side))
    for i, a in enumerate(ordered, start=2):
        label, color, bg = severities.get(a.severity, (a.severity, _INK, None))
        c = ws.cell(row=i, column=1, value=label)
        c.font = Font(bold=True, size=9, color=color)
        ws.cell(row=i, column=2, value=a.type)
        ws.cell(row=i, column=3, value=a.side)
        ws.cell(row=i, column=4, value=a.key)
        ws.cell(row=i, column=5, value=a.column)
        ws.cell(row=i, column=6, value=a.message)
        for j in range(1, 7):
            cell = ws.cell(row=i, column=j)
            cell.border = Border(bottom=_RULE)
            if bg:
                cell.fill = PatternFill("solid", fgColor=bg)
    for col, w in (("A", 10), ("B", 16), ("C", 8), ("D", 10), ("E", 16), ("F", 90)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"


# --------------------------------------------------------------------------
# CSV brut des écarts
# --------------------------------------------------------------------------

def build_csv(result: CompareResult, label_col: str | None = None) -> bytes:
    """Une ligne par modification de cellule ; les ajouts/suppressions
    tiennent sur une ligne. Point-virgule + BOM : s'ouvre dans Excel FR."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["statut", "cle", "libelle", "colonne",
                     "avant", "apres", "delta", "delta_pct"])
    for r in _sorted_rows(result, include_unchanged=False):
        label = r.data.get(label_col, "") if label_col else ""
        if r.status == MODIFIED:
            for c in r.changes:
                writer.writerow([_STATUS_FR[r.status], r.key, label, c.column,
                                 c.before, c.after, c.delta, c.delta_pct])
        else:
            writer.writerow([_STATUS_FR[r.status], r.key, label,
                             "", "", "", "", ""])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
