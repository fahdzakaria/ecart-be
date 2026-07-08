"""ÉcartBE — API de comparaison de fichiers Excel.

Flux : création de session (2 fichiers ou la démo intégrée) -> choix
éventuel de feuille / ligne d'en-têtes -> comparaison avec le mapping
corrigé par l'utilisateur -> lecture paginée des écarts -> exports.
Tout est en mémoire (voir app.store) ; aucune formule n'est évaluée.
"""

import os
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ecartbe import (ColumnMapping, FileReadError, MappingResult,
                     compare_tables, detect_roles, list_sheets, load_table,
                     map_columns)
from ecartbe.demo import generate as generate_demo
from ecartbe.report import build_csv, build_xlsx

from .ai import ai_mode, generate_summary
from .store import SessionStore, Session, Side

PREVIEW_ROWS = 8
DEMO_DIR = Path(__file__).resolve().parents[1] / "demo_files"

app = FastAPI(
    title="ÉcartBE",
    description="Comparateur de fichiers Excel assisté par IA",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3020"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store = SessionStore()


# --------------------------------------------------------------------------
# Modèles de requêtes
# --------------------------------------------------------------------------

class SideUpdate(BaseModel):
    sheet: str | None = None
    header_row: int | None = Field(default=None, ge=0)


class MappingPair(BaseModel):
    left: str
    right: str


class CompareRequest(BaseModel):
    mappings: list[MappingPair] = Field(min_length=1)
    key_cols: list[str] = Field(min_length=1)
    fuzzy_threshold: float = Field(default=85.0, ge=0, le=100)
    label_col: str | None = None
    group_col: str | None = None


# --------------------------------------------------------------------------
# Aides
# --------------------------------------------------------------------------

def _max_upload_bytes() -> int:
    return int(os.environ.get("MAX_UPLOAD_MB", "50")) * 1024 * 1024


def _get_session(session_id: str) -> Session:
    session = store.get(session_id)
    if session is None:
        raise HTTPException(404, "Session inconnue ou expirée — recommencez l'import.")
    return session


def _make_side(filename: str, data: bytes,
               sheet: str | None = None, header_row: int | None = None) -> Side:
    if len(data) > _max_upload_bytes():
        raise HTTPException(
            413, f"« {filename} » dépasse la taille maximale "
                 f"({os.environ.get('MAX_UPLOAD_MB', '50')} Mo).")
    try:
        sheets = list_sheets(data, filename)
        table = load_table(data, filename, sheet=sheet, header_row=header_row)
    except FileReadError as exc:
        raise HTTPException(400, str(exc)) from exc
    return Side(filename=filename, data=data, sheets=sheets, table=table)


def _side_payload(side: Side) -> dict:
    df = side.table.df
    return {
        "filename": side.filename,
        "sheets": side.sheets,
        "sheet": side.table.sheet,
        "header_row": side.table.header_row,
        "columns": list(df.columns),
        "numeric_columns": side.table.numeric_columns,
        "row_count": len(df),
        "preview": df.head(PREVIEW_ROWS).to_dict("records"),
    }


def _session_payload(session: Session) -> dict:
    mapping = map_columns(session.sides["a"].table, session.sides["b"].table)
    return {
        "session_id": session.id,
        "a": _side_payload(session.sides["a"]),
        "b": _side_payload(session.sides["b"]),
        "mapping": mapping.to_dict(),
    }


# --------------------------------------------------------------------------
# Sessions
# --------------------------------------------------------------------------

@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "ecart-be", "version": app.version}


@app.post("/api/sessions")
async def create_session(file_a: UploadFile = File(...),
                         file_b: UploadFile = File(...)) -> dict:
    sides = {}
    for key, upload in (("a", file_a), ("b", file_b)):
        data = await upload.read()
        sides[key] = _make_side(upload.filename or f"fichier_{key}", data)
    return _session_payload(store.create(sides))


@app.post("/api/sessions/demo")
def create_demo_session() -> dict:
    """« Charger l'exemple » : les deux métrés R+4 embarqués."""
    if not (DEMO_DIR / "metre_R+4_indice_A.xlsx").exists():
        generate_demo(DEMO_DIR)
    sides = {}
    for key, name in (("a", "metre_R+4_indice_A.xlsx"),
                      ("b", "metre_R+4_indice_B.xlsx")):
        data = (DEMO_DIR / name).read_bytes()
        sides[key] = _make_side(name, data)
    return _session_payload(store.create(sides))


