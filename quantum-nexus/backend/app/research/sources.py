"""Clients pour API académiques publiques et gratuites : arXiv, Crossref, OpenAlex.

Règle : on ne renvoie QUE ce que les API renvoient. Aucune référence n'est inventée ; en cas
d'erreur réseau on renvoie une erreur explicite, jamais un résultat de substitution.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from app.core.config import settings

TIMEOUT = httpx.Timeout(15.0, connect=8.0)
ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


class ResearchUnavailable(RuntimeError):
    pass


def _ua() -> dict[str, str]:
    ua = "QuantumNexus/0.1 (local scientific workstation)"
    if settings.contact_mailto:  # « polite pool » Crossref/OpenAlex, uniquement si configuré
        ua += f" mailto:{settings.contact_mailto}"
    return {"User-Agent": ua}


def _get(url: str, params: dict[str, Any]) -> httpx.Response:
    if settings.research_offline:
        raise ResearchUnavailable("mode hors ligne (QN_RESEARCH_OFFLINE=1)")
    try:
        r = httpx.get(url, params=params, headers=_ua(), timeout=TIMEOUT, follow_redirects=True)
        r.raise_for_status()
        return r
    except httpx.HTTPError as exc:
        raise ResearchUnavailable(f"source injoignable : {exc}") from exc


# ----------------------------------------------------------------------------- arXiv
def parse_arxiv(xml_text: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_text)
    out = []
    for e in root.findall("a:entry", ATOM):
        raw_id = (e.findtext("a:id", "", ATOM) or "").strip()
        m = re.search(r"arxiv\.org/abs/(.+?)(v\d+)?$", raw_id)
        arxiv_id = m.group(1) if m else raw_id
        doi = e.findtext("arxiv:doi", None, ATOM)
        published = e.findtext("a:published", "", ATOM) or ""
        pdf = None
        for link in e.findall("a:link", ATOM):
            if link.get("title") == "pdf":
                pdf = link.get("href")
        out.append({
            "source": "arxiv",
            "title": " ".join((e.findtext("a:title", "", ATOM) or "").split()),
            "authors": [a.findtext("a:name", "", ATOM) for a in e.findall("a:author", ATOM)],
            "year": int(published[:4]) if published[:4].isdigit() else None,
            "venue": e.findtext("arxiv:journal_ref", "", ATOM) or "arXiv",
            "doi": doi.strip() if doi else None,
            "arxiv_id": arxiv_id,
            "url": raw_id or None,
            "pdf_url": pdf,
            "abstract": " ".join((e.findtext("a:summary", "", ATOM) or "").split()),
            "categories": [c.get("term") for c in e.findall("a:category", ATOM)],
        })
    return out


def search_arxiv(q: str, n: int = 10) -> list[dict[str, Any]]:
    r = _get("https://export.arxiv.org/api/query",
             {"search_query": f"all:{q}", "start": 0, "max_results": n, "sortBy": "relevance"})
    return parse_arxiv(r.text)


# ----------------------------------------------------------------------------- Crossref
def _strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


def parse_crossref(data: dict[str, Any]) -> list[dict[str, Any]]:
    items = data.get("message", {}).get("items", [])
    out = []
    for it in items:
        year = None
        for k in ("published-print", "published-online", "issued", "created"):
            dp = (it.get(k) or {}).get("date-parts")
            if dp and dp[0] and dp[0][0]:
                year = int(dp[0][0])
                break
        authors = []
        for a in it.get("author", []) or []:
            name = " ".join(x for x in (a.get("given"), a.get("family")) if x) or a.get("name", "")
            if name:
                authors.append(name)
        out.append({
            "source": "crossref",
            "title": _strip_tags((it.get("title") or [""])[0]),
            "authors": authors, "year": year,
            "venue": (it.get("container-title") or [""])[0] if it.get("container-title") else "",
            "doi": it.get("DOI"), "arxiv_id": None,
            "url": it.get("URL"), "pdf_url": None,
            "abstract": _strip_tags(it.get("abstract", "")),
            "type": it.get("type"), "volume": it.get("volume"), "pages": it.get("page"),
            "publisher": it.get("publisher"),
        })
    return out


def search_crossref(q: str, n: int = 10) -> list[dict[str, Any]]:
    r = _get("https://api.crossref.org/works", {"query": q, "rows": n})
    return parse_crossref(r.json())


def crossref_by_doi(doi: str) -> dict[str, Any] | None:
    r = _get(f"https://api.crossref.org/works/{doi}", {})
    items = parse_crossref({"message": {"items": [r.json().get("message", {})]}})
    return items[0] if items else None


# ----------------------------------------------------------------------------- OpenAlex
def _openalex_abstract(inv: dict[str, list[int]] | None) -> str:
    if not inv:
        return ""
    pos: dict[int, str] = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def parse_openalex(data: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for w in data.get("results", []):
        doi = w.get("doi")
        if doi and doi.startswith("https://doi.org/"):
            doi = doi[len("https://doi.org/"):]
        loc = w.get("primary_location") or {}
        src = (loc.get("source") or {}) if isinstance(loc, dict) else {}
        out.append({
            "source": "openalex",
            "title": w.get("display_name") or w.get("title") or "",
            "authors": [(a.get("author") or {}).get("display_name", "") for a in w.get("authorships", [])],
            "year": w.get("publication_year"),
            "venue": src.get("display_name", "") if src else "",
            "doi": doi, "arxiv_id": None,
            "url": w.get("id"), "pdf_url": (w.get("open_access") or {}).get("oa_url"),
            "abstract": _openalex_abstract(w.get("abstract_inverted_index")),
            "cited_by_count": w.get("cited_by_count"),
        })
    return out


def search_openalex(q: str, n: int = 10) -> list[dict[str, Any]]:
    r = _get("https://api.openalex.org/works", {"search": q, "per-page": n})
    return parse_openalex(r.json())


SOURCES = {"arxiv": search_arxiv, "crossref": search_crossref, "openalex": search_openalex}
