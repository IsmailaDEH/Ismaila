"""Sources d'offres. Chaque source renvoie une liste de dicts normalisés :
{source, ext_id, titre, entreprise, lieu, url, description, contact_email, date}

- remotive, arbeitnow : API publiques sans clé (télétravail / Europe).
- adzuna : clé gratuite (ADZUNA_APP_ID, ADZUNA_APP_KEY), couvre la France.
- france_travail : API officielle France Travail (FT_CLIENT_ID, FT_CLIENT_SECRET).
- manuel : offre collée à la main (le plus utile pour les stages de labo, ABG, EURAXESS...).
"""
from __future__ import annotations

import hashlib
import html
import os
import re

import httpx

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
TIMEOUT = httpx.Timeout(20.0)


def clean_html(s: str) -> str:
    s = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", s)).strip()


def find_email(text: str) -> str:
    m = [e for e in EMAIL_RE.findall(text or "") if not e.lower().startswith(("noreply", "no-reply"))]
    return m[0].rstrip(".") if m else ""


def _offer(source, ext_id, titre, entreprise, lieu, url, description, date=""):
    desc = clean_html(description)
    return {"source": source, "ext_id": str(ext_id), "titre": titre or "", "entreprise": entreprise or "",
            "lieu": lieu or "", "url": url or "", "description": desc,
            "contact_email": find_email(desc), "date": date or ""}


def remotive(query: str, limit: int = 30, **_) -> list[dict]:
    r = httpx.get("https://remotive.com/api/remote-jobs", params={"search": query, "limit": limit}, timeout=TIMEOUT)
    r.raise_for_status()
    return [_offer("remotive", j["id"], j["title"], j["company_name"], j.get("candidate_required_location"),
                   j["url"], j.get("description", ""), j.get("publication_date", ""))
            for j in r.json().get("jobs", [])]


def arbeitnow(query: str, limit: int = 30, **_) -> list[dict]:
    r = httpx.get("https://www.arbeitnow.com/api/job-board-api", timeout=TIMEOUT)
    r.raise_for_status()
    q = [w.lower() for w in query.split()]
    out = []
    for j in r.json().get("data", []):
        blob = (j["title"] + " " + j.get("description", "") + " " + " ".join(j.get("tags", []))).lower()
        if all(w in blob for w in q):
            out.append(_offer("arbeitnow", j["slug"], j["title"], j["company_name"], j.get("location"),
                              j["url"], j.get("description", ""), str(j.get("created_at", ""))))
    return out[:limit]


def adzuna(query: str, limit: int = 30, lieu: str = "", pays: str = "fr", **_) -> list[dict]:
    app_id, key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and key):
        raise RuntimeError("ADZUNA_APP_ID / ADZUNA_APP_KEY non définis (clé gratuite sur developer.adzuna.com)")
    params = {"app_id": app_id, "app_key": key, "what": query, "results_per_page": min(limit, 50)}
    if lieu:
        params["where"] = lieu
    r = httpx.get(f"https://api.adzuna.com/v1/api/jobs/{pays}/search/1", params=params, timeout=TIMEOUT)
    r.raise_for_status()
    return [_offer("adzuna", j["id"], j["title"], j.get("company", {}).get("display_name"),
                   j.get("location", {}).get("display_name"), j["redirect_url"], j.get("description", ""),
                   j.get("created", "")) for j in r.json().get("results", [])]


def france_travail(query: str, limit: int = 30, **_) -> list[dict]:
    cid, secret = os.environ.get("FT_CLIENT_ID"), os.environ.get("FT_CLIENT_SECRET")
    if not (cid and secret):
        raise RuntimeError("FT_CLIENT_ID / FT_CLIENT_SECRET non définis (francetravail.io, API Offres d'emploi v2)")
    tok = httpx.post(
        "https://entreprise.francetravail.fr/connexion/oauth2/access_token",
        params={"realm": "/partenaire"},
        data={"grant_type": "client_credentials", "client_id": cid, "client_secret": secret,
              "scope": "api_offresdemploiv2 o2dsoffre"}, timeout=TIMEOUT)
    tok.raise_for_status()
    r = httpx.get("https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search",
                  params={"motsCles": query, "range": f"0-{min(limit, 150) - 1}"},
                  headers={"Authorization": f"Bearer {tok.json()['access_token']}"}, timeout=TIMEOUT)
    if r.status_code == 204:
        return []
    r.raise_for_status()
    out = []
    for j in r.json().get("resultats", []):
        contact = j.get("contact", {})
        o = _offer("france_travail", j["id"], j.get("intitule"), j.get("entreprise", {}).get("nom"),
                   j.get("lieuTravail", {}).get("libelle"),
                   j.get("origineOffre", {}).get("urlOrigine") or f"https://candidat.francetravail.fr/offres/recherche/detail/{j['id']}",
                   j.get("description", ""), j.get("dateCreation", ""))
        o["contact_email"] = contact.get("courriel") or o["contact_email"]
        out.append(o)
    return out


def manual(titre: str, entreprise: str, description: str, url: str = "", lieu: str = "",
           contact_email: str = "") -> dict:
    ext = hashlib.sha1((titre + entreprise + description[:200]).encode()).hexdigest()[:12]
    o = _offer("manuel", ext, titre, entreprise, lieu, url, description)
    if contact_email:
        o["contact_email"] = contact_email
    return o


SOURCES = {"remotive": remotive, "arbeitnow": arbeitnow, "adzuna": adzuna, "france_travail": france_travail}


def search(query: str, sources: list[str] | None = None, limit: int = 30, lieu: str = "") -> tuple[list[dict], dict]:
    """Interroge les sources ; une source en échec n'arrête pas les autres."""
    offers, errors = [], {}
    for name in sources or list(SOURCES):
        try:
            offers += SOURCES[name](query, limit=limit, lieu=lieu)
        except Exception as e:  # réseau, clé manquante, quota...
            errors[name] = f"{type(e).__name__}: {e}"[:300]
    return offers, errors
