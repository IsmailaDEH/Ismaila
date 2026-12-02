"""Catalogue, exécution, flux temps réel et historique des simulations."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import queue
import threading
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.db import Project, SimulationRun, get_session, to_dict
from app.sim import REGISTRY, get_simulation
from app.sim.base import ParamError

router = APIRouter(tags=["simulations"])


class RunRequest(BaseModel):
    params: dict[str, Any] = Field(default_factory=dict)
    seed: int | None = Field(default=None, ge=0, le=2**31 - 1)
    project_id: int | None = None
    save: bool = False
    name: str = Field(default="", max_length=200)


@router.get("/simulations")
def list_simulations() -> list[dict[str, Any]]:
    return [cls.meta() for cls in REGISTRY.values()]


@router.get("/simulations/{sim_id}")
def simulation_meta(sim_id: str) -> dict[str, Any]:
    if sim_id not in REGISTRY:
        raise HTTPException(404, f"simulation inconnue : {sim_id}")
    return REGISTRY[sim_id].meta()


_run_lock = threading.Semaphore(2)  # limite le nombre de calculs simultanés


def _execute(sim_id: str, params: dict[str, Any], seed: int | None) -> dict[str, Any]:
    with _run_lock:
        return get_simulation(sim_id).run(params, seed)


@router.post("/simulations/{sim_id}/run")
async def run_simulation(sim_id: str, req: RunRequest, db: Session = Depends(get_session)) -> dict[str, Any]:
    if sim_id not in REGISTRY:
        raise HTTPException(404, f"simulation inconnue : {sim_id}")
    if req.project_id is not None and db.get(Project, req.project_id) is None:
        raise HTTPException(404, "projet introuvable")
    try:
        result = await asyncio.wait_for(run_in_threadpool(_execute, sim_id, req.params, req.seed), timeout=120)
    except ParamError as exc:
        raise HTTPException(422, str(exc)) from exc
    except asyncio.TimeoutError as exc:
        raise HTTPException(504, "calcul trop long (> 120 s) : réduisez la taille du problème") from exc
    if req.save:
        run = SimulationRun(project_id=req.project_id, simulation=sim_id, name=req.name or sim_id,
                            params=result["params"], seed=result["seed"], engine_version=result["engine_version"],
                            runtime_s=result["runtime_s"], all_checks_passed=result["all_checks_passed"], result=result)
        db.add(run)
        db.commit()
        result["run_id"] = run.id
    return result


@router.websocket("/ws/simulations/{sim_id}")
async def stream_simulation(ws: WebSocket, sim_id: str) -> None:
    await ws.accept()
    if sim_id not in REGISTRY or not REGISTRY[sim_id].streamable:
        await ws.send_json({"error": "simulation non diffusable"})
        await ws.close()
        return
    try:
        raw = json.loads(ws.query_params.get("params", "{}"))
        sim = get_simulation(sim_id)
        params = sim.validate_params(raw)
        seed = int(ws.query_params.get("seed", "0")) or None
    except (ParamError, ValueError, json.JSONDecodeError) as exc:
        await ws.send_json({"error": str(exc)})
        await ws.close()
        return
    controls: queue.Queue[dict[str, Any]] = queue.Queue()
    frames: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=4)
    loop = asyncio.get_running_loop()
    stop = threading.Event()

    def control() -> dict[str, Any]:
        upd: dict[str, Any] = {}
        while not controls.empty():
            upd.update(controls.get_nowait())
        if stop.is_set():
            upd["stop"] = True
        return upd

    def producer() -> None:
        rng = np.random.default_rng(seed)
        try:
            for frame in sim.stream(params, rng, control):
                if stop.is_set():
                    break
                fut = asyncio.run_coroutine_threadsafe(frames.put(frame), loop)
                fut.result()
        finally:
            asyncio.run_coroutine_threadsafe(frames.put(None), loop)

    th = threading.Thread(target=producer, daemon=True)
    th.start()

    async def reader() -> None:
        try:
            while True:
                msg = await ws.receive_json()
                if isinstance(msg, dict):
                    controls.put(msg)
                    if msg.get("stop"):
                        stop.set()
                        return
        except (WebSocketDisconnect, RuntimeError, json.JSONDecodeError):
            stop.set()

    rtask = asyncio.create_task(reader())
    try:
        while True:
            frame = await frames.get()
            if frame is None:
                break
            await ws.send_json(frame)
            await asyncio.sleep(0.03)  # ~30 images/s max
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        stop.set()
        rtask.cancel()
        while not frames.empty():
            frames.get_nowait()
        try:
            await ws.close()
        except RuntimeError:
            pass


# ----------------------------------------------------------------------------- historique
def _summary(r: SimulationRun) -> dict[str, Any]:
    d = to_dict(r, exclude={"result"})
    d["scalars"] = {k: {"value": v["value"], "unit": v.get("unit"), "label": v.get("label")}
                    for k, v in (r.result.get("scalars") or {}).items()}
    return d


@router.get("/runs")
def list_runs(project_id: int | None = None, simulation: str | None = None, limit: int = Query(100, le=1000),
              db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    q = select(SimulationRun).order_by(SimulationRun.created_at.desc()).limit(limit)
    if project_id is not None:
        q = q.where(SimulationRun.project_id == project_id)
    if simulation:
        q = q.where(SimulationRun.simulation == simulation)
    return [_summary(r) for r in db.scalars(q)]


@router.get("/runs/{run_id}")
def get_run(run_id: int, db: Session = Depends(get_session)) -> dict[str, Any]:
    r = db.get(SimulationRun, run_id)
    if r is None:
        raise HTTPException(404, "simulation enregistrée introuvable")
    return to_dict(r)


class RunPatch(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    starred: bool | None = None
    project_id: int | None = None


@router.patch("/runs/{run_id}")
def patch_run(run_id: int, body: RunPatch, db: Session = Depends(get_session)) -> dict[str, Any]:
    r = db.get(SimulationRun, run_id)
    if r is None:
        raise HTTPException(404, "introuvable")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    db.commit()
    return _summary(r)


@router.delete("/runs/{run_id}")
def delete_run(run_id: int, db: Session = Depends(get_session)) -> dict[str, bool]:
    r = db.get(SimulationRun, run_id)
    if r is None:
        raise HTTPException(404, "introuvable")
    db.delete(r)
    db.commit()
    return {"ok": True}


def result_to_csv(result: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["# QUANTUM NEXUS", result.get("simulation"), "engine", result.get("engine_version"), "seed", result.get("seed")])
    w.writerow(["# params", json.dumps(result.get("params"), ensure_ascii=False)])
    w.writerow([])
    w.writerow(["[scalars]", "value", "uncertainty", "unit"])
    for k, v in (result.get("scalars") or {}).items():
        w.writerow([k, v.get("value"), v.get("uncertainty"), v.get("unit")])
    for c in result.get("validation") or []:
        w.writerow(["[check]", c["name"].get("en") if isinstance(c["name"], dict) else c["name"], c["value"], c["reference"], c["error"], c["passed"]])
    for p in result.get("plots") or []:
        for tr in p.get("traces", []):
            x, y = tr.get("x"), tr.get("y")
            if not isinstance(x, list) or not isinstance(y, list) or (y and isinstance(y[0], list)):
                continue
            w.writerow([])
            w.writerow([f"[plot {p['id']}] {tr.get('name', '')}", p.get("x_label"), p.get("y_label")])
            for xi, yi in zip(x, y):
                w.writerow(["", xi, yi])
    for tb in result.get("tables") or []:
        w.writerow([])
        w.writerow([f"[table {tb['id']}]", *tb["columns"]])
        for row in tb["rows"]:
            w.writerow(["", *row])
    return buf.getvalue()


@router.get("/runs/{run_id}/export")
def export_run(run_id: int, format: str = Query("json", pattern="^(json|csv)$"), db: Session = Depends(get_session)) -> Response:
    r = db.get(SimulationRun, run_id)
    if r is None:
        raise HTTPException(404, "introuvable")
    name = f"run{r.id}_{r.simulation}"
    if format == "csv":
        return Response(result_to_csv(r.result), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})
    return Response(json.dumps(to_dict(r), ensure_ascii=False, indent=1), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}.json"'})


@router.post("/simulations/export")
def export_unsaved(result: dict[str, Any], format: str = Query("csv", pattern="^(json|csv)$")) -> Response:
    if format == "csv":
        return Response(result_to_csv(result), media_type="text/csv")
    return Response(json.dumps(result, ensure_ascii=False), media_type="application/json")


class CompareRequest(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=12)


@router.post("/runs/compare")
def compare_runs(body: CompareRequest, db: Session = Depends(get_session)) -> dict[str, Any]:
    runs = [db.get(SimulationRun, i) for i in body.ids]
    if any(r is None for r in runs):
        raise HTTPException(404, "une des simulations est introuvable")
    params = sorted({k for r in runs for k in r.params})  # type: ignore[union-attr]
    scal = sorted({k for r in runs for k in (r.result.get("scalars") or {})})  # type: ignore[union-attr]
    return {
        "runs": [{"id": r.id, "name": r.name, "simulation": r.simulation, "seed": r.seed,  # type: ignore[union-attr]
                  "created_at": r.created_at.isoformat(), "all_checks_passed": r.all_checks_passed} for r in runs],  # type: ignore[union-attr]
        "params": {k: [r.params.get(k) for r in runs] for k in params},  # type: ignore[union-attr]
        "scalars": {k: [((r.result.get("scalars") or {}).get(k) or {}).get("value") for r in runs] for k in scal},  # type: ignore[union-attr]
        "units": {k: next((((r.result.get("scalars") or {}).get(k) or {}).get("unit") for r in runs  # type: ignore[union-attr]
                           if (r.result.get("scalars") or {}).get(k)), "") for k in scal},  # type: ignore[union-attr]
    }
