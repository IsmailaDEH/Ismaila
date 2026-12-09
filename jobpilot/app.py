"""JobPilot : serveur web. Lancer :  python app.py   (ou : uvicorn app:app --reload)  puis http://127.0.0.1:8000"""
from __future__ import annotations

from pathlib import Path

import base64
import hmac
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel

from jobpilot import OUT, ROOT, mailer, pipeline, store
from jobpilot.profile import load_profile, read_profile_text, save_profile_text
from jobpilot.tailor import Adaptation, full_prompt_for_copy, parse_manual

app = FastAPI(title="JobPilot")


@app.middleware("http")
async def mot_de_passe(request: Request, call_next):
    """Si JOBPILOT_PASSWORD est défini, tout le site demande ce mot de passe (obligatoire en ligne)."""
    pwd = os.environ.get("JOBPILOT_PASSWORD")
    if pwd:
        ok = False
        auth = request.headers.get("authorization", "")
        if auth.startswith("Basic "):
            try:
                _, _, given = base64.b64decode(auth[6:]).decode().partition(":")
                ok = hmac.compare_digest(given.encode(), pwd.encode())
            except Exception:
                ok = False
        if not ok:
            return Response("Mot de passe requis", status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="JobPilot", charset="UTF-8"'})
    return await call_next(request)


class SearchIn(BaseModel):
    requete: str
    sources: list[str] | None = None
    lieu: str = ""
    score_min: int = 0


class ManualIn(BaseModel):
    titre: str
    entreprise: str = ""
    description: str
    url: str = ""
    lieu: str = ""
    contact_email: str = ""


class PrepareIn(BaseModel):
    mode: str = "auto"          # auto | claude | heuristique
    reponse_collee: str = ""    # mode manuel : JSON renvoyé par claude.ai


class SendIn(BaseModel):
    confirmer: bool = False
    destinataire: str | None = None


class AutoIn(SearchIn):
    max_preparees: int = 5
    envoi_auto: bool = False


class ProfilIn(BaseModel):
    yaml: str


class NoteIn(BaseModel):
    note: str


@app.get("/", response_class=HTMLResponse)
def index():
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/etat")
def etat():
    import os
    p = load_profile()
    return {"nom": p["identite"]["nom"], "smtp": mailer.configured(),
            "claude": bool(os.environ.get("ANTHROPIC_API_KEY") or os.path.isdir(os.path.expanduser("~/.config/anthropic"))),
            "envoi_auto": os.environ.get("JOBPILOT_AUTO_SEND") == "1", "plafond": pipeline.MAX_PER_DAY,
            "envoyees_aujourdhui": store.sent_today(), "requetes": p["recherche"]["mots_cles"]}


@app.post("/api/recherche")
def recherche(q: SearchIn):
    return pipeline.search_and_store(q.requete, q.sources, q.lieu, q.score_min)


@app.post("/api/offres")
def ajouter_offre(o: ManualIn):
    return {"id": pipeline.add_manual_offer(**o.model_dump())}


@app.get("/api/offres")
def offres():
    return store.list_offers()


@app.get("/api/offres/{oid}")
def offre(oid: int):
    try:
        return store.get_offer(oid)
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.delete("/api/offres/{oid}")
def supprimer_offre(oid: int):
    store.delete_offer(oid)
    return {"ok": True}


@app.get("/api/offres/{oid}/analyse")
def analyse(oid: int):
    try:
        return pipeline.analyse_offer(oid)
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.get("/api/offres/{oid}/prompt")
def prompt(oid: int):
    return {"prompt": full_prompt_for_copy(load_profile(), store.get_offer(oid))}


@app.post("/api/offres/{oid}/preparer")
def preparer(oid: int, p: PrepareIn):
    try:
        if p.reponse_collee.strip():
            return pipeline.prepare(oid, mode="manuel", adaptation=parse_manual(p.reponse_collee))
        return pipeline.prepare(oid, mode=p.mode)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")


@app.get("/api/candidatures")
def candidatures():
    return store.list_applications()


@app.get("/api/candidatures/{aid}")
def candidature(aid: int):
    return store.get_application(aid)


@app.post("/api/candidatures/{aid}/envoyer")
def envoyer(aid: int, s: SendIn):
    try:
        return pipeline.send_application(aid, confirm=s.confirmer, to=s.destinataire)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")


@app.put("/api/candidatures/{aid}/contenu")
def modifier(aid: int, ad: Adaptation):
    try:
        return pipeline.update_content(aid, ad)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")


@app.post("/api/candidatures/{aid}/relance")
def relance(aid: int, s: SendIn):
    try:
        return pipeline.followup(aid, confirm=s.confirmer)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")


@app.post("/api/candidatures/{aid}/note")
def note(aid: int, n: NoteIn):
    store.update_application(aid, note=n.note[:5000])
    return {"ok": True}


@app.get("/api/tableau")
def tableau():
    return {**store.stats(), "relances": store.due_followups()}


@app.get("/api/profil")
def profil():
    p = load_profile()
    return {"yaml": read_profile_text(),
            "projets": [{"id": x["id"], "titre": x["titre"], "titre_en": x.get("titre_en", x["titre"]), "puce": x["puce"]}
                        for x in p["projets"]]}


@app.put("/api/profil")
def enregistrer_profil(p: ProfilIn):
    try:
        save_profile_text(p.yaml)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "offres_recalculees": pipeline.rescore_offers()}


