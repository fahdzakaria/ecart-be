"""Sélection du provider et repli — tout est hors-ligne (appels mockés)."""

import pytest

from app import ai
from ecartbe.models import CompareResult

RESULT = CompareResult(rows=[], counts={"added": 0, "removed": 0,
                                        "modified": 0, "unchanged": 0},
                       pct_touched=0.0, impact_by_column={}, by_group=[],
                       anomalies=[])


@pytest.fixture(autouse=True)
def sans_cles(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ECARTBE_OLLAMA_URL", raising=False)
    monkeypatch.delenv("ECARTBE_AI_MODEL", raising=False)


def test_sans_cle_mode_regles():
    assert ai.ai_mode() == ("rules", None)
    out = ai.generate_summary(RESULT, {})
    assert out["mode"] == "rules"
    assert "0 modifiée" in out["text"]


def test_cle_anthropic_prioritaire(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-aussi")
    mode, model = ai.ai_mode()
    assert mode == "anthropic"
    assert model == "claude-sonnet-5"


def test_modele_surchargeable(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("ECARTBE_AI_MODEL", "gpt-4.1")
    assert ai.ai_mode() == ("openai", "gpt-4.1")


def test_ollama_sans_cle(monkeypatch):
    monkeypatch.setenv("ECARTBE_OLLAMA_URL", "http://host.docker.internal:11434")
    assert ai.ai_mode() == ("ollama", "mistral:7b")
    monkeypatch.setattr(ai, "_call_ollama",
                        lambda payload, model: "Synthèse locale gratuite.")
    out = ai.generate_summary(RESULT, {})
    assert out == {"mode": "ollama", "model": "mistral:7b",
                   "text": "Synthèse locale gratuite."}


def test_cle_cloud_prioritaire_sur_ollama(monkeypatch):
    monkeypatch.setenv("ECARTBE_OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert ai.ai_mode()[0] == "anthropic"


def test_echec_ollama_repli_sur_regles(monkeypatch):
    monkeypatch.setenv("ECARTBE_OLLAMA_URL", "http://localhost:11434")

    def boom(payload, model):
        raise RuntimeError("modèle non téléchargé")

    monkeypatch.setattr(ai, "_call_ollama", boom)
    out = ai.generate_summary(RESULT, {})
    assert out["mode"] == "rules"
    assert out["fallback_from"] == "ollama"


def test_appel_ia_mocke(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setattr(ai, "_call_anthropic",
                        lambda payload, model: "Synthèse générée par IA.")
    out = ai.generate_summary(RESULT, {})
    assert out == {"mode": "anthropic", "model": "claude-sonnet-5",
                   "text": "Synthèse générée par IA."}


def test_echec_ia_repli_sur_regles(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")

    def boom(payload, model):
        raise RuntimeError("clé invalide")

    monkeypatch.setattr(ai, "_call_anthropic", boom)
    out = ai.generate_summary(RESULT, {})
    assert out["mode"] == "rules"
    assert out["fallback_from"] == "anthropic"
    assert "clé invalide" in out["fallback_reason"]
    assert out["text"]  # une synthèse quand même
