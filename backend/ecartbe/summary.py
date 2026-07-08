"""Synthèse des écarts : texte par règles et payload agrégé pour l'IA.

Choix de conception documenté : l'IA ne reçoit JAMAIS le contenu complet
des fichiers — uniquement les agrégats et un échantillon des écarts les
plus significatifs (confidentialité des données client + maîtrise du
coût). La synthèse « par règles » ci-dessous est le mode par défaut sans
clé API : déterministe, elle n'invente rien par construction.
"""

from .models import ADDED, MODIFIED, REMOVED, CompareResult, RowDiff
from .normalize import to_number
from .report import fmt_num

_TOP_GROUPS = 3
_TOP_CHANGES = 3
_SAMPLE_CHANGES = 12
_SAMPLE_ROWS = 6
_SAMPLE_ANOMALIES = 12


def _row_delta(row: RowDiff, total_col: str | None) -> float | None:
    """Contribution d'une ligne à la colonne total (même logique que l'UI)."""
    if not total_col:
        return None
    if row.status == MODIFIED:
        for c in row.changes:
            if c.column == total_col:
                return c.delta
        return 0.0
    value = to_number(row.data.get(total_col))
    if value is None:
        return None
    return value if row.status == ADDED else -value if row.status == REMOVED else None


def _label(row: RowDiff, label_col: str | None) -> str:
    text = str(row.data.get(label_col) or "").strip() if label_col else ""
    return f"{row.key} — {text}" if text else row.key


def _changes_detail(row: RowDiff, total_col: str | None) -> str:
    parts = []
    for c in row.changes:
        if c.column == total_col:
            continue
        b = fmt_num(v) if (v := to_number(c.before)) is not None else str(c.before or "—")
        a = fmt_num(v) if (v := to_number(c.after)) is not None else str(c.after or "—")
        parts.append(f"{c.column} {b} → {a}")
    return ", ".join(parts[:3])


def _signed(value: float) -> str:
    return ("+" if value >= 0 else "−") + fmt_num(abs(value))


