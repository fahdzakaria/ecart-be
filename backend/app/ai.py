"""Fournisseurs de synthèse IA — clé optionnelle, repli par règles.

Priorité : ANTHROPIC_API_KEY, puis OPENAI_API_KEY, puis un serveur
Ollama local (ECARTBE_OLLAMA_URL — gratuit, illimité, aucune donnée ne
quitte la machine), sinon synthèse par règles (ecartbe.summary). Si
l'appel IA échoue, on retombe sur les règles en signalant la raison :
l'utilisateur a toujours une synthèse.
"""

import json
import os

import httpx

from ecartbe.models import CompareResult
from ecartbe.summary import build_ai_payload, build_rules_summary

_TIMEOUT = 30.0
_OLLAMA_TIMEOUT = 120.0  # un modèle local sur CPU/GPU intégré prend son temps
_DEFAULT_ANTHROPIC = "claude-sonnet-5"
_DEFAULT_OPENAI = "gpt-4o-mini"
_DEFAULT_OLLAMA = "mistral:7b"

PROMPT = """Tu es un ingénieur senior de bureau d'études structures. On te \
fournit un JSON d'agrégats issus de la comparaison de deux versions d'un \
même classeur Excel (typiquement un métré à l'indice A puis B) : compteurs, \
impacts par colonne et par lot, plus fortes variations, ajouts/suppressions, \
anomalies. Rédige une synthèse en français pour un collègue pressé : \
1) l'ampleur des changements, 2) où se situe l'impact (lots et postes qui \
pèsent), 3) les anomalies à vérifier en priorité. Entre 150 et 220 mots, en \
paragraphes de texte brut : pas de listes à puces, pas de tableau, aucune \
mise en forme Markdown (ni **gras** ni titres). N'invente aucun chiffre : \
utilise uniquement ceux du JSON, au format français (1 234,56)."""


def ai_mode() -> tuple[str, str | None]:
    """Mode actif : ('anthropic'|'openai'|'ollama'|'rules', modèle ou None)."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic", os.environ.get("ECARTBE_AI_MODEL") or _DEFAULT_ANTHROPIC
    if os.environ.get("OPENAI_API_KEY"):
        return "openai", os.environ.get("ECARTBE_AI_MODEL") or _DEFAULT_OPENAI
    if os.environ.get("ECARTBE_OLLAMA_URL"):
        return "ollama", os.environ.get("ECARTBE_AI_MODEL") or _DEFAULT_OLLAMA
    return "rules", None


def _call_anthropic(payload: dict, model: str) -> str:
    response = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
        },
        json={
            "model": model,
            "max_tokens": 1024,
            "system": PROMPT,
            "messages": [{"role": "user",
                          "content": json.dumps(payload, ensure_ascii=False)}],
        },
        timeout=_TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["content"][0]["text"].strip()


def _call_openai(payload: dict, model: str) -> str:
    response = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user",
                 "content": json.dumps(payload, ensure_ascii=False)},
            ],
        },
        timeout=_TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


def _call_ollama(payload: dict, model: str) -> str:
    """Serveur Ollama local — API compatible OpenAI, aucune clé requise."""
    base = os.environ["ECARTBE_OLLAMA_URL"].rstrip("/")
    response = httpx.post(
        f"{base}/v1/chat/completions",
        json={
            "model": model,
            # température basse : un petit modèle local a vite fait
            # d'enjoliver les chiffres, on le bride
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user",
                 "content": json.dumps(payload, ensure_ascii=False)},
            ],
        },
        timeout=_OLLAMA_TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


def generate_summary(result: CompareResult, meta: dict) -> dict:
    mode, model = ai_mode()
    if mode == "rules":
        return {"mode": "rules",
                "text": build_rules_summary(result, meta.get("label_col"),
                                            meta.get("total_col"))}
    payload = build_ai_payload(result, meta)
    try:
        # résolu à l'appel (et non figé dans un dict) : testable par monkeypatch
        call = {"anthropic": _call_anthropic, "openai": _call_openai,
                "ollama": _call_ollama}[mode]
        return {"mode": mode, "model": model, "text": call(payload, model)}
    except Exception as exc:  # repli : toujours une synthèse
        return {
            "mode": "rules",
            "fallback_from": mode,
            "fallback_reason": str(exc)[:200],
            "text": build_rules_summary(result, meta.get("label_col"),
                                        meta.get("total_col")),
        }
