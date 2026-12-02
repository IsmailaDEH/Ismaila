"""Rapports scientifiques : édition versionnée et rendu (Markdown, HTML, LaTeX, PDF)."""
from __future__ import annotations

import shutil
import subprocess
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.db import Paper, Project, Report, ReportVersion, SimulationRun, get_session, session_factory, to_dict
from app.reports.render import TEMPLATES, RenderContext, build, capabilities, resolve

router = APIRouter(tags=["reports"])


class ReportIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    author: str = Field(default="", max_length=200)
    template: str = Field(default="article", pattern="^(article|lab|thesis|internship|blank)$")
    language: str = Field(default="fr", pattern="^(fr|en)$")
    content: str | None = Field(default=None, max_length=2_000_000)
    project_id: int | None = None


class ReportPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    author: str | None = Field(default=None, max_length=200)
    language: str | None = Field(default=None, pattern="^(fr|en)$")
    content: str | None = Field(default=None, max_length=2_000_000)
    project_id: int | None = None


@router.get("/reports/templates")
def templates() -> list[dict[str, Any]]:
    return [{"id": k, "label": v["label"], "fr": v["fr"], "en": v["en"]} for k, v in TEMPLATES.items()]


@router.get("/reports/capabilities")
def report_caps() -> dict[str, Any]:
    return capabilities()


