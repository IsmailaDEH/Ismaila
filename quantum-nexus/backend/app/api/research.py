"""Centre de recherche : recherche publique, bibliothèque, PDF, annotations, BibTeX, comparaison."""
from __future__ import annotations

import hashlib
import re
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.db import Annotation, Paper, get_session, to_dict
from app.research.biblio import compare_papers, extract_pdf, make_bibkey, to_bibtex
from app.research.sources import SOURCES, ResearchUnavailable, crossref_by_doi

router = APIRouter(tags=["research"])


@router.get("/research/search")
async def search(q: str = Query(min_length=2, max_length=300), source: str = Query("arxiv", pattern="^(arxiv|crossref|openalex)$"),
                 n: int = Query(10, ge=1, le=50)) -> dict[str, Any]:
    try:
        items = await run_in_threadpool(SOURCES[source], q, n)
    except ResearchUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:  # format inattendu
        raise HTTPException(502, f"réponse inattendue de {source} : {exc.__class__.__name__}") from exc
    return {"source": source, "query": q, "results": items,
            "notice": "Résultats renvoyés tels quels par l'API publique ; aucune donnée ajoutée."}


class PaperIn(BaseModel):
    title: str = Field(min_length=1, max_length=2000)
    authors: list[str] = Field(default_factory=list, max_length=500)
    year: int | None = Field(default=None, ge=1500, le=2100)
    venue: str = Field(default="", max_length=300)
    doi: str | None = Field(default=None, max_length=200, pattern=r"^10\.\d{4,9}/\S+$")
    arxiv_id: str | None = Field(default=None, max_length=50)
    url: str | None = Field(default=None, max_length=500)
    abstract: str = Field(default="", max_length=50000)
    source: str = Field(default="manual", pattern="^(arxiv|crossref|openalex|pdf|manual)$")
    tags: list[str] = Field(default_factory=list)
    project_id: int | None = None


class PaperPatch(BaseModel):
    title: str | None = Field(default=None, max_length=2000)
    authors: list[str] | None = None
    year: int | None = Field(default=None, ge=1500, le=2100)
    venue: str | None = Field(default=None, max_length=300)
    doi: str | None = Field(default=None, max_length=200, pattern=r"^10\.\d{4,9}/\S+$")
    tags: list[str] | None = None
    read_status: str | None = Field(default=None, pattern="^(unread|reading|read)$")
    project_id: int | None = None
    bibkey: str | None = Field(default=None, pattern=r"^[A-Za-z][\w\-:]{1,99}$")


def _unique_key(db: Session, base: str, exclude: int | None = None) -> str:
    key, i = base, 0
    while True:
        q = select(Paper).where(Paper.bibkey == key)
        hit = db.scalar(q)
        if hit is None or hit.id == exclude:
            return key
        i += 1
        key = base + "abcdefghijklmnopqrstuvwxyz"[(i - 1) % 26] + ("" if i <= 26 else str(i))


def _out(p: Paper) -> dict[str, Any]:
    d = to_dict(p, exclude={"fulltext", "pdf_path"})
    d["has_pdf"] = bool(p.pdf_path)
    d["fulltext_chars"] = len(p.fulltext or "")
    d["n_annotations"] = len(p.annotations)
    return d


@router.get("/papers")
def list_papers(q: str | None = None, project_id: int | None = None, db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    stmt = select(Paper).order_by(Paper.updated_at.desc())
    if project_id is not None:
        stmt = stmt.where(Paper.project_id == project_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Paper.title.ilike(like), Paper.abstract.ilike(like), Paper.fulltext.ilike(like), Paper.venue.ilike(like)))
    return [_out(p) for p in db.scalars(stmt)]


