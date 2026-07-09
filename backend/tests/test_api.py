import io

import openpyxl
import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import xlsx_bytes

client = TestClient(app)


def _compare_body(payload: dict, **overrides) -> dict:
    mapping = payload["mapping"]
    body = {
        "mappings": [{"left": m["left"], "right": m["right"]}
                     for m in mapping["mappings"]],
        "key_cols": mapping["suggested_keys"][:1],
    }
    body.update(overrides)
    return body


@pytest.fixture()
def demo_session():
    payload = client.post("/api/sessions/demo").json()
    yield payload
    client.delete(f"/api/sessions/{payload['session_id']}")


def test_flux_complet_sur_la_demo(demo_session):
    sid = demo_session["session_id"]
    assert demo_session["a"]["sheets"] == ["Métré GO", "Hypothèses"]
    assert demo_session["a"]["header_row"] == 3
    assert demo_session["a"]["row_count"] == 30
    assert len(demo_session["a"]["preview"]) == 8
    assert demo_session["mapping"]["suggested_keys"][0] == "N° poste"

    r = client.post(f"/api/sessions/{sid}/compare",
                    json=_compare_body(demo_session))
    assert r.status_code == 200
    result = r.json()
    assert result["counts"] == {"added": 4, "removed": 2,
                                "modified": 8, "unchanged": 20}
    assert result["row_count"] == 34
    assert result["impact_by_column"]["Total"]["delta"] == pytest.approx(18726.5)
    assert any(a["type"] == "duplicate_key" for a in result["anomalies"])

    # pagination et filtres
    rows = client.get(f"/api/sessions/{sid}/rows",
                      params={"status": "added"}).json()
    assert rows["total"] == 4
    assert all(r["status"] == "added" for r in rows["rows"])
    rows = client.get(f"/api/sessions/{sid}/rows",
                      params={"q": "linteaux"}).json()
    assert rows["total"] == 1
    assert rows["rows"][0]["match_method"] == "fuzzy"
    rows = client.get(f"/api/sessions/{sid}/rows",
                      params={"group": "02 Fondations"}).json()
    assert rows["total"] == 6  # 5 postes appariés + 1 ajouté

    page = client.get(f"/api/sessions/{sid}/rows",
                      params={"offset": 30, "limit": 2}).json()
    assert page["total"] == 34 and len(page["rows"]) == 2


def test_exports(demo_session):
    sid = demo_session["session_id"]
    # avant comparaison : 409 explicite
    assert client.get(f"/api/sessions/{sid}/export.xlsx").status_code == 409

    client.post(f"/api/sessions/{sid}/compare", json=_compare_body(demo_session))
    r = client.get(f"/api/sessions/{sid}/export.xlsx")
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"]
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Synthèse", "Écarts", "Anomalies"]

    r = client.get(f"/api/sessions/{sid}/export.csv")
    assert r.status_code == 200
    body = r.content.decode("utf-8").lstrip("﻿")
    assert body.splitlines()[0].startswith("statut;cle;libelle")


def test_upload_de_fichiers(tmp_path):
    content_a = xlsx_bytes([["Ref", "Libellé", "Qté"],
                            ["A1", "Béton", 10], ["A2", "Acier", 5]])
    content_b = xlsx_bytes([["Ref", "Libellé", "Qté"],
                            ["A1", "Béton", 12], ["A3", "Enduit", 2]])
    r = client.post("/api/sessions", files={
        "file_a": ("indice_a.xlsx", content_a,
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        "file_b": ("indice_b.xlsx", content_b,
                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    })
    assert r.status_code == 200
    payload = r.json()
    sid = payload["session_id"]

    r = client.post(f"/api/sessions/{sid}/compare", json=_compare_body(payload))
    assert r.json()["counts"] == {"added": 1, "removed": 1,
                                  "modified": 1, "unchanged": 0}
    assert client.delete(f"/api/sessions/{sid}").status_code == 204
    assert client.get(f"/api/sessions/{sid}/rows").status_code == 404


def test_changement_de_feuille(demo_session):
    sid = demo_session["session_id"]
    r = client.patch(f"/api/sessions/{sid}/sides/b", json={"sheet": "Hypothèses"})
    assert r.status_code == 200
    assert r.json()["b"]["sheet"] == "Hypothèses"
    # feuille inexistante -> message clair
    r = client.patch(f"/api/sessions/{sid}/sides/b", json={"sheet": "Inconnue"})
    assert r.status_code == 400
    assert "absente" in r.json()["detail"]


def test_fichier_illisible_et_extension(tmp_path):
    files = {"file_a": ("doc.pdf", b"%PDF-...", "application/pdf"),
             "file_b": ("b.xlsx", xlsx_bytes([["A"], [1]]), "application/octet-stream")}
    r = client.post("/api/sessions", files=files)
    assert r.status_code == 400
    assert "non pris en charge" in r.json()["detail"]


def test_taille_maximale(monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "0")
    content = xlsx_bytes([["A"], [1]])
    r = client.post("/api/sessions", files={
        "file_a": ("a.xlsx", content, "application/octet-stream"),
        "file_b": ("b.xlsx", content, "application/octet-stream")})
    assert r.status_code == 413
    assert "dépasse" in r.json()["detail"]


def test_statut_ia_et_synthese(demo_session, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ECARTBE_OLLAMA_URL", raising=False)
    assert client.get("/api/ai/status").json() == {"mode": "rules", "model": None}

    sid = demo_session["session_id"]
    # avant comparaison : 409
    assert client.post(f"/api/sessions/{sid}/summary").status_code == 409
    client.post(f"/api/sessions/{sid}/compare", json=_compare_body(demo_session))
    r = client.post(f"/api/sessions/{sid}/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "rules"
    assert "06 Planchers" in body["text"]
    assert "2 erreurs" in body["text"]


def test_session_inconnue():
    assert client.get("/api/sessions/introuvable/rows").status_code == 404
    assert client.delete("/api/sessions/introuvable").status_code == 404


def test_comparaison_sans_cle_valide(demo_session):
    sid = demo_session["session_id"]
    body = _compare_body(demo_session, key_cols=["Colonne fantôme"])
    r = client.post(f"/api/sessions/{sid}/compare", json=body)
    assert r.status_code == 400
    assert "clé" in r.json()["detail"]
