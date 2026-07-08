import io

import openpyxl
import pytest

from ecartbe import compare_tables, map_columns
from ecartbe.demo import generate
from ecartbe.report import build_csv, build_xlsx, fmt_num
from ecartbe import load_table


@pytest.fixture(scope="module")
def demo_result(tmp_path_factory):
    path_a, path_b = generate(tmp_path_factory.mktemp("demo"))
    a = load_table(path_a.read_bytes(), path_a.name)
    b = load_table(path_b.read_bytes(), path_b.name)
    mapping = map_columns(a, b)
    return compare_tables(a, b, mapping, ["N° poste"])


def test_fmt_num():
    assert fmt_num(1234.5) == "1 234,50"
    assert fmt_num(48.0) == "48"
    assert fmt_num(1500000) == "1 500 000"


def test_rapport_xlsx_structure(demo_result):
    wb = openpyxl.load_workbook(io.BytesIO(build_xlsx(
        demo_result, {"filename_a": "a.xlsx", "filename_b": "b.xlsx",
                      "sheet_a": "Métré GO", "sheet_b": "Métré GO"})))
    assert wb.sheetnames == ["Synthèse", "Écarts", "Anomalies"]

    synthese = wb["Synthèse"]
    assert synthese["A1"].value == "ÉcartBE — Rapport de comparaison"
    assert "a.xlsx" in synthese["A2"].value
    # compteurs : ajoutés / supprimés / modifiés / inchangés
    assert [synthese.cell(row=8, column=j).value for j in range(1, 5)] == [4, 2, 8, 20]

    ecarts = wb["Écarts"]
    assert ecarts.max_row == len(demo_result.rows) + 1
    assert ecarts.freeze_panes == "A2"
    statuts = {ecarts.cell(row=i, column=1).value for i in range(2, ecarts.max_row + 1)}
    assert statuts == {"Ajouté", "Supprimé", "Modifié", "Inchangé"}
    # une cellule modifiée porte l'avant -> après
    contents = [ecarts.cell(row=i, column=7).value for i in range(2, 16)]
    assert any(isinstance(v, str) and "→" in v for v in contents)

    anomalies = wb["Anomalies"]
    assert anomalies.max_row == len(demo_result.anomalies) + 1
    assert anomalies.cell(row=2, column=1).value == "ERREUR"  # erreurs d'abord


def test_rapport_xlsx_sans_ecarts_ne_plante_pas(demo_result):
    from ecartbe.models import CompareResult
    vide = CompareResult(rows=[], counts={"added": 0, "removed": 0,
                                          "modified": 0, "unchanged": 0},
                         pct_touched=0.0, impact_by_column={}, by_group=[],
                         anomalies=[])
    wb = openpyxl.load_workbook(io.BytesIO(build_xlsx(vide, {})))
    assert wb.sheetnames == ["Synthèse", "Écarts", "Anomalies"]


def test_csv_brut(demo_result):
    raw = build_csv(demo_result, label_col="Désignation").decode("utf-8")
    assert raw.startswith("﻿")  # BOM : ouverture directe dans Excel FR
    lines = raw.lstrip("﻿").splitlines()
    assert lines[0] == "statut;cle;libelle;colonne;avant;apres;delta;delta_pct"
    # pas de lignes « Inchangé » dans l'export brut
    assert not any(line.startswith("Inchangé") for line in lines)
    # le PU des armatures : avant/après/delta présents
    armatures = [l for l in lines if l.startswith("Modifié;2.5;") and ";PU;" in l]
    assert len(armatures) == 1
    assert "1.45;1.52;0.07" in armatures[0]
