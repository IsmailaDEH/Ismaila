"""Fournisseurs de modèles de langage — tous optionnels.

- ``none``      : aucun modèle ; l'assistant fonctionne en mode « référence » (déterministe).
- ``ollama``    : modèle local (http://127.0.0.1:11434), gratuit, hors ligne.
- ``openai``    : toute API compatible OpenAI (/chat/completions) — clé via QN_OPENAI_API_KEY.
- ``anthropic`` : API Claude — clé via QN_ANTHROPIC_API_KEY.

Les clés ne sont lues que dans l'environnement et ne sont jamais renvoyées au client.
"""
from __future__ import annotations

import os
from typing import Any

import httpx

from app.core.config import settings

SYSTEM_PROMPT = """Tu es l'assistant scientifique de QUANTUM NEXUS, un laboratoire numérique.
Réponds dans la langue de l'utilisateur ({lang}). Sois rigoureux, concis, et utilise LaTeX ($...$, $$...$$).
Structure OBLIGATOIRE de ta réponse, avec ces titres de niveau 3, en omettant ceux qui sont vides :
### Résultats calculés      (uniquement des valeurs présentes dans le CONTEXTE fourni, citées telles quelles)
### Hypothèses              (hypothèses du modèle ou que tu fais)
### Extraits des documents  (citations littérales des documents fournis, entre guillemets)
### Interprétation          (ton raisonnement et tes explications ; signale l'incertitude)
### Code                    (si du code est demandé : Python, NumPy/SciPy/Matplotlib, exécutable dans le bac à sable)
Règles : n'invente jamais de référence, DOI, valeur expérimentale ou résultat numérique ; si une information
manque, dis-le. Distingue clairement ce qui est calculé de ce qui est interprété."""


class ProviderError(RuntimeError):
    pass


def provider_status() -> dict[str, Any]:
    p = settings.llm_provider
    ok, detail = False, ""
    if p == "none":
        detail = "Aucun modèle configuré : mode référence (déterministe) actif."
    elif p == "ollama":
        try:
            r = httpx.get(f"{settings.ollama_url}/api/tags", timeout=3)
            models = [m.get("name") for m in r.json().get("models", [])]
            ok = r.status_code == 200
            detail = f"Ollama joignable ; modèles : {', '.join(models[:8]) or 'aucun'}"
        except Exception as exc:
            detail = f"Ollama injoignable ({exc.__class__.__name__})"
    elif p == "openai":
        ok = bool(os.environ.get("QN_OPENAI_API_KEY"))
        detail = "clé présente" if ok else "QN_OPENAI_API_KEY manquante"
    elif p == "anthropic":
        ok = bool(os.environ.get("QN_ANTHROPIC_API_KEY"))
        detail = "clé présente" if ok else "QN_ANTHROPIC_API_KEY manquante"
    else:
        detail = f"fournisseur inconnu : {p}"
    return {"provider": p, "model": settings.llm_model, "available": ok, "detail": detail}


def chat(messages: list[dict[str, str]], lang: str = "fr", max_tokens: int = 1500) -> str:
    p = settings.llm_provider
    system = SYSTEM_PROMPT.format(lang="français" if lang == "fr" else "English")
    try:
        if p == "ollama":
            r = httpx.post(f"{settings.ollama_url}/api/chat", timeout=180, json={
                "model": settings.llm_model or "llama3.1", "stream": False,
                "messages": [{"role": "system", "content": system}, *messages]})
            r.raise_for_status()
            return r.json()["message"]["content"]
        if p == "openai":
            key = os.environ.get("QN_OPENAI_API_KEY")
            if not key:
                raise ProviderError("QN_OPENAI_API_KEY manquante")
            r = httpx.post(f"{settings.openai_base_url.rstrip('/')}/chat/completions", timeout=180,
                           headers={"Authorization": f"Bearer {key}"},
                           json={"model": settings.llm_model or "gpt-4o-mini", "max_tokens": max_tokens,
                                 "messages": [{"role": "system", "content": system}, *messages]})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        if p == "anthropic":
            key = os.environ.get("QN_ANTHROPIC_API_KEY")
            if not key:
                raise ProviderError("QN_ANTHROPIC_API_KEY manquante")
            r = httpx.post("https://api.anthropic.com/v1/messages", timeout=180,
                           headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                           json={"model": settings.llm_model or "claude-sonnet-5-5", "max_tokens": max_tokens,
                                 "system": system, "messages": messages})
            r.raise_for_status()
            return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
    except httpx.HTTPError as exc:
        raise ProviderError(f"échec de l'appel au fournisseur {p} : {exc}") from exc
    raise ProviderError("aucun fournisseur configuré")