@router.post("/papers", status_code=201)
def add_paper(body: PaperIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    if body.doi and db.scalar(select(Paper).where(Paper.doi == body.doi)):
        raise HTTPException(409, "cet article (DOI) est déjà dans la bibliothèque")
    if body.arxiv_id and db.scalar(select(Paper).where(Paper.arxiv_id == body.arxiv_id)):
        raise HTTPException(409, "cet article (arXiv) est déjà dans la bibliothèque")
    p = Paper(**body.model_dump())
    # « vérifié » uniquement si la fiche provient d'une API publique (et non d'une saisie manuelle)
    p.metadata_verified = body.source in ("arxiv", "crossref", "openalex")
    p.bibkey = _unique_key(db, make_bibkey(body.authors, body.year, body.title))
    db.add(p)
    db.commit()
    return _out(p)


@router.get("/papers/{pid}")
def get_paper(pid: int, include_text: bool = False, db: Session = Depends(get_session)) -> dict[str, Any]:
    p = db.get(Paper, pid)
    if p is None:
        raise HTTPException(404, "article introuvable")
    d = _out(p)
    if include_text:
        d["fulltext"] = p.fulltext
    d["annotations"] = [to_dict(a) for a in p.annotations]
    return d


@router.patch("/papers/{pid}")
def patch_paper(pid: int, body: PaperPatch, db: Session = Depends(get_session)) -> dict[str, Any]:
    p = db.get(Paper, pid)
    if p is None:
        raise HTTPException(404, "article introuvable")
    data = body.model_dump(exclude_unset=True)
    if any(k in data for k in ("title", "authors", "year", "venue", "doi")):
        p.metadata_verified = False  # modifié à la main
    if "bibkey" in data:
        data["bibkey"] = _unique_key(db, data["bibkey"], exclude=p.id)
    for k, v in data.items():
        setattr(p, k, v)
    db.commit()
    return _out(p)


@router.delete("/papers/{pid}")
def delete_paper(pid: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    p = db.get(Paper, pid)
    if p is None:
        raise HTTPException(404, "article introuvable")
    if p.pdf_path:
        f = settings.files_dir / "papers" / p.pdf_path
        if f.exists() and f.parent == settings.files_dir / "papers":
            f.unlink()
    db.delete(p)
    db.commit()
    return {"ok": True}


@router.post("/papers/upload", status_code=201)
async def upload_pdf(file: UploadFile = File(...), project_id: int | None = Form(None),
                     db: Session = Depends(get_session)) -> dict[str, Any]:
    raw = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"PDF trop volumineux (> {settings.max_upload_mb} Mo)")
    if not raw.startswith(b"%PDF"):
        raise HTTPException(415, "le fichier n'est pas un PDF")
    digest = hashlib.sha256(raw).hexdigest()
    name = f"{digest}.pdf"
    dest = settings.files_dir / "papers" / name
    existing = db.scalar(select(Paper).where(Paper.pdf_path == name))
    if existing:
        raise HTTPException(409, f"PDF déjà importé (article #{existing.id})")
    dest.write_bytes(raw)
    try:
        meta = await run_in_threadpool(extract_pdf, dest)
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(422, f"PDF illisible : {exc}") from exc
    fallback_title = re.sub(r"\.pdf$", "", file.filename or "document", flags=re.I)
    p = Paper(title=meta["title"] or fallback_title, authors=meta["authors"], source="pdf", pdf_path=name,
              fulltext=meta["text"][:2_000_000], project_id=project_id, metadata_verified=False,
              abstract="")
    p.bibkey = _unique_key(db, make_bibkey(p.authors, None, p.title))
    db.add(p)
    db.commit()
    d = _out(p)
    d["extraction"] = {"n_pages": meta["n_pages"], "doi_candidate": meta["doi_candidate"],
                       "arxiv_candidate": meta["arxiv_candidate"], "chars": len(meta["text"]),
                       "notice": "Identifiants détectés dans le texte : à confirmer (« Vérifier via Crossref »)."}
    return d


@router.post("/papers/{pid}/verify")
async def verify_paper(pid: int, doi: str = Query(pattern=r"^10\.\d{4,9}/\S+$"), db: Session = Depends(get_session)) -> dict[str, Any]:
    """Complète les métadonnées à partir de Crossref (source faisant autorité pour les DOI)."""
    p = db.get(Paper, pid)
    if p is None:
        raise HTTPException(404, "article introuvable")
    try:
        meta = await run_in_threadpool(crossref_by_doi, doi)
    except ResearchUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    if not meta:
        raise HTTPException(404, "DOI inconnu de Crossref")
    for k in ("title", "authors", "year", "venue", "doi", "url"):
        if meta.get(k):
            setattr(p, k, meta[k])
    if meta.get("abstract"):
        p.abstract = meta["abstract"]
    p.metadata_verified = True
    p.bibkey = _unique_key(db, make_bibkey(p.authors, p.year, p.title), exclude=p.id)
    db.commit()
    return _out(p)


@router.get("/papers/{pid}/pdf")
def get_pdf(pid: int, db: Session = Depends(get_session)) -> FileResponse:
    p = db.get(Paper, pid)
    if p is None or not p.pdf_path:
        raise HTTPException(404, "pas de PDF")
    f = settings.files_dir / "papers" / p.pdf_path
    if not f.exists():
        raise HTTPException(404, "fichier PDF manquant")
    return FileResponse(f, media_type="application/pdf")


@router.get("/papers/{pid}/bibtex")
def bibtex(pid: int, db: Session = Depends(get_session)) -> Response:
    p = db.get(Paper, pid)
    if p is None:
        raise HTTPException(404, "article introuvable")
    return Response(to_bibtex(to_dict(p)), media_type="text/plain; charset=utf-8")


@router.get("/bibtex")
def bibtex_all(project_id: int | None = None, db: Session = Depends(get_session)) -> Response:
    q = select(Paper)
    if project_id is not None:
        q = q.where(Paper.project_id == project_id)
    return Response("\n".join(to_bibtex(to_dict(p)) for p in db.scalars(q)), media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="bibliotheque.bib"'})


class AnnotationIn(BaseModel):
    page: int | None = Field(default=None, ge=1)
    quote: str = Field(default="", max_length=10000)
    comment: str = Field(default="", max_length=20000)
    color: str = Field(default="yellow", pattern="^(yellow|green|blue|pink|purple)$")


@router.post("/papers/{pid}/annotations", status_code=201)
def add_annotation(pid: int, body: AnnotationIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    if db.get(Paper, pid) is None:
        raise HTTPException(404, "article introuvable")
    a = Annotation(paper_id=pid, **body.model_dump())
    db.add(a)
    db.commit()
    return to_dict(a)


@router.patch("/annotations/{aid}")
def patch_annotation(aid: int, body: AnnotationIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    a = db.get(Annotation, aid)
    if a is None:
        raise HTTPException(404, "annotation introuvable")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(a, k, v)
    db.commit()
    return to_dict(a)


@router.delete("/annotations/{aid}")
def delete_annotation(aid: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    a = db.get(Annotation, aid)
    if a is None:
        raise HTTPException(404, "annotation introuvable")
    db.delete(a)
    db.commit()
    return {"ok": True}


class CompareIn(BaseModel):
    ids: list[int] = Field(min_length=2, max_length=8)


@router.post("/papers/compare")
def compare(body: CompareIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    papers = [db.get(Paper, i) for i in body.ids]
    if any(p is None for p in papers):
        raise HTTPException(404, "article introuvable")
    return compare_papers([to_dict(p) for p in papers])  # type: ignore[arg-type]
