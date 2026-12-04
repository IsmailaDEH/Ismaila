"""Orchestration : recherche -> filtrage -> adaptation -> PDF -> (validation) -> envoi."""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import ats, mailer, render, sources, store
from .profile import load_profile, profile_text
from .tailor import Adaptation, tailor

MAX_PER_DAY = int(os.environ.get("JOBPILOT_MAX_PAR_JOUR", "10"))


def cv_plain_text(profile: dict) -> str:
    """CV générique (avant adaptation) : sert de point de comparaison ATS."""
    p = profile
    parts = [p["identite"]["titre"], " ".join(i for g in p["competences"] for i in g["items"])]
    parts += [x["titre"] + " " + x["puce"] for x in p["projets"][:5]]
    parts += [f["diplome"] for f in p["formation"]]
    return "\n".join(parts)


def search_and_store(query: str, srcs: list[str] | None = None, lieu: str = "", min_score: int = 0, limit: int = 30) -> dict:
    prof = load_profile()
    ptxt = profile_text(prof)
    offers, errors = sources.search(query, srcs, limit=limit, lieu=lieu)
    kept = []
    for o in offers:
        rel = ats.relevance(ptxt, o["titre"] + "\n" + o["description"])
        if rel >= min_score:
            oid = store.upsert_offer(o, rel)
            kept.append({"id": oid, "titre": o["titre"], "entreprise": o["entreprise"], "pertinence": rel})
    return {"trouvees": len(offers), "retenues": kept, "erreurs": errors}


def add_manual_offer(**kw) -> int:
    o = sources.manual(**kw)
    rel = ats.relevance(profile_text(load_profile()), o["titre"] + "\n" + o["description"])
    return store.upsert_offer(o, rel)


def prepare(offer_id: int, mode: str = "auto", adaptation: Adaptation | None = None) -> dict:
    """Génère CV + lettre PDF adaptés pour une offre. Statut final : 'pret' (en attente de validation)."""
    prof = load_profile()
    offer = store.get_offer(offer_id)
    if adaptation is None:
        adaptation, mode = tailor(prof, offer, mode)
    kws = ats.extract_keywords(offer["titre"] + "\n" + offer["description"])
    ptxt = profile_text(prof)
    avant = ats.score(cv_plain_text(prof), kws, ptxt)
    aid = store.save_application(offer_id, statut="brouillon", mode=mode, ats_avant=avant,
                                 contenu=adaptation.model_dump())
    cv, lettre = render.render_all(prof, adaptation, offer, aid)
    apres = ats.score(render.pdf_text(cv), kws, ptxt)  # mesuré sur le PDF réel, comme un ATS
    dest = offer.get("contact_email") or ""
    store.update_application(aid, statut="pret", ats_apres=json.dumps(apres, ensure_ascii=False),
                             cv_pdf=str(cv), lettre_pdf=str(lettre), destinataire=dest,
                             email_objet=adaptation.email.objet, email_corps=adaptation.email.corps)
    return {"candidature": aid, "mode": mode, "ats_avant": avant["score"], "ats_apres": apres["score"],
            "manquants_justifiables": apres["manquants_justifiables"], "absents_du_profil": apres["absents_du_profil"],
            "cv": str(cv), "lettre": str(lettre), "destinataire": dest, "points_faibles": adaptation.points_faibles}


def signature(prof: dict) -> str:
    i = prof["identite"]
    return "\n".join(x for x in (i["nom"], i["titre"], i.get("telephone"), f"https://{i['portfolio']}",
                                  f"https://www.{i['linkedin']}") if x)


def send_application(app_id: int, confirm: bool = False, to: str | None = None) -> dict:
    """Envoie une candidature. Sans confirm=True : renvoie seulement l'aperçu (rien ne part)."""
    a = store.get_application(app_id)
    dest = to or a["destinataire"]
    if not dest:
        store.update_application(app_id, statut="a_soumettre")
        return {"envoye": False, "raison": "Pas d'adresse email dans l'offre : candidature à déposer sur le portail",
                "url": a["url"], "cv": a["cv_pdf"], "lettre": a["lettre_pdf"]}
    msg = mailer.build_message(dest, a["email_objet"], a["email_corps"], signature(load_profile()),
                               [Path(a["cv_pdf"]), Path(a["lettre_pdf"])])
    preview = {"a": dest, "objet": a["email_objet"], "corps": msg.get_body().get_content(),
               "pieces_jointes": [Path(a["cv_pdf"]).name, Path(a["lettre_pdf"]).name]}
    if not confirm:
        return {"envoye": False, "apercu": preview}
    if a["statut"] == "envoyee":
        return {"envoye": False, "raison": "déjà envoyée"}
    if store.sent_today() >= MAX_PER_DAY:
        return {"envoye": False, "raison": f"plafond quotidien atteint ({MAX_PER_DAY})"}
    mailer.send(msg)
    store.update_application(app_id, statut="envoyee", envoyee_le=store.now(), destinataire=dest)
    return {"envoye": True, "apercu": preview}


def autopilot(query: str, srcs: list[str] | None = None, min_score: int = 40, max_prep: int = 5,
              auto_send: bool = False) -> dict:
    """Recherche + préparation des meilleures offres. auto_send=True n'envoie que si
    JOBPILOT_AUTO_SEND=1 est aussi défini (double verrou) et respecte le plafond quotidien."""
    res = search_and_store(query, srcs, min_score=min_score)
    prepared = []
    for o in sorted(res["retenues"], key=lambda x: -x["pertinence"])[:max_prep]:
        try:
            r = prepare(o["id"])
            if auto_send and os.environ.get("JOBPILOT_AUTO_SEND") == "1" and r["destinataire"]:
                r["envoi"] = send_application(r["candidature"], confirm=True)
            prepared.append(r)
        except Exception as e:
            prepared.append({"offre": o["id"], "erreur": str(e)[:300]})
    return {**res, "preparees": prepared}
