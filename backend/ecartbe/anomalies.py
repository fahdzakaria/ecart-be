"""Détection d'anomalies par règles métier — aucune IA ici, résultats
déterministes et justifiables devant un ingénieur.
"""

import statistics

import pandas as pd

from .models import Anomaly
from .normalize import key_part, norm_text, to_number
from .report import fmt_num

_MISMATCH_TOL = 0.02  # tolérance d'arrondi au centime sur Q × PU = Total
_OUTLIER_SIGMA = 3.0
_OUTLIER_MIN_N = 8  # en dessous, un écart-type n'a pas de sens


def detect_anomalies(
    df: pd.DataFrame,
    roles: dict[str, str],
    key_cols: list[str],
    side: str,
    numeric_columns: list[str],
) -> list[Anomaly]:
    anomalies: list[Anomaly] = []
    recs = df.to_dict("records")  # accès pandas ligne à ligne trop lent
    label_col = roles.get("label")
    key_cols = [c for c in key_cols if c in df.columns]

    def row_label(i: int) -> str | None:
        if label_col and label_col in df.columns:
            return norm_text(recs[i].get(label_col)) or None
        return None

    def row_key(i: int) -> str:
        return "|".join(key_part(recs[i].get(c)) for c in key_cols)

    # --- doublons de clé ----------------------------------------------------
    seen: dict[str, int] = {}
    for i in range(len(recs)):
        k = row_key(i)
        if not k.strip("|"):
            continue
        if k in seen:
            anomalies.append(Anomaly(
                type="duplicate_key", severity="error", side=side,
                column=", ".join(key_cols), row_index=i, key=k,
                message=f"Clé « {k} » en double (déjà vue ligne {seen[k] + 1}).",
            ))
        else:
            seen[k] = i

    # --- cellules vides sur colonnes critiques ------------------------------
    critical = [c for c in dict.fromkeys(
        key_cols + [roles.get(r) for r in ("label", "quantity", "unit_price", "total")]
    ) if c and c in df.columns]
    for col in critical:
        for i, rec in enumerate(recs):
            if norm_text(rec.get(col)) == "":
                anomalies.append(Anomaly(
                    type="empty_critical", severity="warning", side=side,
                    column=col, row_index=i, key=row_key(i) or None,
                    message=f"« {col} » vide"
                            + (f" ({row_label(i)})" if row_label(i) else "") + ".",
                ))

    # --- valeurs négatives et aberrantes (écart-type) -----------------------
    value_cols = [roles.get(r) for r in ("quantity", "unit_price", "total")]
    value_cols = [c for c in value_cols if c and c in numeric_columns]
    for col in value_cols:
        values = [(i, to_number(rec.get(col))) for i, rec in enumerate(recs)]
        values = [(i, v) for i, v in values if v is not None]
        for i, v in values:
            if v < 0:
                anomalies.append(Anomaly(
                    type="negative", severity="warning", side=side,
                    column=col, row_index=i, key=row_key(i) or None,
                    message=f"Valeur négative en « {col} » : {fmt_num(v)}.",
                ))
        if len(values) >= _OUTLIER_MIN_N:
            nums = [v for _, v in values]
            mean, std = statistics.fmean(nums), statistics.pstdev(nums)
            if std > 0:
                for i, v in values:
                    if abs(v - mean) > _OUTLIER_SIGMA * std:
                        anomalies.append(Anomaly(
                            type="outlier", severity="warning", side=side,
                            column=col, row_index=i, key=row_key(i) or None,
                            message=(f"Valeur atypique en « {col} » : {fmt_num(v)} "
                                     f"(moyenne {fmt_num(round(mean, 2))}, "
                                     f"> {_OUTLIER_SIGMA:g}σ) — unité à vérifier."),
                        ))

    # --- incohérence Quantité × PU ≠ Total ----------------------------------
    q, pu, t = (roles.get("quantity"), roles.get("unit_price"), roles.get("total"))
    if all(c and c in df.columns for c in (q, pu, t)):
        for i, rec in enumerate(recs):
            vq, vp, vt = to_number(rec.get(q)), to_number(rec.get(pu)), to_number(rec.get(t))
            if None in (vq, vp, vt):
                continue
            if abs(vq * vp - vt) > _MISMATCH_TOL:
                anomalies.append(Anomaly(
                    type="total_mismatch", severity="error", side=side,
                    column=t, row_index=i, key=row_key(i) or None,
                    message=(f"Incohérence : {fmt_num(vq)} × {fmt_num(vp)} "
                             f"= {fmt_num(round(vq * vp, 2))} "
                             f"mais « {t} » vaut {fmt_num(vt)}"
                             + (f" ({row_label(i)})" if row_label(i) else "") + "."),
                ))

    return anomalies
