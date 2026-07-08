"""Structures de données du moteur — sérialisables pour l'API (Phase 2)."""

from dataclasses import asdict, dataclass, field
from typing import Any

ADDED = "added"
REMOVED = "removed"
MODIFIED = "modified"
UNCHANGED = "unchanged"


@dataclass
class ColumnMapping:
    left: str
    right: str
    score: float
    method: str  # 'exact' | 'synonym' | 'fuzzy'


@dataclass
class MappingResult:
    mappings: list[ColumnMapping]
    unmapped_left: list[str]
    unmapped_right: list[str]
    suggested_keys: list[str]
    roles: dict[str, str]  # rôle métier -> colonne (namespace gauche)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class CellChange:
    column: str
    before: Any
    after: Any
    delta: float | None = None
    delta_pct: float | None = None


@dataclass
class RowDiff:
    status: str
    key: str
    index_a: int | None
    index_b: int | None
    data: dict[str, Any]  # état courant (B), ou A pour les lignes supprimées
    changes: list[CellChange] = field(default_factory=list)
    match_method: str | None = None  # 'key' | 'fuzzy'
    similarity: float | None = None


@dataclass
class Anomaly:
    type: str  # 'duplicate_key' | 'empty_critical' | 'negative' | 'outlier' | 'total_mismatch'
    severity: str  # 'error' | 'warning'
    side: str  # 'A' | 'B'
    column: str | None
    row_index: int | None
    key: str | None
    message: str


@dataclass
class GroupImpact:
    group: str
    counts: dict[str, int]
    delta_by_column: dict[str, float]


@dataclass
class CompareResult:
    rows: list[RowDiff]
    counts: dict[str, int]
    pct_touched: float
    impact_by_column: dict[str, dict[str, float]]  # col -> before/after/delta
    by_group: list[GroupImpact]
    anomalies: list[Anomaly]

    def to_dict(self) -> dict:
        return asdict(self)
