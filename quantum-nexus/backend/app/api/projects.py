"""Projets, tâches, notes, fichiers (versionnés), tableau de bord, sauvegarde/restauration, réglages."""
from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import (Execution, FileVersion, Note, Notebook, Paper, Project, ProjectFile, Report,
                         ReportVersion, Setting, SimulationRun, Task, get_session, to_dict)

router = APIRouter(tags=["projects"])

FORMAT_VERSION = 1


# ----------------------------------------------------------------------------- projets
class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20000)
    objectives: str = Field(default="", max_length=20000)
    status: str = Field(default="active", pattern="^(active|paused|done|archived)$")
    tags: list[str] = Field(default_factory=list, max_length=30)
    color: str = Field(default="#5b8cff", pattern=r"^#[0-9a-fA-F]{6}$")


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=20000)
    objectives: str | None = Field(default=None, max_length=20000)
    status: str | None = Field(default=None, pattern="^(active|paused|done|archived)$")
    tags: list[str] | None = None
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


def _project_out(p: Project, db: Session) -> dict[str, Any]:
    d = to_dict(p)
    d["counts"] = {
        "runs": db.scalar(select(func.count()).select_from(SimulationRun).where(SimulationRun.project_id == p.id)),
        "tasks": db.scalar(select(func.count()).select_from(Task).where(Task.project_id == p.id)),
        "tasks_done": db.scalar(select(func.count()).select_from(Task).where(Task.project_id == p.id, Task.status == "done")),
        "files": db.scalar(select(func.count()).select_from(ProjectFile).where(ProjectFile.project_id == p.id)),
        "reports": db.scalar(select(func.count()).select_from(Report).where(Report.project_id == p.id)),
        "notes": db.scalar(select(func.count()).select_from(Note).where(Note.project_id == p.id)),
    }
    return d


def _get_project(db: Session, pid: int) -> Project:
    p = db.get(Project, pid)
    if p is None:
        raise HTTPException(404, "projet introuvable")
    return p


