import json

import pytest

from ecartbe import compare_tables, load_table, map_columns
from ecartbe.demo import generate
from ecartbe.summary import build_ai_payload, build_rules_summary

META = {"filename_a": "a.xlsx", "filename_b": "b.xlsx",
        "label_col": "Désignation", "total_col": "Total"}


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    path_a, path_b = generate(tmp_path_factory.mktemp("demo"))
    a = load_table(path_a.read_bytes(), path_a.name)
    b = load_table(path_b.read_bytes(), path_b.name)
    return compare_tables(a, b, map_columns(a, b), ["N° poste"])


def test_synthese_par_regles_contenu(result):
    text = build_rules_summary(result, "Désignation", "Total")
    assert "8 modifiées, 4 ajoutées, 2 supprimées" in text
    assert "41,2 %" in text
    assert "+18 726,50" in text
    assert "06 Planchers" in text  # premier contributeur
    assert "4.4" in text  # le doublon cité dans les erreurs
    assert "2 erreurs" in text
    assert "rapproché(s) par libellé" in text


def test_synthese_par_regles_deterministe(result):
    assert (build_rules_summary(result, "Désignation", "Total")
            == build_rules_summary(result, "Désignation", "Total"))


def test_synthese_sans_colonne_total(result):
    text = build_rules_summary(result, "Désignation", None)
    assert "8 modifiées" in text  # dégradé mais correct


def test_payload_ia_agrege_et_borne(result):
    payload = build_ai_payload(result, META)
    # jamais les lignes complètes des fichiers
    assert "rows" not in json.dumps(payload)
    assert len(payload["plus_fortes_variations"]) <= 12
    assert len(payload["ajouts"]) <= 6
    assert len(payload["anomalies"]) <= 12
    # les inchangées (20 lignes) ne sont pas transmises
    assert len(json.dumps(payload, ensure_ascii=False)) < 6000
    # les erreurs d'abord dans l'échantillon d'anomalies
    assert payload["anomalies"][0]["severite"] == "error"
    assert payload["contexte"]["colonne_impact"] == "Total"
