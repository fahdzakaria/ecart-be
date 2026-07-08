import pytest

from ecartbe import compare_tables, map_columns

COLS = ["N° poste", "Désignation", "Quantité"]


def _compare(table_from, rows_a, rows_b, cols_a=COLS, cols_b=COLS, **kwargs):
    a = table_from(cols_a, rows_a)
    b = table_from(cols_b, rows_b)
    return compare_tables(a, b, map_columns(a, b), ["N° poste"], **kwargs)


def test_lignes_reordonnees_sans_ecart(table_from):
    rows = [["1", "Béton", 10], ["2", "Acier", 20], ["3", "Coffrage", 30]]
    result = _compare(table_from, rows, list(reversed(rows)))
    assert result.counts == {"added": 0, "removed": 0, "modified": 0, "unchanged": 3}
    assert result.pct_touched == 0.0


def test_ajout_suppression_modification(table_from):
    result = _compare(
        table_from,
        [["1", "Béton", 10], ["2", "Acier", 20], ["3", "Coffrage", 30]],
        [["3", "Coffrage", 30], ["1", "Béton", 12], ["4", "Enduit", 5]],
    )
    assert result.counts == {"added": 1, "removed": 1, "modified": 1, "unchanged": 1}
    modified = next(r for r in result.rows if r.status == "modified")
    change = modified.changes[0]
    assert (change.column, change.before, change.after) == ("Quantité", 10, 12)
    assert change.delta == 2
    assert change.delta_pct == 20.0
    assert next(r for r in result.rows if r.status == "added").key == "4"
    assert next(r for r in result.rows if r.status == "removed").key == "2"


def test_rapprochement_flou_seuil_reglable(table_from):
    rows_a = [["1", "Poutre BA niveau 1", 10]]
    rows_b = [["1bis", "Poutres BA niveau 1", 10]]  # renuméroté + reformulé
    souple = _compare(table_from, rows_a, rows_b, fuzzy_threshold=85)
    assert souple.counts["modified"] == 1
    matched = souple.rows[0]
    assert matched.match_method == "fuzzy"
    assert matched.similarity >= 85
    # au seuil maximal, le rapprochement flou ne s'applique plus
    strict = _compare(table_from, rows_a, rows_b, fuzzy_threshold=100)
    assert strict.counts["added"] == 1 and strict.counts["removed"] == 1


def test_doublon_de_cle_apparie_puis_excedent(table_from):
    result = _compare(
        table_from,
        [["1", "Béton", 10]],
        [["1", "Béton", 10], ["1", "Béton", 10]],
    )
    assert result.counts["unchanged"] == 1
    assert result.counts["added"] == 1  # l'occurrence excédentaire
    assert any(a.type == "duplicate_key" and a.side == "B" for a in result.anomalies)


def test_accents_et_casse_ne_sont_pas_des_ecarts(table_from):
    result = _compare(
        table_from,
        [["1", "Beton arme", 10]],
        [["1", "Béton armé", 10]],
    )
    assert result.counts["unchanged"] == 1


def test_agregats_par_groupe(table_from):
    cols = ["Lot", "N° poste", "Désignation", "Total"]
    a = table_from(cols, [["GO", "1", "Béton", 1000.0],
                          ["GO", "2", "Acier", 500.0],
                          ["VRD", "3", "Tranchée", 200.0]])
    b = table_from(cols, [["GO", "1", "Béton", 1300.0],
                          ["VRD", "3", "Tranchée", 200.0],
                          ["VRD", "4", "Regard", 150.0]])
    result = compare_tables(a, b, map_columns(a, b), ["N° poste"])
    assert result.impact_by_column["Total"] == {
        "before": 1700.0, "after": 1650.0, "delta": -50.0}
    groups = {g.group: g for g in result.by_group}
    assert groups["GO"].delta_by_column["Total"] == -200.0  # +300 modif, -500 suppr
    assert groups["VRD"].delta_by_column["Total"] == 150.0
    assert groups["GO"].counts["removed"] == 1
    assert result.pct_touched == pytest.approx(75.0)


def test_cle_manquante_erreur_claire(table_from):
    a = table_from(COLS, [["1", "Béton", 10]])
    b = table_from(COLS, [["1", "Béton", 10]])
    with pytest.raises(ValueError, match="colonne-clé"):
        compare_tables(a, b, map_columns(a, b), [])