@app.post("/api/candidatures/{aid}/statut/{statut}")
def statut(aid: int, statut: str):
    if statut not in store.STATUTS:
        raise HTTPException(400, "statut inconnu")
    store.update_application(aid, statut=statut, **({"envoyee_le": store.now()} if statut == "envoyee" else {}))
    return {"ok": True}


@app.get("/api/candidatures/{aid}/{quoi}.pdf")
def pdf(aid: int, quoi: str):
    a = store.get_application(aid)
    path = a.get("cv_pdf" if quoi == "cv" else "lettre_pdf")
    if not path or not Path(path).resolve().is_relative_to(OUT.resolve()):
        raise HTTPException(404)
    return FileResponse(path, media_type="application/pdf", filename=Path(path).name)


@app.post("/api/autopilote")
def autopilote(a: AutoIn):
    return pipeline.autopilot(a.requete, a.sources, a.score_min, a.max_preparees, a.envoi_auto)


def _verifier_prerequis() -> None:
    import shutil
    import sys
    if sys.version_info < (3, 10):
        sys.exit(f"Python 3.10 ou plus requis (tu as {sys.version.split()[0]}).")
    if not (shutil.which("pdflatex") or shutil.which("tectonic")):
        print("ATTENTION : pdflatex introuvable. Le site démarre, mais la génération des PDF échouera.\n"
              "  Windows : installe MiKTeX (miktex.org), puis redémarre le terminal.\n"
              "  macOS   : installe MacTeX (tug.org/mactex) ou « brew install --cask mactex-no-gui ».\n"
              "  Linux   : sudo apt install texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended texlive-lang-french lmodern\n")


if __name__ == "__main__":
    import threading
    import webbrowser

    import uvicorn

    os.chdir(ROOT)
    _verifier_prerequis()
    port = int(os.environ.get("JOBPILOT_PORT") or os.environ.get("PORT") or "8000")
    host = os.environ.get("JOBPILOT_HOST", "127.0.0.1")
    if host != "127.0.0.1" and not os.environ.get("JOBPILOT_PASSWORD"):
        raise SystemExit("Refus de démarrer : site exposé sur le réseau sans JOBPILOT_PASSWORD.")
    print(f"JobPilot démarre sur http://127.0.0.1:{port}  (Ctrl+C pour arrêter)")
    if host == "127.0.0.1":
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    uvicorn.run(app, host=host, port=port)
