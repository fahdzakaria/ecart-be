from ecartbe import map_columns
from ecartbe.mapping import detect_roles, suggest_keys


def test_colonnes_renommees_via_synonymes(table_from):
    a = table_from(["N° poste", "Désignation", "U", "Quantité", "PU", "Total"],
                   [["1.1", "Béton", "m³", 10, 100, 1000]])
    b = table_from(["N°", "Désignation", "Un.", "Qté", "P.U. (€)", "Montant (€)"],
                   [["1.1", "Béton", "m³", 10, 100, 1000]])
    result = map_columns(a, b)
    got = {m.left: (m.right, m.method) for m in result.mappings}
    assert got["Quantité"] == ("Qté", "synonym")
    assert got["PU"] == ("P.U. (€)", "synonym")
    assert got["N° poste"] == ("N°", "synonym")
    assert got["Désignation"] == ("Désignation", "exact")
    assert not result.unmapped_left and not result.unmapped_right


def test_rapprochement_flou_des_noms(table_from):
    a = table_from(["Designation ouvrage", "Qté"], [["Béton", 1]])
    b = table_from(["Désignation", "Qté"], [["Béton", 1]])
    result = map_columns(a, b)
    got = {m.left: m.method for m in result.mappings}
    assert got["Designation ouvrage"] == "fuzzy"


def test_colonnes_sans_correspondance(table_from):
    a = table_from(["Code", "Observations"], [["A", "ras"]])
    b = table_from(["Code", "Zone chantier"], [["A", "Nord"]])
    result = map_columns(a, b)
    assert result.unmapped_left == ["Observations"]
    assert result.unmapped_right == ["Zone chantier"]


def test_suggestion_de_cles(table_from):
    t = table_from(["N° poste", "Désignation", "U"],
                   [["1.1", "Béton", "m³"],
                    ["1.2", "Acier", "m³"],
                    ["1.3", "Coffrage", "m³"]])
    keys = suggest_keys(t)
    assert keys[0] == "N° poste"  # identifiant unique -> priorité
    assert "U" not in keys  # trop répétitif pour identifier une ligne


def test_detection_des_roles():
    roles = detect_roles(["Lot", "N° poste", "Désignation", "U", "Quantité", "PU", "Total"])
    assert roles == {"quantity": "Quantité", "unit_price": "PU", "total": "Total",
                     "unit": "U", "label": "Désignation", "group": "Lot",
                     "id": "N° poste"}
