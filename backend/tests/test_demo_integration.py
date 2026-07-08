"""Test de bout en bout : les métrés de démo passés dans tout le moteur.

Les écarts injectés par ecartbe.demo sont contrôlés : on vérifie que le
moteur retrouve EXACTEMENT ce qui a été introduit — c'est aussi la garantie
que la démo montrée en entretien dit vrai.
"""

import pytest

from ecartbe import compare_tables, list_sheets, load_table, map_columns
from ecartbe.demo import generate


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    path_a, path_b = generate(tmp_path_factory.mktemp("demo"))
    table_a = load_table(path_a.read_bytes(), path_a.name)
    table_b = load_table(path_b.read_bytes(), path_b.name)
    mapping = map_columns(table_a, table_b)
    compared = compare_tables(table_a, table_b, mapping, ["N° poste"])
    return table_a, table_b, mapping, compared


def test_lecture_et_en_tetes(result, tmp_path):
    table_a, table_b, _, _ = result
    assert table_a.header_row == 3  # sous le titre fusionné et le sous-titre
    assert len(table_a.df) == 30
    assert len(table_b.df) == 32  # -2 supprimés, +3 ajoutés, +1 doublon
    a, _ = generate(tmp_path)
    assert list_sheets(a.read_bytes(), a.name) == ["Métré GO", "Hypothèses"]


def test_mapping_complet_malgre_renommage(result):
    _, _, mapping, _ = result
    assert len(mapping.mappings) == 7
    assert not mapping.unmapped_left and not mapping.unmapped_right
    methods = {m.left: m.method for m in mapping.mappings}
    assert methods["Quantité"] == "synonym"  # « Qté » côté B
    assert mapping.suggested_keys[0] == "N° poste"
    assert mapping.roles["group"] == "Lot"


def test_comptages_exacts(result):
    _, _, _, compared = result
    assert compared.counts == {"added": 4, "removed": 2,
                               "modified": 8, "unchanged": 20}


def test_poste_renumerote_retrouve_par_le_flou(result):
    _, _, _, compared = result
    fuzzy = [r for r in compared.rows if r.match_method == "fuzzy"]
    assert len(fuzzy) == 1
    assert fuzzy[0].key == "5.3"
    changed_cols = {c.column for c in fuzzy[0].changes}
    assert changed_cols == {"N° poste", "Désignation"}


def test_deltas_numeriques(result):
    _, _, _, compared = result
    by_key = {r.key: r for r in compared.rows}
    armatures = {c.column: c for c in by_key["2.5"].changes}
    assert armatures["PU"].delta == pytest.approx(0.07)
    assert armatures["PU"].delta_pct == pytest.approx(4.83, abs=0.01)
    assert armatures["Total"].delta == pytest.approx(574.0)


def test_impact_global_et_par_lot(result):
    _, _, _, compared = result
    assert compared.impact_by_column["Total"]["delta"] == pytest.approx(18726.5)
    groups = {g.group: g for g in compared.by_group}
    assert groups["02 Fondations"].delta_by_column["Total"] == pytest.approx(4592.5)
    assert groups["02 Fondations"].counts["added"] == 1  # puits de fondation


def test_anomalies_injectees_detectees(result):
    _, _, _, compared = result
    anomalies = compared.anomalies
    assert any(a.type == "duplicate_key" and a.side == "B" and a.key == "4.4"
               for a in anomalies)
    assert any(a.type == "total_mismatch" and a.side == "B" and a.key == "6.2"
               for a in anomalies)
    # PU et Total du poste 7.5 laissés vides (« à chiffrer »)
    empty_cols = {a.column for a in anomalies
                  if a.type == "empty_critical" and a.key == "7.5"}
    assert empty_cols == {"PU", "Total"}
    # aucune anomalie fabriquée côté A
    assert not [a for a in anomalies if a.side == "A" and a.type != "outlier"]


def test_seuil_de_flou_strict_casse_le_rapprochement(result):
    table_a, table_b, mapping, _ = result
    strict = compare_tables(table_a, table_b, mapping, ["N° poste"],
                            fuzzy_threshold=100)
    assert strict.counts["modified"] == 7
    assert strict.counts["added"] == 5 and strict.counts["removed"] == 3