@router.get("/reports")
def list_reports(project_id: int | None = None, db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    q = select(Report).order_by(Report.updated_at.desc())
    if project_id is not None:
        q = q.where(Report.project_id == project_id)
    return [to_dict(r, exclude={"content"}) for r in db.scalars(q)]


@router.post("/reports", status_code=201)
def create_report(body: ReportIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    if body.project_id is not None and db.get(Project, body.project_id) is None:
        raise HTTPException(404, "projet introuvable")
    content = body.content
    if content is None:
        content = TEMPLATES.get(body.template, {}).get(body.language, "") if body.template != "blank" else ""
    r = Report(title=body.title, author=body.author, template=body.template, language=body.language,
               content=content, project_id=body.project_id)
    db.add(r)
    db.commit()
    return to_dict(r)


@router.get("/reports/{rid}")
def get_report(rid: int, db: Session = Depends(get_session)) -> dict[str, Any]:
    r = db.get(Report, rid)
    if r is None:
        raise HTTPException(404, "rapport introuvable")
    return to_dict(r)


@router.patch("/reports/{rid}")
def patch_report(rid: int, body: ReportPatch, db: Session = Depends(get_session)) -> dict[str, Any]:
    r = db.get(Report, rid)
    if r is None:
        raise HTTPException(404, "rapport introuvable")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    db.commit()
    return to_dict(r)


@router.delete("/reports/{rid}")
def delete_report(rid: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    r = db.get(Report, rid)
    if r is None:
        raise HTTPException(404, "rapport introuvable")
    db.delete(r)
    db.commit()
    return {"ok": True}


class CommitIn(BaseModel):
    message: str = Field(default="", max_length=300)


@router.post("/reports/{rid}/versions", status_code=201)
def commit_version(rid: int, body: CommitIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    r = db.get(Report, rid)
    if r is None:
        raise HTTPException(404, "rapport introuvable")
    v = ReportVersion(report_id=r.id, version=r.version, title=r.title, content=r.content, message=body.message)
    r.version += 1
    db.add(v)
    db.commit()
    return to_dict(v)


@router.get("/reports/{rid}/versions")
def list_versions(rid: int, db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return [to_dict(v) for v in db.scalars(select(ReportVersion).where(ReportVersion.report_id == rid).order_by(ReportVersion.version.desc()))]


@router.post("/reports/{rid}/versions/{version}/restore")
def restore_version(rid: int, version: int, db: Session = Depends(get_session)) -> dict[str, Any]:
    r = db.get(Report, rid)
    v = db.scalar(select(ReportVersion).where(ReportVersion.report_id == rid, ReportVersion.version == version))
    if r is None or v is None:
        raise HTTPException(404, "version introuvable")
    db.add(ReportVersion(report_id=r.id, version=r.version, title=r.title, content=r.content, message="avant restauration"))
    r.version += 1
    r.title, r.content = v.title, v.content
    db.commit()
    return to_dict(r)


def _context(lang: str) -> RenderContext:
    def get_run(rid: int) -> dict[str, Any] | None:
        with session_factory() as s:
            run = s.get(SimulationRun, rid)
            return to_dict(run) if run else None
    with session_factory() as s:
        bib = [to_dict(p) for p in s.scalars(select(Paper))]
    return RenderContext(get_run=get_run, bib_entries=bib, lang=lang)


MEDIA = {"md": "text/markdown", "html": "text/html", "tex": "application/x-tex", "pdf": "application/pdf"}


@router.post("/reports/{rid}/render")
async def render(rid: int, format: str = Query("html", pattern="^(md|html|tex|pdf)$"), download: bool = False,
                 db: Session = Depends(get_session)) -> FileResponse:
    r = db.get(Report, rid)
    if r is None:
        raise HTTPException(404, "rapport introuvable")
    rep = {**to_dict(r), "date": date.today().isoformat()}
    outdir = settings.files_dir / "reports"
    try:
        path, warnings = await run_in_threadpool(build, rep, _context(r.language), format, outdir)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(503, str(exc)) from exc
    except subprocess.CalledProcessError as exc:
        raise HTTPException(500, f"échec de la conversion ({exc.cmd[0]})") from exc
    workdir = path.parent
    headers = {"X-Report-Warnings": " | ".join(warnings)[:2000].encode("ascii", "backslashreplace").decode()}
    disp = "attachment" if download else "inline"
    return FileResponse(path, media_type=MEDIA[format], headers=headers, filename=path.name, content_disposition_type=disp,
                        background=BackgroundTask(shutil.rmtree, workdir, True))


class PreviewIn(BaseModel):
    content: str = Field(max_length=2_000_000)
    language: str = Field(default="fr", pattern="^(fr|en)$")


@router.post("/reports/preview/resolve")
async def preview_resolve(body: PreviewIn) -> dict[str, Any]:
    """Résout les directives pour l'aperçu en direct (figures renvoyées en données de tracé)."""
    ctx = _context(body.language)
    import re as _re

    runs: dict[int, dict[str, Any]] = {}
    for m in _re.finditer(r"run=(\d+)", body.content):
        rid = int(m.group(1))
        if rid not in runs:
            run = ctx.get_run(rid)
            if run:
                runs[rid] = {"id": rid, "simulation": run["simulation"], "seed": run["seed"],
                             "plots": run["result"].get("plots", []), "tables": run["result"].get("tables", []),
                             "scalars": run["result"].get("scalars", {}), "params": run["params"],
                             "validation": run["result"].get("validation", [])}
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        # on ne rend pas les PNG pour l'aperçu : remplacement des figures par des marqueurs
        content = _re.sub(r"\{\{\s*figure:", "{{figure:", body.content)
        res = await run_in_threadpool(_resolve_light, content, ctx, Path(td))
    return {"markdown": res[0], "warnings": res[1], "runs": runs,
            "bib": {e["bibkey"]: {"title": e["title"], "authors": e["authors"], "year": e["year"], "venue": e["venue"], "doi": e["doi"]}
                    for e in ctx.bib_entries if e.get("bibkey")}}


def _resolve_light(content: str, ctx: RenderContext, td: Any) -> tuple[str, list[str]]:
    r = resolve(content, ctx, td)
    # remplace les images PNG (inaccessibles depuis le navigateur) par un marqueur interactif
    import re as _re
    md = _re.sub(r"!\[(Figure \d+)[^\]]*\]\(fig\d+\.png\)\{[^}]*\}", lambda m: f"[[{m.group(1)}]]", r.markdown)
    return md, r.warnings