def build_rules_summary(
    result: CompareResult,
    label_col: str | None = None,
    total_col: str | None = None,
) -> str:
    """Synthèse déterministe en français — aucun appel réseau."""
    c = result.counts
    paragraphs: list[str] = []

    paragraphs.append(
        f"Sur {len(result.rows)} lignes analysées : {c[MODIFIED]} modifiée"
        f"{'s' if c[MODIFIED] > 1 else ''}, {c[ADDED]} ajoutée"
        f"{'s' if c[ADDED] > 1 else ''}, {c[REMOVED]} supprimée"
        f"{'s' if c[REMOVED] > 1 else ''} — "
        f"{str(result.pct_touched).replace('.', ',')} % "
        "des lignes sont touchées."
    )

    impact = result.impact_by_column.get(total_col) if total_col else None
    if impact:
        sentence = (f"L'impact sur « {total_col} » est de {_signed(impact['delta'])} "
                    f"({fmt_num(impact['before'])} → {fmt_num(impact['after'])}")
        if impact["before"]:
            sentence += f", soit {_signed(round(100 * impact['delta'] / impact['before'], 1))} %"
        sentence += ")."
        movers = sorted(
            (g for g in result.by_group if g.group != "(tout)"
             and (g.delta_by_column.get(total_col) or 0) != 0),
            key=lambda g: -abs(g.delta_by_column[total_col]))[:_TOP_GROUPS]
        if movers:
            sentence += (" Principaux contributeurs : "
                         + " ; ".join(f"{g.group} ({_signed(g.delta_by_column[total_col])})"
                                      for g in movers) + ".")
        paragraphs.append(sentence)

    details: list[str] = []
    modified = [(r, _row_delta(r, total_col)) for r in result.rows if r.status == MODIFIED]
    modified.sort(key=lambda p: (-(abs(p[1]) if p[1] is not None else 0), p[0].key))
    if modified:
        tops = ", ".join(
            f"{_label(r, label_col)} ({_signed(d)}"
            + (f" ; {det}" if (det := _changes_detail(r, total_col)) else "") + ")"
            for r, d in modified[:_TOP_CHANGES] if d is not None)
        if tops:
            details.append(f"Plus fortes variations : {tops}.")
    added = [r for r in result.rows if r.status == ADDED]
    if added:
        details.append("Ajouts : " + ", ".join(_label(r, label_col) for r in added[:_TOP_CHANGES])
                       + ("…" if len(added) > _TOP_CHANGES else "") + ".")
    removed = [r for r in result.rows if r.status == REMOVED]
    if removed:
        details.append("Suppressions : " + ", ".join(_label(r, label_col) for r in removed[:_TOP_CHANGES])
                       + ("…" if len(removed) > _TOP_CHANGES else "") + ".")
    fuzzy = [r for r in result.rows if r.match_method == "fuzzy"]
    if fuzzy:
        details.append(f"{len(fuzzy)} poste{'s' if len(fuzzy) > 1 else ''} "
                       "rapproché(s) par libellé malgré un changement de numérotation.")
    if details:
        paragraphs.append(" ".join(details))

    errors = [a for a in result.anomalies if a.severity == "error"]
    warnings = [a for a in result.anomalies if a.severity == "warning"]
    if errors or warnings:
        sentence = ""
        if errors:
            sentence += (f"{len(errors)} erreur{'s' if len(errors) > 1 else ''} "
                         "à corriger avant diffusion : "
                         + " ".join(a.message for a in errors[:3]))
        if warnings:
            sentence += (f" {len(warnings)} alerte{'s' if len(warnings) > 1 else ''} "
                         "(valeurs atypiques ou cellules vides) à contrôler.")
        paragraphs.append(sentence.strip())
    else:
        paragraphs.append("Aucune anomalie détectée.")

    return "\n\n".join(paragraphs)


def build_ai_payload(result: CompareResult, meta: dict) -> dict:
    """Agrégats + échantillon des écarts majeurs — jamais les fichiers."""
    label_col = meta.get("label_col")
    total_col = meta.get("total_col")

    modified = [(r, _row_delta(r, total_col)) for r in result.rows if r.status == MODIFIED]
    modified.sort(key=lambda p: (-(abs(p[1]) if p[1] is not None else 0), p[0].key))

    def row_info(row: RowDiff, delta: float | None = None) -> dict:
        info: dict = {"cle": row.key, "libelle": _label(row, label_col)}
        if delta is not None:
            info["delta_total"] = delta
        detail = _changes_detail(row, total_col)
        if detail:
            info["modifications"] = detail
        return info

    return {
        "contexte": {
            "fichier_a": meta.get("filename_a"),
            "fichier_b": meta.get("filename_b"),
            "colonne_impact": total_col,
        },
        "compteurs": {**result.counts, "pct_lignes_touchees": result.pct_touched},
        "impact_par_colonne": result.impact_by_column,
        "groupes": [
            {"groupe": g.group, "compteurs": g.counts,
             "deltas": g.delta_by_column}
            for g in sorted(result.by_group,
                            key=lambda g: -abs(g.delta_by_column.get(total_col) or 0))[:8]
        ],
        "plus_fortes_variations": [row_info(r, d) for r, d in modified[:_SAMPLE_CHANGES]],
        "ajouts": [row_info(r, _row_delta(r, total_col))
                   for r in result.rows if r.status == ADDED][:_SAMPLE_ROWS],
        "suppressions": [row_info(r, _row_delta(r, total_col))
                         for r in result.rows if r.status == REMOVED][:_SAMPLE_ROWS],
        "anomalies": [
            {"severite": a.severity, "type": a.type, "message": a.message}
            for a in sorted(result.anomalies, key=lambda a: a.severity != "error")
        ][:_SAMPLE_ANOMALIES],
    }
