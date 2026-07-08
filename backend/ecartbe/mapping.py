"""Appariement automatique des colonnes entre deux fichiers.

Trois passes : égalité des noms normalisés, synonymes métier BTP/gestion,
puis rapprochement flou (rapidfuzz). L'utilisateur corrige dans l'UI.
"""

from rapidfuzz import fuzz

from .models import ColumnMapping, MappingResult
from .normalize import id_like, norm_name
from .reader import LoadedTable

# Groupes de synonymes (formes normalisées par norm_name)
SYNONYM_GROUPS: list[set[str]] = [
    {"qte", "quantite", "quantites", "qt", "q"},
    {"pu", "p u", "pu ht", "prix unitaire", "prix unit", "prix u"},
    {"total", "montant", "total ht", "montant ht", "prix total", "sous total"},
    {"u", "un", "unite"},
    {"designation", "libelle", "description", "intitule",
     "designation des ouvrages"},
    {"lot", "chapitre", "section", "groupe", "famille"},
    {"n poste", "n", "no", "num", "numero", "ref", "reference", "code",
     "poste", "article", "n article", "id"},
]

# Rôles métier -> index du groupe de synonymes ci-dessus
_ROLE_GROUP = {
    "quantity": 0,
    "unit_price": 1,
    "total": 2,
    "unit": 3,
    "label": 4,
    "group": 5,
    "id": 6,
}

FUZZY_MIN_SCORE = 60


def _group_of(name: str) -> int | None:
    n = norm_name(name)
    for i, group in enumerate(SYNONYM_GROUPS):
        if n in group:
            return i
    return None


def detect_roles(columns: list[str]) -> dict[str, str]:
    """Associe les rôles métier (quantité, PU, total…) aux colonnes."""
    roles: dict[str, str] = {}
    for role, group_idx in _ROLE_GROUP.items():
        for col in columns:
            if _group_of(col) == group_idx:
                roles[role] = col
                break
    return roles


def suggest_keys(table: LoadedTable) -> list[str]:
    """Colonnes candidates pour identifier les lignes : quasi uniques,
    avec bonus pour les noms identifiants (n°, ref, code…)."""
    scored = []
    for col in table.df.columns:
        values = [v for v in table.df[col] if v not in (None, "")]
        if not values:
            continue
        uniqueness = len({norm_name(str(v)) for v in values}) / len(values)
        if uniqueness < 0.9:
            continue
        bonus = 1.0 if id_like(col) else 0.0
        scored.append((bonus + uniqueness, col))
    return [col for _, col in sorted(scored, reverse=True)][:3]


def map_columns(table_a: LoadedTable, table_b: LoadedTable) -> MappingResult:
    left, right = list(table_a.df.columns), list(table_b.df.columns)
    mappings: list[ColumnMapping] = []
    used_l: set[str] = set()
    used_r: set[str] = set()

    def take(l: str, r: str, score: float, method: str) -> None:
        mappings.append(ColumnMapping(left=l, right=r, score=score, method=method))
        used_l.add(l)
        used_r.add(r)

    # Passe 1 : noms identiques après normalisation
    for l in left:
        for r in right:
            if l not in used_l and r not in used_r and norm_name(l) == norm_name(r):
                take(l, r, 100.0, "exact")

    # Passe 2 : synonymes métier (« Qté » ↔ « Quantité »)
    for l in left:
        gl = _group_of(l)
        if l in used_l or gl is None:
            continue
        for r in right:
            if r not in used_r and _group_of(r) == gl:
                take(l, r, 95.0, "synonym")
                break

    # Passe 3 : rapprochement flou, meilleur score d'abord
    candidates = []
    for l in left:
        if l in used_l:
            continue
        for r in right:
            if r in used_r:
                continue
            score = fuzz.token_set_ratio(norm_name(l), norm_name(r))
            # des types incompatibles rendent l'appariement improbable
            if (l in table_a.numeric_columns) != (r in table_b.numeric_columns):
                score *= 0.8
            if score >= FUZZY_MIN_SCORE:
                candidates.append((score, l, r))
    for score, l, r in sorted(candidates, reverse=True):
        if l not in used_l and r not in used_r:
            take(l, r, round(score, 1), "fuzzy")

    order = {c: i for i, c in enumerate(left)}
    mappings.sort(key=lambda m: order[m.left])
    return MappingResult(
        mappings=mappings,
        unmapped_left=[c for c in left if c not in used_l],
        unmapped_right=[c for c in right if c not in used_r],
        suggested_keys=suggest_keys(table_a),
        roles=detect_roles(left),
    )
