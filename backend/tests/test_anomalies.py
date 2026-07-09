from ecartbe import detect_anomalies

ROLES = {"quantity": "Qté", "unit_price": "PU", "total": "Total",
         "label": "Désignation"}
COLS = ["N° poste", "Désignation", "Qté", "PU", "Total"]


def _detect(table):
    return detect_anomalies(table.df, ROLES, ["N° poste"], "A",
                            table.numeric_columns)


def test_doublon_de_cle(table_from):
    t = table_from(COLS, [["1.1", "Béton", 1, 10, 10],
                          ["1.1", "Béton", 1, 10, 10]])
    types = [a.type for a in _detect(t)]
    assert types.count("duplicate_key") == 1


def test_cellule_vide_critique(table_from):
    t = table_from(COLS, [["1.1", "Béton", 1, None, None]])
    empties = [a for a in _detect(t) if a.type == "empty_critical"]
    assert {a.column for a in empties} == {"PU", "Total"}
    assert all(a.severity == "warning" for a in empties)


def test_valeur_negative(table_from):
    t = table_from(COLS, [["1.1", "Béton", -5, 10, -50]])
    negatives = {a.column for a in _detect(t) if a.type == "negative"}
    assert negatives == {"Qté", "Total"}


def test_valeur_aberrante_ecart_type(table_from):
    rows = [[f"1.{i}", f"Poste {i}", 10 + i % 3, 10, 100] for i in range(11)]
    rows.append(["1.99", "Erreur de saisie", 10000, 10, 100000])
    t = table_from(COLS, rows)
    outliers = [a for a in _detect(t) if a.type == "outlier"]
    # les nombres des messages sont au format français (« 10 000 »)
    assert any(a.column == "Qté" and "10 000" in a.message for a in outliers)


def test_pas_d_aberrant_sur_petit_echantillon(table_from):
    # avec 3 lignes, un écart-type n'a aucun sens : ne rien signaler
    t = table_from(COLS, [["1", "a", 1, 10, 10],
                          ["2", "b", 2, 10, 20],
                          ["3", "c", 9999, 10, 99990]])
    assert not [a for a in _detect(t) if a.type == "outlier"]


def test_incoherence_quantite_pu_total(table_from):
    t = table_from(COLS, [["1.1", "Béton", 10, 100, 1000],
                          ["1.2", "Acier", 5, 200, 1234]])  # 5×200 ≠ 1234
    mismatches = [a for a in _detect(t) if a.type == "total_mismatch"]
    assert len(mismatches) == 1
    assert mismatches[0].severity == "error"
    assert mismatches[0].key == "1.2"


def test_arrondi_au_centime_tolere(table_from):
    # 3 × 1,333 = 3,999 arrondi à 4,00 : pas une anomalie
    t = table_from(COLS, [["1.1", "Béton", 3, 1.333, 4.00]])
    assert not [a for a in _detect(t) if a.type == "total_mismatch"]
