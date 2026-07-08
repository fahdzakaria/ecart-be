"""Bibliothèque pure de comparaison de classeurs Excel.

Indépendante de FastAPI : lecture/normalisation des fichiers, mapping des
colonnes, rapprochement des lignes, calcul des écarts et détection d'anomalies.
"""

from .anomalies import detect_anomalies
from .compare import compare_tables
from .mapping import detect_roles, map_columns, suggest_keys
from .models import (ADDED, MODIFIED, REMOVED, UNCHANGED, Anomaly, CellChange,
                     ColumnMapping, CompareResult, GroupImpact, MappingResult,
                     RowDiff)
from .reader import FileReadError, LoadedTable, list_sheets, load_table

__all__ = [
    "ADDED", "MODIFIED", "REMOVED", "UNCHANGED",
    "Anomaly", "CellChange", "ColumnMapping", "CompareResult", "GroupImpact",
    "MappingResult", "RowDiff",
    "FileReadError", "LoadedTable", "list_sheets", "load_table",
    "compare_tables", "detect_anomalies", "detect_roles", "map_columns",
    "suggest_keys",
]
