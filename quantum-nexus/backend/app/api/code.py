"""IDE : exécution isolée, historique, notebooks, exemples, figures."""
from __future__ import annotations

import re
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.db import Execution, Notebook, Project, ProjectFile, get_session, to_dict
from app.sandbox.examples import list_examples
from app.sandbox.executor import network_isolation_available, run_code

router = APIRouter(tags=["code"])


class RunCode(BaseModel):
    code: str = Field(max_length=200_000)
    project_id: int | None = None
    file_id: int | None = None
    timeout_s: float | None = Field(default=None, gt=0, le=120)


@router.post("/sandbox/run")
async def sandbox_run(body: RunCode, db: Session = Depends(get_session)) -> dict[str, Any]:
    if body.project_id is not None and db.get(Project, body.project_id) is None:
        raise HTTPException(404, "projet introuvable")
    if body.file_id is not None and db.get(ProjectFile, body.file_id) is None:
        raise HTTPException(404, "fichier introuvable")
    res = await run_in_threadpool(run_code, body.code, body.timeout_s)
    ex = Execution(project_id=body.project_id, file_id=body.file_id, code=body.code, status=res.status,
                   stdout=res.stdout, stderr=res.stderr, figures=res.figures, duration_s=res.duration_s,
                   exit_code=res.exit_code)
    db.add(ex)
    db.commit()
    out = res.to_dict()
    out["id"] = ex.id
    out["figure_urls"] = [f"/api/figures/{f}" for f in res.figures]
    return out


@router.get("/sandbox/info")
def sandbox_info() -> dict[str, Any]:
    return {"timeout_s": settings.sandbox_timeout_s, "memory_mb": settings.sandbox_memory_mb,
            "network_isolated": network_isolation_available(),
            "modules": ["numpy", "scipy", "sympy", "matplotlib", "stdlib"]}


@router.get("/executions")
def list_executions(project_id: int | None = None, limit: int = Query(50, le=500), db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    q = select(Execution).order_by(Execution.created_at.desc()).limit(limit)
    if project_id is not None:
        q = q.where(Execution.project_id == project_id)
    return [to_dict(e) for e in db.scalars(q)]


@router.get("/executions/{eid}")
def get_execution(eid: int, db: Session = Depends(get_session)) -> dict[str, Any]:
    e = db.get(Execution, eid)
    if e is None:
        raise HTTPException(404, "exécution introuvable")
    return to_dict(e)


FIG_RE = re.compile(r"^[0-9a-f]{32}\.png$")


@router.get("/figures/{name}")
def get_figure(name: str) -> FileResponse:
    if not FIG_RE.match(name):
        raise HTTPException(400, "nom invalide")
    path = settings.files_dir / "figures" / name
    if not path.exists():
        raise HTTPException(404, "figure introuvable")
    return FileResponse(path, media_type="image/png")


@router.get("/examples")
def examples() -> list[dict[str, Any]]:
    return list_examples()


# ----------------------------------------------------------------------------- notebooks
class Cell(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8], max_length=40)
    type: str = Field(default="code", pattern="^(code|markdown)$")
    source: str = Field(default="", max_length=100_000)
    outputs: dict[str, Any] | None = None


class NotebookIn(BaseModel):
    title: str = Field(default="Notebook", min_length=1, max_length=200)
    project_id: int | None = None
    cells: list[Cell] = Field(default_factory=list, max_length=300)


class NotebookPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    cells: list[Cell] | None = Field(default=None, max_length=300)


@router.get("/notebooks")
def list_notebooks(project_id: int | None = None, db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    q = select(Notebook).order_by(Notebook.updated_at.desc())
    if project_id is not None:
        q = q.where(Notebook.project_id == project_id)
    return [to_dict(n) for n in db.scalars(q)]


@router.post("/notebooks", status_code=201)
def create_notebook(body: NotebookIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    if body.project_id is not None and db.get(Project, body.project_id) is None:
        raise HTTPException(404, "projet introuvable")
    cells = [c.model_dump() for c in body.cells] or [
        Cell(type="markdown", source="# Nouveau notebook\n\nLes cellules sont rejouées **dans l'ordre** dans le bac à sable isolé : "
             "le résultat est reproductible.").model_dump(),
        Cell(type="code", source="import numpy as np\nx = np.linspace(0, 1, 5)\nprint(x)").model_dump()]
    n = Notebook(title=body.title, project_id=body.project_id, cells=cells)
    db.add(n)
    db.commit()
    return to_dict(n)


@router.get("/notebooks/{nid}")
def get_notebook(nid: int, db: Session = Depends(get_session)) -> dict[str, Any]:
    n = db.get(Notebook, nid)
    if n is None:
        raise HTTPException(404, "notebook introuvable")
    return to_dict(n)


@router.patch("/notebooks/{nid}")
def patch_notebook(nid: int, body: NotebookPatch, db: Session = Depends(get_session)) -> dict[str, Any]:
    n = db.get(Notebook, nid)
    if n is None:
        raise HTTPException(404, "notebook introuvable")
    if body.title is not None:
        n.title = body.title
    if body.cells is not None:
        n.cells = [c.model_dump() for c in body.cells]
    db.commit()
    return to_dict(n)


@router.delete("/notebooks/{nid}")
def delete_notebook(nid: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    n = db.get(Notebook, nid)
    if n is None:
        raise HTTPException(404, "notebook introuvable")
    db.delete(n)
    db.commit()
    return {"ok": True}


class RunNotebook(BaseModel):
    upto: int | None = Field(default=None, ge=0)  # exécuter jusqu'à cette cellule incluse (index)


@router.post("/notebooks/{nid}/run")
async def run_notebook(nid: int, body: RunNotebook, db: Session = Depends(get_session)) -> dict[str, Any]:
    """Rejoue les cellules de code dans l'ordre (état partagé) jusqu'à ``upto``.

    Modèle d'exécution déterministe : chaque exécution repart d'un interpréteur vierge, ce qui
    garantit que le notebook est reproductible (pas d'état caché)."""
    n = db.get(Notebook, nid)
    if n is None:
        raise HTTPException(404, "notebook introuvable")
    cells = list(n.cells)
    last = len(cells) - 1 if body.upto is None else min(body.upto, len(cells) - 1)
    code_idx = [i for i, c in enumerate(cells[: last + 1]) if c.get("type") == "code"]
    if not code_idx:
        return to_dict(n)
    res = await run_in_threadpool(run_code, [cells[i]["source"] for i in code_idx], None)
    failed = False
    for k, i in enumerate(code_idx):
        co = res.cells[k]
        if failed or k >= res.cells_reached:
            status = "skipped"
        elif "Traceback (most recent call last)" in co.stderr or "[sandbox]" in co.stderr or \
                (k == res.cells_reached - 1 and res.status != "ok"):
            status, failed = "error", True
        else:
            status = "ok"
        cells[i] = {**cells[i], "outputs": {
            "stdout": co.stdout, "stderr": co.stderr, "figures": [f"/api/figures/{f}" for f in co.figures],
            "status": status, "run_index": k + 1}}
    n.cells = cells
    db.add(Execution(project_id=n.project_id, code="\n\n# ---- cellule ----\n".join(cells[i]["source"] for i in code_idx),
                     status=res.status, stdout=res.stdout, stderr=res.stderr, figures=res.figures,
                     duration_s=res.duration_s, exit_code=res.exit_code))
    db.commit()
    out = to_dict(n)
    out["run"] = {"status": res.status, "duration_s": res.duration_s, "network_isolated": res.network_isolated}
    return out
