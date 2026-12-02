"""Assistant scientifique : mode IA (optionnel) ou mode référence (déterministe)."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.assistant import reference as ref
from app.assistant.providers import ProviderError, chat, provider_status
from app.core.config import settings
from app.core.db import Paper, SimulationRun, get_session
from app.sim import REGISTRY

router = APIRouter(tags=["assistant"])

TASKS = ("chat", "explain_simulation", "explain_result", "debug", "generate_code", "exercises", "summarize_document", "report_help")


class Message(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=50_000)


class ChatIn(BaseModel):
    task: str = Field(default="chat")
    messages: list[Message] = Field(default_factory=list, max_length=50)
    lang: str = Field(default="fr", pattern="^(fr|en)$")
    simulation_id: str | None = None
    run_id: int | None = None
    result: dict[str, Any] | None = None  # résultat non sauvegardé
    code: str | None = Field(default=None, max_length=200_000)
    stderr: str | None = Field(default=None, max_length=200_000)
    paper_id: int | None = None
    use_llm: bool = True


@router.get("/assistant/status")
def status() -> dict[str, Any]:
    st = provider_status()
    st["tasks"] = TASKS
    st["reference_mode"] = "Toujours disponible : explications des moteurs, diagnostic d'erreurs, exemples validés, exercices calculés, résumé extractif."
    return st


def _compact_result(res: dict[str, Any]) -> dict[str, Any]:
    return {k: res.get(k) for k in ("simulation", "params", "seed", "scalars", "validation", "error_estimate", "notes")}


@router.post("/assistant/chat")
async def assistant_chat(body: ChatIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    if body.task not in TASKS:
        raise HTTPException(422, f"tâche inconnue : {body.task}")
    lang = body.lang
    meta = None
    result = body.result
    if body.run_id is not None:
        run = db.get(SimulationRun, body.run_id)
        if run is None:
            raise HTTPException(404, "simulation enregistrée introuvable")
        result = run.result
        body.simulation_id = run.simulation
    if body.simulation_id:
        if body.simulation_id not in REGISTRY:
            raise HTTPException(404, "simulation inconnue")
        meta = REGISTRY[body.simulation_id].meta()
    paper = db.get(Paper, body.paper_id) if body.paper_id else None
    question = body.messages[-1].content if body.messages else ""

    # --- contexte factuel transmis au modèle (et renvoyé au client pour transparence)
    context: dict[str, Any] = {}
    if meta:
        context["simulation"] = {"title": meta["title"][lang], "equations": meta["equations"],
                                 "assumptions": [a[lang] for a in meta["assumptions"]]}
    if result:
        context["computed_result"] = _compact_result(result)
    if body.code:
        context["code"] = body.code[:20000]
    if body.stderr:
        context["stderr"] = body.stderr[-8000:]
    if paper:
        context["document"] = {"title": paper.title, "authors": paper.authors[:10], "year": paper.year,
                               "doi": paper.doi, "text_excerpt": (paper.abstract + "\n" + (paper.fulltext or ""))[:12000]}

    use_llm = body.use_llm and settings.llm_provider != "none" and body.task != "report_help"
    if use_llm:
        prompt = (f"TÂCHE : {body.task}\nCONTEXTE (JSON, données calculées ou extraites) :\n"
                  f"{json.dumps(context, ensure_ascii=False, default=str)[:40000]}\n\nQUESTION : {question}")
        msgs = [m.model_dump() for m in body.messages[:-1]] + [{"role": "user", "content": prompt}]
        try:
            reply = await run_in_threadpool(chat, msgs, lang)
            return {"mode": "llm", "provider": settings.llm_provider, "reply": reply, "context_used": list(context)}
        except ProviderError as exc:
            fallback_note = f"\n\n> ⚠ {exc} — réponse produite en mode référence." if lang == "fr" else f"\n\n> ⚠ {exc} — answered in reference mode."
        else:  # pragma: no cover
            fallback_note = ""
    else:
        fallback_note = ""

    # --- mode référence (déterministe)
    t = body.task
    if t == "chat":
        q = question.lower()
        if body.stderr:
            t = "debug"
        elif meta or result:
            t = "explain_simulation"
        elif any(k in q for k in ("code", "script", "programme", "program", "écris", "write")):
            t = "generate_code"
        elif any(k in q for k in ("exercice", "exercise")):
            t = "exercises"
        elif paper:
            t = "summarize_document"
        elif any(k in q for k in ("rapport", "report")):
            t = "report_help"
    if t in ("explain_simulation", "explain_result"):
        if not meta:
            raise HTTPException(422, "aucune simulation sélectionnée")
        reply = ref.explain_simulation(meta, result, lang)
    elif t == "debug":
        reply = ref.analyze_error(body.code or "", body.stderr or question, lang)
    elif t == "generate_code":
        reply = ref.generate_code(question, lang)
    elif t == "exercises":
        reply = ref.generate_exercises(question, lang)
    elif t == "summarize_document":
        if not paper:
            raise HTTPException(422, "aucun document sélectionné")
        reply = ref.summarize_document((paper.abstract or "") + "\n" + (paper.fulltext or ""), question, lang)
    elif t == "report_help":
        reply = ref.REPORT_HELP[lang]
    else:
        reply = ("Mode référence : aucun modèle de langage n'est configuré. Je peux expliquer une simulation "
                 "(sélectionnez-la), diagnostiquer une erreur d'exécution, proposer un exemple de code validé, générer des "
                 "exercices corrigés ou résumer un document de la bibliothèque. Pour un dialogue libre, configurez Ollama "
                 "(gratuit, local) : `QN_LLM_PROVIDER=ollama`." if lang == "fr" else
                 "Reference mode: no language model configured. I can explain a simulation (select it), diagnose a run "
                 "error, suggest a validated code example, generate solved exercises or summarise a library document. For "
                 "free dialogue, configure Ollama (free, local): `QN_LLM_PROVIDER=ollama`.")
    return {"mode": "reference", "provider": "none", "reply": reply + fallback_note, "task": t, "context_used": list(context)}
