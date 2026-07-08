"""Fixtures synthétiques — tout est généré en mémoire, aucun accès réseau."""

import io

import pytest
from openpyxl import Workbook

from ecartbe import load_table


def xlsx_bytes(rows: list[list], sheet: str = "Feuil1") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.fixture
def table_from():
    """Construit une LoadedTable depuis (colonnes, lignes) via un vrai xlsx."""

    def make(columns: list, data: list[list], **kwargs):
        return load_table(xlsx_bytes([columns, *data]), "fixture.xlsx", **kwargs)

    return make
