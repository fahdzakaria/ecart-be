"""Rapprochement des lignes et calcul des écarts entre deux tableaux.

Stratégie : appariement exact sur la ou les colonnes-clés, puis
rapprochement flou sur le libellé pour les lignes restantes (postes
renumérotés ou reformulés). L'ordre des lignes est sans importance.

Performance : les DataFrames sont convertis en listes de dicts dès
l'entrée — l'accès pandas ligne à ligne (iloc/iterrows) est ~50× trop
lent pour tenir 100 000 lignes.
"""

from collections import defaultdict

from rapidfuzz import fuzz

from .anomalies import detect_anomalies
from .models import (ADDED, MODIFIED, REMOVED, UNCHANGED, CellChange,
                     CompareResult, GroupImpact, MappingResult, RowDiff)
from .normalize import key_part, norm_label, norm_text, to_number

_TOL = 1e-9
# garde-fou : au-delà, le rapprochement flou O(n×m) coûterait trop cher
_FUZZY_MAX_PAIRS = 250_000


def compare_tables(
    table_a,
    table_b,
    mapping: MappingResult,
    key_cols: list[str],
    *,
    fuzzy_threshold: float = 85.0,
    label_col: str | None = None,
    group_col: str | None = None,
) -> CompareResult:
    """Compare deux LoadedTable. `key_cols`, `label_col` et `group_col`
    sont exprimés dans le namespace du fichier A (gauche)."""
    if not key_cols:
        raise ValueError("Au moins une colonne-clé est requise.")
    if label_col is None:
        label_col = mapping.roles.get("label")
    if group_col is None:
        group_col = mapping.roles.get("group")
    mapped_left = {m.left for m in mapping.mappings}
    if group_col and group_col not in mapped_left:
        group_col = None  # groupe absent d'un des deux fichiers

    mapped_cols = [m.left for m in mapping.mappings]
    rename = {m.right: m.left for m in mapping.mappings}
    df_b = table_b.df.rename(columns=rename)
    numeric_b = {rename.get(c, c) for c in table_b.numeric_columns}

    missing = [k for k in key_cols
               if k not in table_a.df.columns or k not in df_b.columns]
    if missing:
        raise ValueError(f"Colonne(s)-clé absente(s) du mapping : {missing}")

    recs_a = table_a.df.to_dict("records")
    recs_b = df_b.to_dict("records")
    keys_a = _row_keys(recs_a, key_cols)
    keys_b = _row_keys(recs_b, key_cols)

    # --- passe 1 : appariement exact par clé (ordre des lignes ignoré) ----
    by_key_a: dict[str, list[int]] = defaultdict(list)
    by_key_b: dict[str, list[int]] = defaultdict(list)
    for i, k in enumerate(keys_a):
        by_key_a[k].append(i)
    for j, k in enumerate(keys_b):
        by_key_b[k].append(j)

    pairs: list[tuple[int, int, str, float]] = []  # (ia, ib, méthode, score)
    rest_a: list[int] = []
    rest_b: list[int] = []
    for k in list(by_key_a) + [k for k in by_key_b if k not in by_key_a]:
        ia, ib = by_key_a.get(k, []), by_key_b.get(k, [])
        if k == "":  # clé vide : uniquement candidat au rapprochement flou
            rest_a += ia
            rest_b += ib
            continue
        for i, j in zip(ia, ib):
            pairs.append((i, j, "key", 100.0))
        rest_a += ia[len(ib):]
        rest_b += ib[len(ia):]

    # --- passe 2 : rapprochement flou des restants sur le libellé ---------
    if label_col and label_col in mapped_left and rest_a and rest_b \
            and len(rest_a) * len(rest_b) <= _FUZZY_MAX_PAIRS:
        candidates = []
        for i in rest_a:
            la = norm_label(recs_a[i].get(label_col))
            if not la:
                continue
            for j in rest_b:
                lb = norm_label(recs_b[j].get(label_col))
                if not lb:
                    continue
                score = fuzz.token_set_ratio(la, lb)
                if score >= fuzzy_threshold:
                    candidates.append((score, i, j))
        taken_a: set[int] = set()
        taken_b: set[int] = set()
        for score, i, j in sorted(candidates, reverse=True):
            if i not in taken_a and j not in taken_b:
                pairs.append((i, j, "fuzzy", float(score)))
                taken_a.add(i)
                taken_b.add(j)
        rest_a = [i for i in rest_a if i not in taken_a]
        rest_b = [j for j in rest_b if j not in taken_b]

    # --- construction des écarts ------------------------------------------
    rows: list[RowDiff] = []
    for i, j, method, score in pairs:
        changes = _diff_pair(recs_a[i], recs_b[j], mapped_cols)
        rows.append(RowDiff(
            status=MODIFIED if changes else UNCHANGED,
            key=keys_a[i] or keys_b[j],
            index_a=i, index_b=j,
            data=_snapshot(recs_b[j], mapped_cols),
            changes=changes,
            match_method=method,
            similarity=None if method == "key" else score,
        ))
    for i in rest_a:
        rows.append(RowDiff(status=REMOVED, key=keys_a[i], index_a=i,
                            index_b=None, data=_snapshot(recs_a[i], mapped_cols)))
    for j in rest_b:
        rows.append(RowDiff(status=ADDED, key=keys_b[j], index_a=None,
                            index_b=j, data=_snapshot(recs_b[j], mapped_cols)))

    counts = {s: 0 for s in (ADDED, REMOVED, MODIFIED, UNCHANGED)}
    for r in rows:
        counts[r.status] += 1
    touched = counts[ADDED] + counts[REMOVED] + counts[MODIFIED]
    pct_touched = round(100 * touched / len(rows), 1) if rows else 0.0

    numeric_cols = [c for c in mapped_cols
                    if c in table_a.numeric_columns or c in numeric_b]
    impact, by_group = _aggregate(rows, recs_a, recs_b, numeric_cols, group_col)

    # --- anomalies sur chaque fichier (règles, pas d'IA) -------------------
    anomalies = (
        detect_anomalies(table_a.df, mapping.roles, key_cols, "A",
                         table_a.numeric_columns)
        + detect_anomalies(df_b, mapping.roles, key_cols, "B", list(numeric_b))
    )

    return CompareResult(rows=rows, counts=counts, pct_touched=pct_touched,
                         impact_by_column=impact, by_group=by_group,
                         anomalies=anomalies)


