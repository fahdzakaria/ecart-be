"""Normalisation des noms de colonnes et des valeurs de cellules.

Les fichiers Excel de bureaux d'études mélangent formats français
(« 1 234,56 € »), types hétérogènes et accents : tout converge ici.
"""

import re
import unicodedata

# Espaces exotiques fréquents dans les exports Excel français
_SPACES = "   "
_CURRENCY = "€$£"

# Colonnes identifiantes : jamais converties en nombre (« 1.10 » ≠ 1.1)
ID_HINT_TOKENS = {
    "n", "no", "num", "numero", "ref", "reference",
    "code", "id", "poste", "article",
}


def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(c)
    )


def norm_text(value) -> str:
    """Valeur affichable : chaîne épurée (espaces multiples, floats entiers)."""
    if value is None or (isinstance(value, float) and value != value):  # NaN
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"\s+", " ", str(value)).strip()


def norm_name(name) -> str:
    """Nom de colonne canonique : minuscules, sans accents ni ponctuation."""
    text = strip_accents(norm_text(name).lower())
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return text.strip()


def norm_label(value) -> str:
    """Forme comparable d'un libellé (égalité et rapprochement flou)."""
    return norm_name(value)


def key_part(value) -> str:
    """Fragment de clé de ligne : jamais interprété numériquement."""
    return strip_accents(norm_text(value).lower())


def id_like(column_name: str) -> bool:
    return bool(set(norm_name(column_name).split()) & ID_HINT_TOKENS)


def to_number(value) -> float | None:
    """Parse un nombre aux formats FR/EN ; None si non numérique."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return None if value != value else float(value)  # NaN -> None
    s = str(value).strip()
    if not s:
        return None
    s = re.sub(f"[{_CURRENCY}]", "", s)
    s = re.sub(f"[{_SPACES} ]", "", s)
    if "," in s and "." in s:
        # le séparateur le plus à droite est le décimal
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")  # contexte français : virgule décimale
    if s.count(".") > 1:  # « 1.234.567 » : points de milliers
        s = s.replace(".", "", s.count(".") - 1)
    try:
        return float(s)
    except ValueError:
        return None
