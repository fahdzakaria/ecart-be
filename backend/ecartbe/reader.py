"""Lecture de fichiers .xlsx / .xls / .csv vers un tableau exploitable.

Sécurité : openpyxl est utilisé avec data_only=True (valeurs en cache,
aucune évaluation de formule) et rien n'est écrit sur disque.
"""

import csv
import io
from dataclasses import dataclass

import pandas as pd
from openpyxl import load_workbook

from .normalize import id_like, norm_name, norm_text, to_number

MAX_HEADER_SCAN = 20  # la ligne d'en-têtes est cherchée dans les 20 premières


@dataclass
class LoadedTable:
    df: pd.DataFrame
    sheet: str | None
    header_row: int  # index 0-based dans le fichier brut
    numeric_columns: list[str]


class FileReadError(ValueError):
    """Fichier illisible — le message est destiné à l'utilisateur final."""


def _ext(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def list_sheets(data: bytes, filename: str) -> list[str]:
    ext = _ext(filename)
    try:
        if ext == "xlsx":
            wb = load_workbook(io.BytesIO(data), read_only=True)
            return wb.sheetnames
        if ext == "xls":
            import xlrd

            return xlrd.open_workbook(file_contents=data).sheet_names()
    except Exception as exc:
        raise FileReadError(f"Impossible d'ouvrir « {filename} » : {exc}") from exc
    return []  # CSV : pas de feuilles


def load_table(
    data: bytes,
    filename: str,
    sheet: str | None = None,
    header_row: int | None = None,
) -> LoadedTable:
    ext = _ext(filename)
    try:
        if ext == "xlsx":
            rows, sheet = _matrix_xlsx(data, sheet)
        elif ext == "xls":
            rows, sheet = _matrix_xls(data, sheet)
        elif ext == "csv":
            rows, sheet = _matrix_csv(data), None
        else:
            raise FileReadError(
                f"Format « .{ext} » non pris en charge (attendu : .xlsx, .xls ou .csv)."
            )
    except FileReadError:
        raise
    except Exception as exc:
        raise FileReadError(f"Impossible de lire « {filename} » : {exc}") from exc

    rows = _pad(rows)
    if not any(any(v not in (None, "") for v in r) for r in rows):
        raise FileReadError(f"« {filename} » ne contient aucune donnée.")

    if header_row is None:
        header_row = detect_header_row(rows)
    df = _build_frame(rows, header_row)
    numeric_columns = _coerce_numeric(df)
    return LoadedTable(df=df, sheet=sheet, header_row=header_row,
                       numeric_columns=numeric_columns)


# --- extraction de la matrice brute (listes de listes) ---------------------

def _matrix_xlsx(data: bytes, sheet: str | None):
    wb = load_workbook(io.BytesIO(data), data_only=True)
    ws = wb[sheet] if sheet else wb[wb.sheetnames[0]]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    # cellules fusionnées : la valeur du coin haut-gauche est propagée,
    # sinon toutes les cellules sauf une seraient vides
    for rng in ws.merged_cells.ranges:
        value = ws.cell(rng.min_row, rng.min_col).value
        for r in range(rng.min_row - 1, rng.max_row):
            for c in range(rng.min_col - 1, rng.max_col):
                if r < len(rows) and c < len(rows[r]):
                    rows[r][c] = value
    return rows, ws.title


def _matrix_xls(data: bytes, sheet: str | None):
    df = pd.read_excel(io.BytesIO(data), sheet_name=sheet or 0,
                       header=None, dtype=object)
    rows = df.where(pd.notna(df), None).values.tolist()
    name = sheet
    if name is None:
        import xlrd

        name = xlrd.open_workbook(file_contents=data).sheet_names()[0]
    return rows, name


def _matrix_csv(data: bytes) -> list[list]:
    text = None
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise FileReadError("Encodage du CSV non reconnu.")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=";,\t")
    except csv.Error:
        dialect = csv.excel
        dialect.delimiter = ";"  # défaut des exports Excel français
    return [[v if v != "" else None for v in row]
            for row in csv.reader(io.StringIO(text), dialect)]


# --- détection d'en-têtes et construction du DataFrame ----------------------

def _pad(rows: list[list]) -> list[list]:
    width = max((len(r) for r in rows), default=0)
    return [list(r) + [None] * (width - len(r)) for r in rows]


def detect_header_row(rows: list[list]) -> int:
    """Score chaque ligne candidate : cellules remplies, textuelles, uniques,
    avec des données en dessous. Gère les titres au-dessus du tableau."""
    best, best_score = 0, -1.0
    for i, row in enumerate(rows[:MAX_HEADER_SCAN]):
        cells = [v for v in row if v not in (None, "")]
        if len(cells) < 2:
            continue
        texts = [v for v in cells if isinstance(v, str) and to_number(v) is None]
        str_ratio = len(texts) / len(cells)
        uniq = len({norm_name(v) for v in cells}) / len(cells)
        below = rows[i + 1 : i + 6]
        if below:
            density = min(1.0, (sum(
                sum(1 for v in r if v not in (None, "")) for r in below
            ) / len(below)) / len(cells))
        else:
            density = 0.0
        score = len(cells) * (1 + str_ratio + uniq) * (0.5 + 0.5 * density)
        score *= 1 - 0.02 * i  # à score égal, la ligne la plus haute gagne
        if score > best_score:
            best, best_score = i, score
    return best


def _build_frame(rows: list[list], header_row: int) -> pd.DataFrame:
    header = rows[header_row]
    names: list[str] = []
    counts: dict[str, int] = {}
    for j, v in enumerate(header):
        name = norm_text(v) or f"Colonne {j + 1}"
        counts[name] = counts.get(name, 0) + 1
        names.append(name if counts[name] == 1 else f"{name} ({counts[name]})")

    data = [r[: len(names)] for r in rows[header_row + 1 :]
            if any(v not in (None, "") for v in r)]
    # dtype=object : pandas inférerait float64 et changerait les None en NaN
    df = pd.DataFrame(data, columns=names, dtype=object)
    # colonnes sans en-tête réel ni contenu
    empty = [c for c in df.columns
             if c.startswith("Colonne ")
             and all(v in (None, "") for v in df[c])]
    return df.drop(columns=empty)


def _coerce_numeric(df: pd.DataFrame) -> list[str]:
    """Convertit en float les colonnes majoritairement numériques.

    Deux garde-fous : les colonnes identifiantes restent du texte
    (« 1.10 » doit rester distinct de « 1.1 »), et une conversion qui
    ferait fusionner des valeurs distinctes est refusée.
    """
    numeric_cols = []
    for col in df.columns:
        if id_like(col):
            continue
        values = [v for v in df[col] if v not in (None, "")]
        if not values:
            continue
        parsed = [to_number(v) for v in values]
        if sum(p is not None for p in parsed) / len(values) < 0.7:
            continue
        merged = {str(p) if p is not None else norm_text(v)
                  for p, v in zip(parsed, values)}
        if len(merged) < len({norm_text(v) for v in values}):
            continue  # collision (ex : « 1.10 » et « 1.1 »)
        # dtype object : pandas transformerait les None en NaN sinon
        df[col] = pd.Series([to_number(v) if v not in (None, "") else None
                             for v in df[col]], index=df.index, dtype=object)
        numeric_cols.append(col)
    return numeric_cols
