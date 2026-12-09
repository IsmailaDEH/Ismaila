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


REQUIRED = {"identite": dict, "objectif": str, "formation": list, "experience": list, "projets": list,
            "competences": list, "langues": str, "chiffres": str}


def profile_path() -> str:
    return os.environ.get("JOBPILOT_PROFILE") or str(DATA / "profile.yaml")


def check_profile(data: dict) -> None:
    """Lève ValueError avec un message clair si le profil est incomplet."""
    if not isinstance(data, dict):
        raise ValueError("Le profil doit être un dictionnaire YAML")
    for k, t in REQUIRED.items():
        if not isinstance(data.get(k), t):
            raise ValueError(f"Champ « {k} » manquant ou mal formé (attendu : {t.__name__})")
    if not data["identite"].get("nom"):
        raise ValueError("identite.nom est obligatoire")
    ids = [p.get("id") for p in data["projets"]]
    for i, p in enumerate(data["projets"]):
        for k in ("id", "titre", "puce", "tags"):
            if not p.get(k):
                raise ValueError(f"Projet n°{i + 1} : champ « {k} » manquant")
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise ValueError(f"Identifiants de projet en double : {', '.join(sorted(dup))}")
    for g in data["competences"]:
        if not g.get("groupe") or not isinstance(g.get("items"), list):
            raise ValueError("Chaque groupe de compétences doit avoir « groupe » et une liste « items »")


def read_profile_text() -> str:
    with open(profile_path(), encoding="utf-8") as f:
        return f.read()


def save_profile_text(text: str) -> None:
    """Valide puis enregistre le YAML (copie de sauvegarde .bak de la version précédente)."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ValueError(f"YAML invalide : {e}") from e
    check_profile(data)
    path = profile_path()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f, open(path + ".bak", "w", encoding="utf-8") as b:
            b.write(f.read())
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    load_profile.cache_clear()
