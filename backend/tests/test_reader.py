import io

import pytest
from openpyxl import Workbook

from ecartbe import FileReadError, list_sheets, load_table
from tests.conftest import xlsx_bytes


def _wb_bytes(build) -> bytes:
    wb = Workbook()
    build(wb)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_en_tetes_en_ligne_1():
    t = load_table(xlsx_bytes([["Code", "Libellé", "Qté"],
                               ["A1", "Béton", 12],
                               ["A2", "Acier", 8]]), "f.xlsx")
    assert list(t.df.columns) == ["Code", "Libellé", "Qté"]
    assert t.header_row == 0
    assert len(t.df) == 2


def test_en_tetes_detectees_sous_des_lignes_de_titre():
    rows = [["MON PROJET — MÉTRÉ", None, None],
            ["Indice A", None, None],
            [None, None, None],
            ["Code", "Libellé", "Qté"],
            ["A1", "Béton", 12],
            ["A2", "Acier", 8],
            ["A3", "Coffrage", 25]]
    t = load_table(xlsx_bytes(rows), "f.xlsx")
    assert t.header_row == 3
    assert list(t.df.columns) == ["Code", "Libellé", "Qté"]
    assert len(t.df) == 3


def test_cellules_fusionnees_propagees():
    def build(wb):
        ws = wb.active
        ws.append(["Lot", "Poste", "Qté"])
        ws.append(["Fondations", "P1", 10])
        ws.append([None, "P2", 20])  # fusion verticale sur « Lot »
        ws.merge_cells("A2:A3")
        ws["A2"] = "Fondations"

    t = load_table(_wb_bytes(build), "f.xlsx")
    assert list(t.df["Lot"]) == ["Fondations", "Fondations"]


def test_accents_preserves():
    t = load_table(xlsx_bytes([["Désignation", "Unité"],
                               ["Béton armé C25/30", "m³"]]), "f.xlsx")
    assert t.df.iloc[0]["Désignation"] == "Béton armé C25/30"


def test_types_mixtes_coerces_en_numerique():
    t = load_table(xlsx_bytes([["Poste", "Qté"],
                               ["a", 12], ["b", "13"], ["c", "N/A"], ["d", "14,5"]]),
                   "f.xlsx")
    assert "Qté" in t.numeric_columns
    assert list(t.df["Qté"]) == [12.0, 13.0, None, 14.5]


def test_colonne_identifiante_jamais_convertie():
    t = load_table(xlsx_bytes([["N° poste", "Qté"],
                               ["1.1", 5], ["1.10", 6]]), "f.xlsx")
    assert "N° poste" not in t.numeric_columns
    assert list(t.df["N° poste"]) == ["1.1", "1.10"]  # pas de collision 1.1/1.10


def test_csv_point_virgule_et_accents():
    data = "Désignation;Qté;PU\nBéton armé;12,5;145,00\nAcier HA;8;1,45\n".encode()
    t = load_table(data, "export.csv")
    assert list(t.df.columns) == ["Désignation", "Qté", "PU"]
    assert t.df.iloc[0]["Qté"] == 12.5


def test_csv_encodage_cp1252():
    data = "Désignation;Qté\nBéton;5\n".encode("cp1252")
    t = load_table(data, "vieux_export.csv")
    assert t.df.iloc[0]["Désignation"] == "Béton"


def test_multi_feuilles():
    def build(wb):
        wb.active.title = "Métré"
        wb.active.append(["Poste", "Qté"])
        wb.active.append(["P1", 1])
        notes = wb.create_sheet("Notes")
        notes.append(["Colonne", "Autre"])
        notes.append(["x", "y"])

    data = _wb_bytes(build)
    assert list_sheets(data, "f.xlsx") == ["Métré", "Notes"]
    assert load_table(data, "f.xlsx", sheet="Notes").df.iloc[0]["Colonne"] == "x"


def test_format_inconnu_message_clair():
    with pytest.raises(FileReadError, match="non pris en charge"):
        load_table(b"peu importe", "document.pdf")


def test_fichier_vide_message_clair():
    with pytest.raises(FileReadError, match="aucune donnée"):
        load_table(xlsx_bytes([[None, None]]), "vide.xlsx")
