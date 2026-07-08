"""Génération des métrés de démonstration — bâtiment R+4, gros œuvre.

Deux indices d'un même quantitatif avec des écarts CONTRÔLÉS (voir DIFFS
ci-dessous) : c'est à la fois le jeu de démo du bouton « Charger l'exemple »
et la fixture du test d'intégration de bout en bout.

Écarts volontaires entre l'indice A et l'indice B (~15) :
- 7 postes modifiés par clé : quantités révisées (1.2, 2.2, 4.1, 6.1, 6.2)
  et prix unitaires révisés (2.1, 2.5)
- 1 poste renuméroté ET reformulé (5.3 -> 5.4, « linteaux ») : seul le
  rapprochement flou sur libellé peut le retrouver
- 3 postes ajoutés (2.6, 6.6, 7.5 — ce dernier avec PU manquant)
- 2 postes supprimés (1.5, 3.2)
- 1 doublon de clé dans B (4.4 collé deux fois)
- 1 incohérence volontaire Q × PU ≠ Total dans B (6.2, total non recalculé)

L'indice B renomme aussi les en-têtes (Qté, P.U. (€), Montant (€)…) pour
exercer le mapping automatique des colonnes.
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

HEADERS_A = ["Lot", "N° poste", "Désignation", "U", "Quantité", "PU", "Total"]
HEADERS_B = ["Lot", "N°", "Désignation", "Un.", "Qté", "P.U. (€)", "Montant (€)"]

# (lot, n°, désignation, unité, quantité, PU)
ROWS_A = [
    ("01 Terrassement", "1.1", "Décapage de terre végétale ép. 30 cm", "m²", 850, 4.50),
    ("01 Terrassement", "1.2", "Fouille en pleine masse", "m³", 1250, 12.80),
    ("01 Terrassement", "1.3", "Fouilles en rigoles pour semelles", "m³", 95, 28.00),
    ("01 Terrassement", "1.4", "Évacuation des déblais en décharge", "m³", 1050, 9.50),
    ("01 Terrassement", "1.5", "Remblais d'apport compactés", "m³", 180, 22.00),
    ("02 Fondations", "2.1", "Béton de propreté C16/20 ép. 5 cm", "m³", 18.5, 145.00),
    ("02 Fondations", "2.2", "Semelles filantes BA C25/30", "m³", 48.5, 185.00),
    ("02 Fondations", "2.3", "Semelles isolées BA C25/30", "m³", 22, 192.00),
    ("02 Fondations", "2.4", "Longrines BA préfabriquées", "ml", 145, 85.00),
    ("02 Fondations", "2.5", "Armatures HA pour fondations", "kg", 8200, 1.45),
    ("03 Dallage", "3.1", "Hérisson en concassé ép. 25 cm", "m²", 620, 11.50),
    ("03 Dallage", "3.2", "Film polyane 200 µ sous dallage", "m²", 620, 1.80),
    ("03 Dallage", "3.3", "Dallage BA ép. 15 cm + treillis soudé", "m²", 620, 48.00),
    ("03 Dallage", "3.4", "Isolation périphérique de dallage", "ml", 105, 9.20),
    ("04 Voiles", "4.1", "Voiles BA banchés ép. 18 cm — sous-sol", "m²", 420, 152.00),
    ("04 Voiles", "4.2", "Voiles BA banchés ép. 16 cm — élévation", "m²", 1850, 138.00),
    ("04 Voiles", "4.3", "Voiles cage d'ascenseur ép. 20 cm", "m²", 165, 158.00),
    ("04 Voiles", "4.4", "Réservations et incorporations", "u", 120, 18.00),
    ("05 Poteaux-Poutres", "5.1", "Poteaux BA 30 × 30", "ml", 285, 92.00),
    ("05 Poteaux-Poutres", "5.2", "Poutres BA en retombée", "ml", 210, 115.00),
    ("05 Poteaux-Poutres", "5.3", "Linteaux BA coulés en place", "ml", 46, 72.00),
    ("06 Planchers", "6.1", "Dalle pleine BA ép. 20 cm — R+1", "m²", 505, 98.00),
    ("06 Planchers", "6.2", "Dalle pleine BA ép. 20 cm — R+2", "m²", 505, 98.00),
    ("06 Planchers", "6.3", "Dalle pleine BA ép. 20 cm — R+3", "m²", 505, 98.00),
    ("06 Planchers", "6.4", "Dalle toiture-terrasse ép. 20 cm", "m²", 505, 105.00),
    ("06 Planchers", "6.5", "Acrotères BA h. 60 cm", "ml", 118, 48.00),
    ("07 Divers", "7.1", "Escalier BA préfabriqué (volée + palier)", "u", 10, 1450.00),
    ("07 Divers", "7.2", "Rampe d'accès parking BA", "m²", 85, 135.00),
    ("07 Divers", "7.3", "Carottages et percements", "u", 60, 24.00),
    ("07 Divers", "7.4", "Nettoyage et repli de chantier", "ft", 1, 3800.00),
]

# clé -> (quantité B, PU B) ; None = valeur inchangée
_REVISIONS = {
    "1.2": (1180, None),     # cubature revue après sondages
    "2.1": (None, 149.00),   # hausse béton
    "2.2": (56.2, None),     # redimensionnement semelles
    "2.5": (None, 1.52),     # cours de l'acier
    "4.1": (445, None),      # extension sous-sol
    "6.1": (522, None),      # surface corrigée (balcons intégrés)
    "6.2": (522, None),      # idem — mais Total volontairement non recalculé
}
_REMOVED = {"1.5", "3.2"}
_ADDED = [
    ("02 Fondations", "2.6", "Puits de fondation Ø 800 (aléa géotechnique)", "m³", 12, 210.00),
    ("06 Planchers", "6.6", "Balcons préfabriqués BA", "u", 16, 780.00),
    ("07 Divers", "7.5", "Reprise rampe PMR du parvis", "m²", 24, None),  # PU à chiffrer
]
# 5.3 renuméroté + reformulé : introuvable par clé, retrouvé par le flou
_RENAMED = ("5.3", "5.4", "Linteaux béton armé coulés en place")
_DUPLICATED = "4.4"          # collé deux fois dans B (erreur de manip)
_STALE_TOTAL = "6.2"         # Total B conservé de l'indice A


def rows_b() -> list[tuple]:
    rows = []
    for lot, num, label, unit, qty, pu in ROWS_A:
        if num in _REMOVED:
            continue
        if num == _RENAMED[0]:
            num, label = _RENAMED[1], _RENAMED[2]
        rq, rp = _REVISIONS.get(num, (None, None))
        rows.append((lot, num, label, unit,
                     rq if rq is not None else qty,
                     rp if rp is not None else pu))
        if num == _DUPLICATED:
            rows.append(rows[-1])
    for extra in _ADDED:
        rows.append(extra)
    return sorted(rows, key=lambda r: (r[0], r[1]))


def _write(path: Path, indice: str, headers: list[str], rows: list[tuple],
           stale_total_key: str | None) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Métré GO"

    thin = Side(style="thin", color="B0B0B0")
    ws.merge_cells("A1:G1")  # titre fusionné : cas limite exercé par le reader
    ws["A1"] = "RÉSIDENCE LES TERRASSES DU SUQUET — CANNES · Bâtiment R+4 · GROS ŒUVRE"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = f"Métré quantitatif — DCE — Indice {indice}"
    ws["A2"].font = Font(italic=True, size=10)

    ws.append([])
    ws.append(headers)  # ligne 4 : le reader doit la détecter tout seul
    for cell in ws[4]:
        cell.font = Font(bold=True)
        cell.border = Border(bottom=thin)

    for lot, num, label, unit, qty, pu in rows:
        total = None
        if pu is not None:
            base_qty = qty
            if stale_total_key and num == stale_total_key:
                base_qty = next(q for _, n, _, _, q, _ in ROWS_A if n == num)
            total = round(base_qty * pu, 2)
        ws.append([lot, num, label, unit, qty, pu, total])

    money = '#,##0.00\\ "€"'
    for row in ws.iter_rows(min_row=5):
        row[4].number_format = "#,##0.##"
        row[5].number_format = money
        row[6].number_format = money
    for col, width in zip("ABCDEFG", (20, 9, 42, 6, 11, 12, 14)):
        ws.column_dimensions[col].width = width
    ws["A2"].alignment = Alignment(horizontal="left")

    notes = wb.create_sheet("Hypothèses")
    notes["A1"] = "Hypothèses de chiffrage"
    notes["A3"] = "Prix HT, hors installations de chantier."
    notes["A4"] = "Béton C25/30 sauf mention contraire ; aciers HA B500B."
    notes["A5"] = f"Indice {indice} — document fictif généré pour démonstration."

    wb.save(path)


def generate(directory: str | Path) -> tuple[Path, Path]:
    """Écrit les deux classeurs de démo et renvoie leurs chemins."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path_a = directory / "metre_R+4_indice_A.xlsx"
    path_b = directory / "metre_R+4_indice_B.xlsx"
    _write(path_a, "A", HEADERS_A, list(ROWS_A), stale_total_key=None)
    _write(path_b, "B", HEADERS_B, rows_b(), stale_total_key=_STALE_TOTAL)
    return path_a, path_b


if __name__ == "__main__":
    a, b = generate(Path(__file__).resolve().parent.parent / "demo_files")
    print(f"Généré :\n  {a}\n  {b}")