@router.get("/projects")
def list_projects(db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return [_project_out(p, db) for p in db.scalars(select(Project).order_by(Project.updated_at.desc()))]


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    p = Project(**body.model_dump())
    db.add(p)
    db.flush()
    db.add(ProjectFile(project_id=p.id, path="main.py", content=STARTER_CODE))
    db.commit()
    return _project_out(p, db)


STARTER_CODE = '''"""Point de départ du projet — exécuté dans le bac à sable isolé."""
import numpy as np
import matplotlib.pyplot as plt

x = np.linspace(0, 2 * np.pi, 400)
plt.plot(x, np.sin(x), label="sin x")
plt.legend(); plt.title("Premier graphique")
plt.show()
print("Intégrale de sin sur [0, π] ≈", np.trapezoid(np.sin(x[x <= np.pi]), x[x <= np.pi]))
'''


@router.get("/projects/{pid}")
def get_project(pid: int, db: Session = Depends(get_session)) -> dict[str, Any]:
    return _project_out(_get_project(db, pid), db)


@router.patch("/projects/{pid}")
def patch_project(pid: int, body: ProjectPatch, db: Session = Depends(get_session)) -> dict[str, Any]:
    p = _get_project(db, pid)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    return _project_out(p, db)


@router.delete("/projects/{pid}")
def delete_project(pid: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    db.delete(_get_project(db, pid))
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------------------------- tâches
def _check_date(v: str | None) -> str | None:
    if v in (None, ""):
        return None
    date.fromisoformat(v)
    return v


PATH_RE = re.compile(r"^(?!/)(?!.*\.\.)[\w\-. /]{1,200}$")


def _check_path(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    if not PATH_RE.match(v):
        raise ValueError("chemin invalide (pas de '..', pas de chemin absolu)")
    return v


DateStr = Annotated[str | None, AfterValidator(_check_date)]
PathStr = Annotated[str, AfterValidator(_check_path)]
OptPathStr = Annotated[str | None, AfterValidator(_check_path)]


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    kind: str = Field(default="task", pattern="^(task|goal|milestone|event)$")
    status: str = Field(default="todo", pattern="^(todo|doing|done)$")
    priority: int = Field(default=2, ge=1, le=3)
    due_date: DateStr = None
    description: str = Field(default="", max_length=10000)



class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    kind: str | None = Field(default=None, pattern="^(task|goal|milestone|event)$")
    status: str | None = Field(default=None, pattern="^(todo|doing|done)$")
    priority: int | None = Field(default=None, ge=1, le=3)
    due_date: DateStr = None
    description: str | None = Field(default=None, max_length=10000)



@router.get("/projects/{pid}/tasks")
def list_tasks(pid: int, db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    _get_project(db, pid)
    return [to_dict(t) for t in db.scalars(select(Task).where(Task.project_id == pid).order_by(Task.due_date.is_(None), Task.due_date, Task.priority))]


@router.get("/tasks")
def all_tasks(db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    """Toutes les tâches (vue calendrier)."""
    out = []
    for t, p in db.execute(select(Task, Project).join(Project)):
        d = to_dict(t)
        d["project_name"], d["project_color"] = p.name, p.color
        out.append(d)
    return out


@router.post("/projects/{pid}/tasks", status_code=201)
def create_task(pid: int, body: TaskIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    _get_project(db, pid)
    t = Task(project_id=pid, **body.model_dump())
    db.add(t)
    db.commit()
    return to_dict(t)


@router.patch("/tasks/{tid}")
def patch_task(tid: int, body: TaskPatch, db: Session = Depends(get_session)) -> dict[str, Any]:
    t = db.get(Task, tid)
    if t is None:
        raise HTTPException(404, "tâche introuvable")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    db.commit()
    return to_dict(t)


@router.delete("/tasks/{tid}")
def delete_task(tid: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    t = db.get(Task, tid)
    if t is None:
        raise HTTPException(404, "tâche introuvable")
    db.delete(t)
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------------------------- notes
class NoteIn(BaseModel):
    title: str = Field(default="", max_length=300)
    content: str = Field(default="", max_length=200000)
    tags: list[str] = Field(default_factory=list)
    paper_id: int | None = None


@router.get("/notes")
def list_notes(project_id: int | None = None, paper_id: int | None = None, db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    q = select(Note).order_by(Note.updated_at.desc())
    if project_id is not None:
        q = q.where(Note.project_id == project_id)
    if paper_id is not None:
        q = q.where(Note.paper_id == paper_id)
    return [to_dict(n) for n in db.scalars(q)]


@router.post("/notes", status_code=201)
def create_note(body: NoteIn, project_id: int | None = None, db: Session = Depends(get_session)) -> dict[str, Any]:
    if project_id is not None:
        _get_project(db, project_id)
    n = Note(project_id=project_id, **body.model_dump())
    db.add(n)
    db.commit()
    return to_dict(n)


@router.patch("/notes/{nid}")
def patch_note(nid: int, body: NoteIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    n = db.get(Note, nid)
    if n is None:
        raise HTTPException(404, "note introuvable")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(n, k, v)
    db.commit()
    return to_dict(n)


@router.delete("/notes/{nid}")
def delete_note(nid: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    n = db.get(Note, nid)
    if n is None:
        raise HTTPException(404, "note introuvable")
    db.delete(n)
    db.commit()
    return {"ok": True}


# ----------------------------------------------------------------------------- fichiers
class FileIn(BaseModel):
    path: PathStr = Field(max_length=200)
    content: str = Field(default="", max_length=1_000_000)
    language: str = Field(default="python", pattern="^(python|markdown|text|json|csv|latex)$")



class FilePatch(BaseModel):
    path: OptPathStr = None
    content: str | None = Field(default=None, max_length=1_000_000)
    snapshot: bool = False  # créer une version même sans changement de contenu



@router.get("/projects/{pid}/files")
def list_files(pid: int, db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    _get_project(db, pid)
    return [to_dict(f) for f in db.scalars(select(ProjectFile).where(ProjectFile.project_id == pid).order_by(ProjectFile.path))]


@router.post("/projects/{pid}/files", status_code=201)
def create_file(pid: int, body: FileIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    _get_project(db, pid)
    if db.scalar(select(ProjectFile).where(ProjectFile.project_id == pid, ProjectFile.path == body.path)):
        raise HTTPException(409, "un fichier porte déjà ce nom")
    f = ProjectFile(project_id=pid, **body.model_dump())
    db.add(f)
    db.commit()
    return to_dict(f)


@router.get("/files/{fid}")
def get_file(fid: int, db: Session = Depends(get_session)) -> dict[str, Any]:
    f = db.get(ProjectFile, fid)
    if f is None:
        raise HTTPException(404, "fichier introuvable")
    return to_dict(f)


@router.patch("/files/{fid}")
def patch_file(fid: int, body: FilePatch, db: Session = Depends(get_session)) -> dict[str, Any]:
    f = db.get(ProjectFile, fid)
    if f is None:
        raise HTTPException(404, "fichier introuvable")
    if body.path is not None and body.path != f.path:
        if db.scalar(select(ProjectFile).where(ProjectFile.project_id == f.project_id, ProjectFile.path == body.path)):
            raise HTTPException(409, "un fichier porte déjà ce nom")
        f.path = body.path
    if body.content is not None and (body.content != f.content or body.snapshot):
        # versionnage : on archive l'ancien contenu (au plus 1 version / 2 min sauf snapshot explicite)
        last = db.scalar(select(FileVersion).where(FileVersion.file_id == f.id).order_by(FileVersion.version.desc()))
        recent = last is not None and (datetime.now(timezone.utc) - last.created_at.replace(tzinfo=timezone.utc)) < timedelta(minutes=2)
        if body.snapshot or not recent:
            db.add(FileVersion(file_id=f.id, version=f.version, content=f.content))
            f.version += 1
        f.content = body.content
    db.commit()
    return to_dict(f)


@router.delete("/files/{fid}")
def delete_file(fid: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    f = db.get(ProjectFile, fid)
    if f is None:
        raise HTTPException(404, "fichier introuvable")
    db.delete(f)
    db.commit()
    return {"ok": True}


@router.get("/files/{fid}/versions")
def file_versions(fid: int, db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return [to_dict(v) for v in db.scalars(select(FileVersion).where(FileVersion.file_id == fid).order_by(FileVersion.version.desc()))]


@router.post("/files/{fid}/restore/{version}")
def restore_file_version(fid: int, version: int, db: Session = Depends(get_session)) -> dict[str, Any]:
    f = db.get(ProjectFile, fid)
    v = db.scalar(select(FileVersion).where(FileVersion.file_id == fid, FileVersion.version == version))
    if f is None or v is None:
        raise HTTPException(404, "version introuvable")
    db.add(FileVersion(file_id=f.id, version=f.version, content=f.content))
    f.version += 1
    f.content = v.content
    db.commit()
    return to_dict(f)


# ----------------------------------------------------------------------------- tableau de bord
@router.get("/dashboard")
def dashboard(db: Session = Depends(get_session)) -> dict[str, Any]:
    def count(model: Any, *where: Any) -> int:
        return int(db.scalar(select(func.count()).select_from(model).where(*where)) or 0)
    today = date.today()
    upcoming = []
    for t, p in db.execute(select(Task, Project).join(Project).where(Task.status != "done", Task.due_date.is_not(None))
                           .order_by(Task.due_date).limit(8)):
        d = to_dict(t)
        d["project_name"] = p.name
        d["overdue"] = t.due_date is not None and t.due_date < today.isoformat()
        upcoming.append(d)
    # activité des 30 derniers jours (simulations + exécutions)
    since = datetime.now(timezone.utc) - timedelta(days=30)
    act: dict[str, dict[str, int]] = {}
    for (ts,) in db.execute(select(SimulationRun.created_at).where(SimulationRun.created_at >= since)):
        act.setdefault(ts.date().isoformat(), {"runs": 0, "executions": 0})["runs"] += 1
    for (ts,) in db.execute(select(Execution.created_at).where(Execution.created_at >= since)):
        act.setdefault(ts.date().isoformat(), {"runs": 0, "executions": 0})["executions"] += 1
    days = [(today - timedelta(days=i)).isoformat() for i in range(29, -1, -1)]
    by_sim = [{"simulation": s, "count": c} for s, c in
              db.execute(select(SimulationRun.simulation, func.count()).group_by(SimulationRun.simulation).order_by(func.count().desc()).limit(10))]
    recent_runs = [{"id": r.id, "name": r.name, "simulation": r.simulation, "created_at": r.created_at.isoformat(),
                    "all_checks_passed": r.all_checks_passed, "project_id": r.project_id}
                   for r in db.scalars(select(SimulationRun).order_by(SimulationRun.created_at.desc()).limit(8))]
    return {
        "counts": {"projects": count(Project), "active_projects": count(Project, Project.status == "active"),
                   "runs": count(SimulationRun), "runs_validated": count(SimulationRun, SimulationRun.all_checks_passed.is_(True)),
                   "executions": count(Execution), "papers": count(Paper), "reports": count(Report),
                   "tasks": count(Task), "tasks_done": count(Task, Task.status == "done"), "notes": count(Note)},
        "upcoming": upcoming,
        "activity": [{"day": d, **act.get(d, {"runs": 0, "executions": 0})} for d in days],
        "by_simulation": by_sim,
        "recent_runs": recent_runs,
    }


# ----------------------------------------------------------------------------- export / import
def _project_bundle(db: Session, p: Project) -> dict[str, Any]:
    files = list(db.scalars(select(ProjectFile).where(ProjectFile.project_id == p.id)))
    return {
        "format": "quantum-nexus-project", "format_version": FORMAT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "project": to_dict(p),
        "tasks": [to_dict(t) for t in db.scalars(select(Task).where(Task.project_id == p.id))],
        "notes": [to_dict(n) for n in db.scalars(select(Note).where(Note.project_id == p.id))],
        "files": [{**to_dict(f), "versions": [to_dict(v) for v in f.versions]} for f in files],
        "runs": [to_dict(r) for r in db.scalars(select(SimulationRun).where(SimulationRun.project_id == p.id))],
        "notebooks": [to_dict(n) for n in db.scalars(select(Notebook).where(Notebook.project_id == p.id))],
        "reports": [{**to_dict(r), "versions": [to_dict(v) for v in r.versions]} for r in db.scalars(select(Report).where(Report.project_id == p.id))],
        "executions": [to_dict(e) for e in db.scalars(select(Execution).where(Execution.project_id == p.id))],
    }


def _zip(payload: dict[str, Any], name: str) -> Response:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.json", json.dumps(payload, ensure_ascii=False, indent=1))
        for f in payload.get("files", []):
            z.writestr("files/" + f["path"], f["content"])
        z.writestr("README.txt", "Archive QUANTUM NEXUS — importer via Projets › Importer.\n")
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}.zip"'})


@router.get("/projects/{pid}/export")
def export_project(pid: int, db: Session = Depends(get_session)) -> Response:
    p = _get_project(db, pid)
    safe = re.sub(r"[^\w\-]+", "_", p.name)[:50] or "projet"
    return _zip(_project_bundle(db, p), f"quantum-nexus_{safe}")


_STRIP = {"id", "project_id", "created_at", "updated_at"}


def _clean(d: dict[str, Any], *extra: str) -> dict[str, Any]:
    return {k: v for k, v in d.items() if k not in _STRIP and k not in extra}


def _import_bundle(db: Session, data: dict[str, Any]) -> Project:
    if data.get("format") != "quantum-nexus-project":
        raise HTTPException(422, "archive non reconnue")
    p = Project(**ProjectIn(**{k: data["project"].get(k) for k in ProjectIn.model_fields if data["project"].get(k) is not None}).model_dump())
    db.add(p)
    db.flush()
    for t in data.get("tasks", []):
        db.add(Task(project_id=p.id, **TaskIn(**_clean(t)).model_dump()))
    for n in data.get("notes", []):
        db.add(Note(project_id=p.id, title=n.get("title", ""), content=n.get("content", ""), tags=n.get("tags") or []))
    for f in data.get("files", []):
        fin = FileIn(path=f["path"], content=f.get("content", ""), language=f.get("language", "python"))
        nf = ProjectFile(project_id=p.id, version=int(f.get("version", 1)), **fin.model_dump())
        db.add(nf)
        db.flush()
        for v in f.get("versions", []):
            db.add(FileVersion(file_id=nf.id, version=int(v["version"]), content=str(v["content"])))
    for r in data.get("runs", []):
        db.add(SimulationRun(project_id=p.id, simulation=str(r["simulation"]), name=str(r.get("name", "")),
                             params=r["params"], seed=int(r["seed"]), engine_version=str(r["engine_version"]),
                             runtime_s=float(r.get("runtime_s", 0)), all_checks_passed=r.get("all_checks_passed"),
                             result=r["result"], starred=bool(r.get("starred", False))))
    for nb in data.get("notebooks", []):
        db.add(Notebook(project_id=p.id, title=str(nb.get("title", "Notebook")), cells=nb.get("cells") or []))
    for rp in data.get("reports", []):
        nr = Report(project_id=p.id, title=str(rp.get("title", "Rapport")), author=str(rp.get("author", "")),
                    template=str(rp.get("template", "article")), language=str(rp.get("language", "fr")),
                    content=str(rp.get("content", "")), version=int(rp.get("version", 1)))
        db.add(nr)
        db.flush()
        for v in rp.get("versions", []):
            db.add(ReportVersion(report_id=nr.id, version=int(v["version"]), title=str(v.get("title", "")),
                                 content=str(v["content"]), message=str(v.get("message", ""))))
    db.commit()
    return p


def _read_upload(raw: bytes) -> dict[str, Any]:
    if len(raw) > 200 * 1024 * 1024:
        raise HTTPException(413, "archive trop volumineuse")
    try:
        if raw[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                info = z.getinfo("project.json") if "project.json" in z.namelist() else z.getinfo("backup.json")
                if info.file_size > 500 * 1024 * 1024:
                    raise HTTPException(413, "contenu trop volumineux")
                return json.loads(z.read(info))
        return json.loads(raw)
    except (KeyError, zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(422, f"archive illisible : {exc}") from exc


@router.post("/projects/import", status_code=201)
async def import_project(file: UploadFile = File(...), db: Session = Depends(get_session)) -> dict[str, Any]:
    data = _read_upload(await file.read())
    return _project_out(_import_bundle(db, data), db)


@router.get("/backup")
def backup(db: Session = Depends(get_session)) -> Response:
    payload = {
        "format": "quantum-nexus-backup", "format_version": FORMAT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "projects": [_project_bundle(db, p) for p in db.scalars(select(Project))],
        "orphan_runs": [to_dict(r) for r in db.scalars(select(SimulationRun).where(SimulationRun.project_id.is_(None)))],
        "papers": [{**to_dict(p), "annotations": [to_dict(a) for a in p.annotations]} for p in db.scalars(select(Paper))],
        "orphan_reports": [to_dict(r) for r in db.scalars(select(Report).where(Report.project_id.is_(None)))],
        "settings": {s.key: s.value for s in db.scalars(select(Setting))},
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("backup.json", json.dumps(payload, ensure_ascii=False))
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="quantum-nexus-backup-{stamp}.zip"'})


@router.post("/restore")
async def restore(file: UploadFile = File(...), db: Session = Depends(get_session)) -> dict[str, Any]:
    """Restauration additive : les projets de la sauvegarde sont ajoutés (rien n'est supprimé)."""
    data = _read_upload(await file.read())
    if data.get("format") == "quantum-nexus-project":
        return {"projects": 1, "id": _import_bundle(db, data).id}
    if data.get("format") != "quantum-nexus-backup":
        raise HTTPException(422, "sauvegarde non reconnue")
    n = 0
    for pb in data.get("projects", []):
        _import_bundle(db, pb)
        n += 1
    for p in data.get("papers", []):
        if p.get("doi") and db.scalar(select(Paper).where(Paper.doi == p["doi"])):
            continue
        db.add(Paper(**{k: v for k, v in p.items() if k in Paper.__table__.columns.keys() and k not in _STRIP | {"pdf_path"}}))
    for k, v in (data.get("settings") or {}).items():
        db.merge(Setting(key=k, value=v))
    db.commit()
    return {"projects": n, "papers": len(data.get("papers", []))}


# ----------------------------------------------------------------------------- réglages
ALLOWED_SETTINGS = {"language", "theme", "author_name", "default_project", "editor_font_size", "reduced_motion", "onboarding_done"}


@router.get("/settings")
def get_settings(db: Session = Depends(get_session)) -> dict[str, Any]:
    return {s.key: s.value for s in db.scalars(select(Setting))}


@router.put("/settings")
def put_settings(body: dict[str, Any], db: Session = Depends(get_session)) -> dict[str, Any]:
    bad = set(body) - ALLOWED_SETTINGS
    if bad:
        raise HTTPException(422, f"réglages inconnus : {sorted(bad)}")
    for k, v in body.items():
        if len(json.dumps(v)) > 2000:
            raise HTTPException(422, "valeur trop longue")
        db.merge(Setting(key=k, value=v))
    db.commit()
    return get_settings(db)
