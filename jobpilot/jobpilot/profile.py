"""Chargement du profil maître (data/profile.yaml) et texte brut du CV."""
from __future__ import annotations

import os
from functools import lru_cache

import yaml

from . import DATA


@lru_cache(maxsize=1)
def load_profile(path: str | None = None) -> dict:
    p = path or os.environ.get("JOBPILOT_PROFILE") or str(DATA / "profile.yaml")
    with open(p, encoding="utf-8") as f:
        prof = yaml.safe_load(f)
    ident = prof["identite"]
    # Coordonnées privées : jamais dans le dépôt, seulement dans l'environnement.
    ident["email"] = os.environ.get("JOBPILOT_EMAIL", ident.get("email", ""))
    ident["telephone"] = os.environ.get("JOBPILOT_PHONE", ident.get("telephone", ""))
    return prof


def project_by_id(profile: dict) -> dict[str, dict]:
    return {p["id"]: p for p in profile["projets"]}


def profile_text(profile: dict) -> str:
    """Tout le profil à plat : sert à mesurer ce que le candidat peut légitimement revendiquer."""
    parts = [profile["identite"]["titre"], profile["objectif"], profile["langues"], profile["chiffres"]]
    for f in profile["formation"]:
        parts += [f["diplome"], f["lieu"], f.get("details", "")]
    for e in profile["experience"]:
        parts += [e["poste"], e["lieu"], *e["puces"]]
    for p in profile["projets"]:
        parts += [p["titre"], p["puce"], " ".join(p["tags"])]
    for g in profile["competences"]:
        parts += [g["groupe"], " ".join(g["items"])]
    return "\n".join(parts)
