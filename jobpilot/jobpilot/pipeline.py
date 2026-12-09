"""Orchestration : recherche -> filtrage -> adaptation -> PDF -> (validation) -> envoi."""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import ats, mailer, render, sources, store
from .profile import load_profile, profile_text
from .tailor import Adaptation, tailor, validate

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
    dest = offer.get("contact_email") or ""
    cv, lettre, apres = _render_and_score(aid, prof, adaptation, offer, statut="pret", destinataire=dest)
    return {"candidature": aid, "mode": mode, "ats_avant": avant["score"], "ats_apres": apres["score"],
            "manquants_justifiables": apres["manquants_justifiables"], "absents_du_profil": apres["absents_du_profil"],
            "cv": str(cv), "lettre": str(lettre), "destinataire": dest, "points_faibles": adaptation.points_faibles}


def _render_and_score(aid: int, prof: dict, adaptation: Adaptation, offer: dict, **extra) -> tuple:
    kws = ats.extract_keywords(offer["titre"] + "\n" + offer["description"])
    cv, lettre = render.render_all(prof, adaptation, offer, aid)
    apres = ats.score(render.pdf_text(cv), kws, profile_text(prof))  # mesuré sur le PDF réel, comme un ATS
    store.update_application(aid, ats_apres=json.dumps(apres, ensure_ascii=False), contenu=adaptation.model_dump_json(),
                             cv_pdf=str(cv), lettre_pdf=str(lettre),
                             email_objet=adaptation.email.objet, email_corps=adaptation.email.corps, **extra)
    return cv, lettre, apres


def update_content(app_id: int, adaptation: Adaptation) -> dict:
    """Après modification à la main : vérifie, régénère les PDF au même endroit et recalcule le score ATS."""
    a = store.get_application(app_id)
    if a["statut"] in ("envoyee", "relancee", "entretien", "refus"):
        raise ValueError("Candidature déjà envoyée : les documents envoyés ne sont plus modifiables")
    prof = load_profile()
    adaptation = validate(adaptation, prof)
    _, _, apres = _render_and_score(app_id, prof, adaptation, store.get_offer(a["offre_id"]))
    return {"candidature": app_id, "ats_apres": apres["score"], "presents": apres["presents"],
            "absents_du_profil": apres["absents_du_profil"]}


def analyse_offer(offer_id: int) -> dict:
    """Ce que l'ATS cherchera dans cette offre, et ce que ton profil couvre déjà (avant toute génération)."""
    prof = load_profile()
    o = store.get_offer(offer_id)
    kws = ats.extract_keywords(o["titre"] + "\n" + o["description"])
    ptxt = profile_text(prof)
    s = ats.score(ptxt, kws, ptxt)
    return {"mots_cles": kws, "couverts_par_profil": s["presents"], "absents_du_profil": s["absents_du_profil"],
            "pertinence": o["pertinence"]}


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


FOLLOWUP = {
    "fr": ("Relance – {objet}",
           "Madame, Monsieur,\n\nJe me permets de revenir vers vous au sujet de ma candidature au poste « {titre} », "
           "envoyée le {date}. Ce poste m'intéresse toujours vivement et je reste disponible pour un échange à votre convenance. "
           "Vous trouverez à nouveau mon CV et ma lettre en pièces jointes.\n\nBien cordialement,"),
    "en": ("Follow-up – {objet}",
           "Dear Hiring Committee,\n\nI am following up on my application for the position \"{titre}\", sent on {date}. "
           "I remain very interested in this opportunity and would be glad to discuss it at your convenience. "
           "Please find my CV and cover letter attached again.\n\nBest regards,"),
}


def followup(app_id: int, confirm: bool = False) -> dict:
    """Relance d'une candidature envoyée. Sans confirm=True : aperçu seulement."""
    a = store.get_application(app_id)
    if a["statut"] != "envoyee" or not a["destinataire"]:
        return {"envoye": False, "raison": "Seule une candidature envoyée par email (et pas encore relancée) peut être relancée"}
    lang = (a["contenu"] or {}).get("langue", "fr")
    sujet, corps = FOLLOWUP["en" if lang == "en" else "fr"]
    date = (a["envoyee_le"] or "")[:10]
    msg = mailer.build_message(a["destinataire"], sujet.format(objet=a["email_objet"]),
                               corps.format(titre=a["titre"], date=date), signature(load_profile()),
                               [Path(a["cv_pdf"]), Path(a["lettre_pdf"])])
    preview = {"a": a["destinataire"], "objet": msg["Subject"], "corps": msg.get_body().get_content()}
    if not confirm:
        return {"envoye": False, "apercu": preview}
    mailer.send(msg)
    store.update_application(app_id, statut="relancee", relance_le=store.now())
    return {"envoye": True, "apercu": preview}


def rescore_offers() -> int:
    """Recalcule la pertinence de toutes les offres (après une modification du profil)."""
    ptxt = profile_text(load_profile())
    n = 0
    with store.db() as con:
        for oid, titre, desc in con.execute("SELECT id, titre, description FROM offres").fetchall():
            con.execute("UPDATE offres SET pertinence=? WHERE id=?", (ats.relevance(ptxt, titre + "\n" + desc), oid))
            n += 1
    return n