def _row_keys(recs: list[dict], key_cols: list[str]) -> list[str]:
    keys = []
    for rec in recs:
        parts = [key_part(rec.get(c)) for c in key_cols]
        keys.append("|".join(parts) if any(parts) else "")
    return keys


def _diff_pair(rec_a: dict, rec_b: dict, columns: list[str]) -> list[CellChange]:
    changes = []
    for col in columns:
        va, vb = rec_a.get(col), rec_b.get(col)
        if va is vb or va == vb:  # court-circuit : l'immense majorité des cellules
            continue
        na, nb = to_number(va), to_number(vb)
        if na is not None and nb is not None:
            if abs(na - nb) > _TOL:
                changes.append(CellChange(
                    column=col, before=va, after=vb, delta=round(nb - na, 6),
                    delta_pct=round(100 * (nb - na) / na, 2) if abs(na) > _TOL else None,
                ))
        else:
            # textes : les écarts d'accents/casse/espaces ne comptent pas
            if norm_label(va) != norm_label(vb):
                changes.append(CellChange(column=col, before=va, after=vb))
    return changes


def _clean(value):
    if isinstance(value, float) and value != value:  # NaN
        return None
    return value


def _snapshot(rec: dict, columns: list[str]) -> dict:
    return {c: _clean(rec.get(c)) for c in columns}


def _aggregate(rows, recs_a, recs_b, numeric_cols, group_col):
    """Impact par colonne numérique (avant/après/delta) et par groupe.

    Contributions par ligne : ajoutée -> +après, supprimée -> -avant,
    modifiée -> delta ; les lignes inchangées ne pèsent rien sur le delta.
    """
    impact = {c: {"before": 0.0, "after": 0.0, "delta": 0.0} for c in numeric_cols}
    groups: dict[str, GroupImpact] = {}

    def group_for(r: RowDiff) -> GroupImpact:
        if group_col:
            src = recs_b[r.index_b] if r.index_b is not None else recs_a[r.index_a]
            name = norm_text(src.get(group_col)) or "(sans groupe)"
        else:
            name = "(tout)"
        if name not in groups:
            groups[name] = GroupImpact(
                group=name,
                counts={s: 0 for s in (ADDED, REMOVED, MODIFIED, UNCHANGED)},
                delta_by_column={c: 0.0 for c in numeric_cols},
            )
        return groups[name]

    for r in rows:
        g = group_for(r)
        g.counts[r.status] += 1
        for col in numeric_cols:
            va = to_number(recs_a[r.index_a].get(col)) if r.index_a is not None else None
            vb = to_number(recs_b[r.index_b].get(col)) if r.index_b is not None else None
            before = va if r.status != ADDED and va is not None else 0.0
            after = vb if r.status != REMOVED and vb is not None else 0.0
            impact[col]["before"] += before
            impact[col]["after"] += after
            impact[col]["delta"] += after - before
            g.delta_by_column[col] += after - before

    for c in numeric_cols:
        for k in impact[c]:
            impact[c][k] = round(impact[c][k], 2)
    for g in groups.values():
        g.delta_by_column = {c: round(v, 2) for c, v in g.delta_by_column.items()}
    by_group = sorted(groups.values(), key=lambda g: g.group)
    return impact, by_group