@app.patch("/api/sessions/{session_id}/sides/{side_key}")
def update_side(session_id: str, side_key: str, update: SideUpdate) -> dict:
    """Changer de feuille ou forcer la ligne d'en-têtes d'un côté."""
    session = _get_session(session_id)
    if side_key not in session.sides:
        raise HTTPException(404, "Côté inconnu : utilisez « a » ou « b ».")
    old = session.sides[side_key]
    if update.sheet is not None and update.sheet not in old.sheets:
        raise HTTPException(400, f"Feuille « {update.sheet} » absente du fichier.")
    session.sides[side_key] = _make_side(
        old.filename, old.data,
        sheet=update.sheet if update.sheet is not None else old.table.sheet,
        header_row=update.header_row,
    )
    session.result = None  # le résultat précédent ne correspond plus
    return _session_payload(session)


@app.delete("/api/sessions/{session_id}", status_code=204)
def delete_session(session_id: str) -> None:
    if not store.delete(session_id):
        raise HTTPException(404, "Session inconnue ou expirée.")


# --------------------------------------------------------------------------
# Comparaison et écarts
# --------------------------------------------------------------------------

@app.post("/api/sessions/{session_id}/compare")
def compare(session_id: str, request: CompareRequest) -> dict:
    session = _get_session(session_id)
    left_cols = [p.left for p in request.mappings]
    mapping = MappingResult(
        mappings=[ColumnMapping(left=p.left, right=p.right, score=100.0,
                                method="user") for p in request.mappings],
        unmapped_left=[], unmapped_right=[], suggested_keys=[],
        roles=detect_roles(left_cols),
    )
    try:
        result = compare_tables(
            session.sides["a"].table, session.sides["b"].table, mapping,
            request.key_cols,
            fuzzy_threshold=request.fuzzy_threshold,
            label_col=request.label_col,
            group_col=request.group_col,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    session.result = result
    session.result_meta = {
        "filename_a": session.sides["a"].filename,
        "filename_b": session.sides["b"].filename,
        "sheet_a": session.sides["a"].table.sheet,
        "sheet_b": session.sides["b"].table.sheet,
        "label_col": request.label_col or mapping.roles.get("label"),
        "total_col": mapping.roles.get("total"),
    }
    # les lignes sont servies paginées par /rows — inutile de les sérialiser ici
    return {
        "counts": result.counts,
        "pct_touched": result.pct_touched,
        "impact_by_column": result.impact_by_column,
        "by_group": [asdict(g) for g in result.by_group],
        "anomalies": [asdict(a) for a in result.anomalies],
        "row_count": len(result.rows),
    }


@app.get("/api/sessions/{session_id}/rows")
def rows(session_id: str, status: str | None = None, group: str | None = None,
         q: str | None = None, offset: int = 0, limit: int = 200) -> dict:
    session = _get_session(session_id)
    if session.result is None:
        raise HTTPException(409, "Lancez d'abord une comparaison.")
    limit = min(max(limit, 1), 1000)

    group_col = None
    if group:
        roles = detect_roles(list(session.result.rows[0].data)) if session.result.rows else {}
        group_col = roles.get("group")

    selected = []
    needle = q.lower() if q else None
    for r in session.result.rows:
        if status and r.status != status:
            continue
        if group and group_col and str(r.data.get(group_col, "")) != group:
            continue
        if needle and needle not in " ".join(
                str(v) for v in (r.key, *r.data.values()) if v is not None).lower():
            continue
        selected.append(r)

    return {"total": len(selected),
            "rows": [asdict(r) for r in selected[offset:offset + limit]]}


# --------------------------------------------------------------------------
# Synthèse IA
# --------------------------------------------------------------------------

@app.get("/api/ai/status")
def ai_status() -> dict:
    """Mode de synthèse actif — l'UI l'affiche en permanence."""
    mode, model = ai_mode()
    return {"mode": mode, "model": model}


@app.post("/api/sessions/{session_id}/summary")
def summary(session_id: str) -> dict:
    session = _get_session(session_id)
    if session.result is None:
        raise HTTPException(409, "Lancez d'abord une comparaison.")
    return generate_summary(session.result, session.result_meta)


# --------------------------------------------------------------------------
# Exports
# --------------------------------------------------------------------------

def _result_or_409(session: Session):
    if session.result is None:
        raise HTTPException(409, "Lancez d'abord une comparaison.")
    return session.result


@app.get("/api/sessions/{session_id}/export.xlsx")
def export_xlsx(session_id: str) -> Response:
    session = _get_session(session_id)
    content = build_xlsx(_result_or_409(session), session.result_meta)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":
                 'attachment; filename="ecartbe_rapport.xlsx"'},
    )


@app.get("/api/sessions/{session_id}/export.csv")
def export_csv(session_id: str) -> Response:
    session = _get_session(session_id)
    content = build_csv(_result_or_409(session),
                        label_col=session.result_meta.get("label_col"))
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition":
                 'attachment; filename="ecartbe_ecarts.csv"'},
    )
