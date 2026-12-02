"""Extraction de métadonnées PDF et génération BibTeX."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+[^\s\"<>.,;)\]])", re.I)
ARXIV_RE = re.compile(r"arXiv:\s?(\d{4}\.\d{4,5})(v\d+)?", re.I)


def extract_pdf(path: Path, max_pages: int = 60) -> dict[str, Any]:
    """Extrait texte + métadonnées d'un PDF. Ne devine rien : champs absents → vides.

    Les identifiants (DOI, arXiv) détectés dans le texte sont signalés comme « candidats »
    à vérifier (ils peuvent appartenir à une référence citée)."""
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            pass
    info = reader.metadata or {}
    pages = []
    for i, page in enumerate(reader.pages[:max_pages]):
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    text = "\n\n".join(pages)
    first = (pages[0] if pages else "")[:5000]
    doi = DOI_RE.search(first)
    arx = ARXIV_RE.search(first)
    title = (getattr(info, "title", None) or "").strip()
    author = (getattr(info, "author", None) or "").strip()
    return {
        "title": title, "authors": [a.strip() for a in re.split(r";|,| and ", author) if a.strip()] if author else [],
        "n_pages": len(reader.pages), "text": text,
        "doi_candidate": doi.group(1) if doi else None,
        "arxiv_candidate": arx.group(1) if arx else None,
        "pdf_metadata": {k: str(v) for k, v in dict(info).items()} if info else {},
    }


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def make_bibkey(authors: list[str], year: int | None, title: str) -> str:
    last = _ascii(authors[0].split()[-1]).lower() if authors else "anon"
    last = re.sub(r"[^a-z]", "", last) or "anon"
    word = next((w for w in re.findall(r"[A-Za-z]+", _ascii(title)) if len(w) > 3), "paper").lower()
    return f"{last}{year or 'nd'}{word}"


def _esc(s: str) -> str:
    return (s or "").replace("\\", "\\textbackslash{}").replace("{", "\\{").replace("}", "\\}") \
        .replace("&", "\\&").replace("%", "\\%").replace("$", "\\$").replace("#", "\\#").replace("_", "\\_")


def to_bibtex(p: dict[str, Any]) -> str:
    """BibTeX à partir des champs connus. N'ajoute jamais de champ inventé."""
    key = p.get("bibkey") or make_bibkey(p.get("authors") or [], p.get("year"), p.get("title") or "")
    entry = "article" if p.get("venue") and p.get("venue") != "arXiv" else "misc"
    fields: list[tuple[str, str]] = [("title", "{" + _esc(p.get("title", "")) + "}")]
    if p.get("authors"):
        fields.append(("author", " and ".join(_esc(a) for a in p["authors"])))
    if p.get("year"):
        fields.append(("year", str(p["year"])))
    if entry == "article":
        fields.append(("journal", _esc(p["venue"])))
    for k in ("volume", "pages"):
        if p.get(k):
            fields.append((k, _esc(str(p[k]))))
    if p.get("doi"):
        fields.append(("doi", p["doi"]))
    if p.get("arxiv_id"):
        fields += [("eprint", p["arxiv_id"]), ("archivePrefix", "arXiv")]
    if p.get("url"):
        fields.append(("url", p["url"]))
    if not p.get("metadata_verified"):
        fields.append(("note", "Métadonnées non vérifiées auprès d'une base bibliographique"))
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields)
    return f"@{entry}{{{key},\n{body}\n}}\n"


def compare_papers(papers: list[dict[str, Any]]) -> dict[str, Any]:
    """Comparaison factuelle : champs côte à côte, mots-clés partagés (fréquence dans résumé/texte)."""
    stop = set("the of and to in a is for on with that this we by are as an be from at our it which can these using".split()) | \
        set("le la les de des du et en un une est pour par sur dans que qui avec au aux ce ces".split())
    vocab = []
    for p in papers:
        words = re.findall(r"[a-zA-Zéèàùç]{4,}", ((p.get("abstract") or "") + " " + (p.get("fulltext") or "")[:20000]).lower())
        freq: dict[str, int] = {}
        for w in words:
            if w not in stop:
                freq[w] = freq.get(w, 0) + 1
        vocab.append(freq)
    common = set(vocab[0]) if vocab else set()
    for v in vocab[1:]:
        common &= set(v)
    ranked = sorted(common, key=lambda w: -sum(v.get(w, 0) for v in vocab))[:25]
    return {
        "fields": [{k: p.get(k) for k in ("id", "title", "authors", "year", "venue", "doi", "arxiv_id", "source")} for p in papers],
        "shared_keywords": ranked,
        "top_keywords": [sorted(v, key=lambda w: -v[w])[:15] for v in vocab],
        "method": "Fréquence de mots (≥4 lettres, hors mots vides) dans le résumé et le texte extrait ; aucune interprétation générée.",
    }
