from ecartbe.normalize import id_like, key_part, norm_name, to_number


def test_to_number_formats_francais():
    assert to_number("1 234,56 €") == 1234.56
    assert to_number("1 234,56") == 1234.56  # espace fine insécable
    assert to_number("12,5") == 12.5


def test_to_number_formats_mixtes():
    assert to_number("1.234,56") == 1234.56  # milliers EU
    assert to_number("1,234.56") == 1234.56  # milliers US
    assert to_number(42) == 42.0
    assert to_number(3.14) == 3.14


def test_to_number_refuse_le_non_numerique():
    assert to_number("N/A") is None
    assert to_number("") is None
    assert to_number(None) is None
    assert to_number(True) is None  # un booléen n'est pas une quantité
    assert to_number(float("nan")) is None


def test_norm_name_accents_et_ponctuation():
    assert norm_name("Qté") == "qte"
    assert norm_name("P.U. (€)") == "p u"
    assert norm_name("  Désignation ") == "designation"


def test_key_part_ne_parse_jamais_les_nombres():
    # « 1.10 » et « 1.1 » sont des postes différents
    assert key_part("1.10") != key_part("1.1")
    assert key_part(2.0) == "2"  # mais un float Excel entier reste stable


def test_id_like():
    assert id_like("N° poste")
    assert id_like("Réf.")
    assert not id_like("Quantité")
