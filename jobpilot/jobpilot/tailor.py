"""Adaptation du CV et de la lettre à une offre.

Trois modes, même format de sortie (`Adaptation`) :
- "claude"      : appel à l'API Claude (ANTHROPIC_API_KEY ou `ant auth login`).
- "manuel"      : on génère le prompt complet, tu le colles dans claude.ai, tu recolles le JSON.
- "heuristique" : sans IA, sélection des projets par mots-clés + lettre gabarit.
"""
from __future__ import annotations

import json
import os
import re

from pydantic import BaseModel, Field

from . import ats
from .profile import project_by_id, profile_text

MODEL = os.environ.get("JOBPILOT_MODEL", "claude-opus-5-5")


class GroupeCompetences(BaseModel):
    groupe: str
    items: list[str]


class ProjetChoisi(BaseModel):
    id: str = Field(description="id d'un projet du profil maître")
    puce: str = Field(description="une phrase reformulée avec le vocabulaire de l'offre, faits et chiffres inchangés")


class Lettre(BaseModel):
    destinataire: str = Field(description="ex. 'Madame, Monsieur,' ou 'Dear Hiring Committee,'")
    objet: str
    paragraphes: list[str] = Field(description="3 ou 4 paragraphes")
    formule: str = Field(description="formule de politesse finale")


class Email(BaseModel):
    objet: str
    corps: str


class Adaptation(BaseModel):
    langue: str = Field(description="'fr' ou 'en', la langue de l'offre")
    titre_cv: str = Field(description="titre du CV reprenant l'intitulé du poste")
    accroche: str = Field(description="2-3 phrases, mots-clés de l'offre, aucun fait inventé")
    competences: list[GroupeCompetences]
    projets: list[ProjetChoisi] = Field(description="4 à 6 projets, du plus pertinent au moins pertinent")
    mots_cles_integres: list[str]
    points_faibles: list[str] = Field(description="exigences de l'offre que le profil ne couvre pas, pour information")
    lettre: Lettre
    email: Email


SYSTEM_PROMPT = """Tu es un expert en recrutement scientifique et en optimisation de CV pour les ATS (Applicant Tracking Systems), spécialisé dans les stages de Master 2, les thèses et les postes de R&D en physique, technologies quantiques et simulation numérique, en France et en Europe.

MISSION
À partir du PROFIL MAÎTRE du candidat (seule source de vérité) et d'une OFFRE, produis une candidature adaptée : contenu du CV, lettre de motivation et email d'envoi.

RÈGLES ABSOLUES (vérité)
1. N'invente RIEN : aucun diplôme, outil, langage, expérience, publication, chiffre ou résultat absent du profil maître. Un recruteur scientifique vérifiera.
2. Les chiffres et résultats des projets sont recopiés exactement (tu peux changer la formulation, jamais la valeur).
3. Si l'offre exige quelque chose que le profil ne contient pas, ne le revendique pas : liste-le dans `points_faibles`. Dans la lettre, tu peux montrer la capacité d'apprendre en t'appuyant sur un projet proche réel.
4. N'utilise que les `id` de projets existants.

OPTIMISATION ATS
5. Repère les 15 à 25 mots-clés de l'offre (compétences techniques, méthodes, outils, domaine, intitulé du poste) et réutilise leur forme EXACTE (même langue, même orthographe, sigles + forme longue une fois, ex. « Monte-Carlo cinétique (KMC) ») partout où le profil le justifie : titre, accroche, compétences, puces.
6. `titre_cv` reprend l'intitulé de l'offre (ex. « Stage M2 – Simulation de qubits supraconducteurs »).
7. Compétences : réordonne les groupes et les items pour mettre en tête ce que l'offre demande ; tu peux renommer un item avec le terme de l'offre s'il désigne la même chose ; supprime ce qui est hors sujet ; pas plus de 4 groupes, 8 items par groupe.
8. Projets : choisis 4 à 6 projets, les plus pertinents d'abord ; une seule phrase par projet, verbe d'action, mots-clés de l'offre, résultat chiffré conservé.
9. Langue : tout le contenu (CV, lettre, email) dans la langue de l'offre (`langue` = 'fr' ou 'en').

LETTRE DE MOTIVATION (250 à 350 mots, 3-4 paragraphes, sans formules creuses)
- §1 : le poste exact et l'équipe/le laboratoire, et pourquoi ce sujet précis (un élément concret de l'offre).
- §2 : la preuve : 2 projets du profil qui répondent directement aux missions, avec leurs résultats chiffrés et la méthode.
- §3 : ce que le candidat apportera et apprendra, la suite visée (thèse si pertinent), disponibilité (stage de M2 en 2027).
- Ton : précis, sobre, scientifique. Pas de « passionné depuis toujours », pas de superlatifs, pas de répétition du CV mot pour mot.
- `objet` : « Candidature – <intitulé> ». La signature est ajoutée automatiquement : ne l'écris pas.

EMAIL D'ENVOI (5 à 7 lignes) : objet clair avec l'intitulé et la référence si elle existe ; corps poli qui annonce le CV et la lettre en pièces jointes et renvoie au portfolio. Pas de signature (ajoutée automatiquement).

Réponds uniquement avec l'objet JSON demandé."""


def build_user_prompt(profile: dict, offer: dict) -> str:
    prof = {k: profile[k] for k in ("identite", "objectif", "formation", "experience", "projets", "competences", "langues", "chiffres")}
    prof["identite"] = {k: v for k, v in prof["identite"].items() if k not in ("email", "telephone")}
    kws = ats.extract_keywords(offer["titre"] + "\n" + offer["description"])
    return (
        "<profil_maitre>\n" + json.dumps(prof, ensure_ascii=False, indent=1) + "\n</profil_maitre>\n\n"
        f"<offre>\nIntitulé : {offer['titre']}\nOrganisme : {offer['entreprise']}\nLieu : {offer['lieu']}\n"
        f"URL : {offer['url']}\n\n{offer['description']}\n</offre>\n\n"
        f"<mots_cles_detectes>{', '.join(kws)}</mots_cles_detectes>\n\n"
        "Produis l'adaptation."
    )


def full_prompt_for_copy(profile: dict, offer: dict) -> str:
    """Prompt autonome à coller dans claude.ai (mode manuel)."""
    schema = json.dumps(Adaptation.model_json_schema(), ensure_ascii=False)
    return (SYSTEM_PROMPT + "\n\n" + build_user_prompt(profile, offer) +
            "\n\nFormat de sortie : un unique objet JSON valide conforme à ce schéma, sans texte autour :\n" + schema)


def tailor_claude(profile: dict, offer: dict) -> Adaptation:
    import anthropic

    client = anthropic.Anthropic()
    resp = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        # Si le modèle refuse (filtre de sécurité), l'API relance sur un modèle de repli.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_user_prompt(profile, offer)}],
        output_format=Adaptation,
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise RuntimeError(f"Réponse inutilisable (stop_reason={resp.stop_reason})")
    return resp.parsed_output


def parse_manual(text: str) -> Adaptation:
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        raise ValueError("Aucun objet JSON trouvé dans la réponse collée")
    return Adaptation.model_validate_json(m.group(0))


def tailor_heuristic(profile: dict, offer: dict) -> Adaptation:
    text = offer["titre"] + "\n" + offer["description"]
    kws = ats.extract_keywords(text, top=30)
    lang = "en" if len(re.findall(r"\b(the|and|with|you|we)\b", text.lower())) > len(re.findall(r"\b(le|la|et|avec|vous|nous)\b", text.lower())) else "fr"

    def overlap(blob: str) -> int:
        b = ats.norm(blob)
        return sum(ats._contains(b, k) for k in kws)

    projs = sorted(profile["projets"], key=lambda p: -overlap(p["titre"] + " " + p["puce"] + " " + " ".join(p["tags"])))[:5]
    groupes = sorted(profile["competences"], key=lambda g: -overlap(" ".join(g["items"])))
    comp = [GroupeCompetences(groupe=g["groupe"], items=sorted(g["items"], key=lambda i: -overlap(i))) for g in groupes]
    present = [k for k in kws if ats._contains(ats.norm(profile_text(profile)), k)]
    p1, p2 = projs[0], projs[1]
    ent = offer["entreprise"] or ("votre équipe" if lang == "fr" else "your team")
    if lang == "fr":
        lettre = Lettre(
            destinataire="Madame, Monsieur,", objet=f"Candidature – {offer['titre']}",
            paragraphes=[
                f"Actuellement en Master 2 Physique Fondamentale, parcours Théories Quantiques, à l'Université de Tours (Institut Denis Poisson), je vous adresse ma candidature pour le poste « {offer['titre']} » au sein de {ent}. Le sujet rejoint directement les thèmes sur lesquels je travaille : {', '.join(present[:4]) or 'la simulation numérique et la physique quantique'}.",
                f"J'ai mené plusieurs projets de simulation validés contre la théorie. {p1['titre']} : {p1['puce']} {p2['titre']} : {p2['puce']}",
                "J'écris mes algorithmes moi-même, je quantifie les incertitudes et je rends mon code reproductible (tests automatiques, intégration continue). Je souhaite poursuivre en thèse et je suis disponible pour un stage de M2 en 2027.",
                "Je serais heureux d'échanger avec vous sur ce projet et sur la manière dont je pourrais y contribuer.",
            ], formule="Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.")
        email = Email(objet=f"Candidature – {offer['titre']}",
                      corps=f"Madame, Monsieur,\n\nJe vous adresse ma candidature pour le poste « {offer['titre']} ». Vous trouverez en pièces jointes mon CV et ma lettre de motivation ; mes projets de simulation sont présentés sur mon portfolio : https://{profile['identite']['portfolio']}.\n\nJe reste à votre disposition pour un entretien.\n\nBien cordialement,")
        accroche = (f"Étudiant en M2 Théories Quantiques (Université de Tours), spécialisé en simulation numérique : "
                    f"{', '.join(present[:10])}. {profile['chiffres']}")
    else:
        lettre = Lettre(
            destinataire="Dear Hiring Committee,", objet=f"Application – {offer['titre']}",
            paragraphes=[
                f"I am a second-year Master's student in Fundamental Physics (Quantum Theories track) at the University of Tours (Institut Denis Poisson, CNRS), and I am applying for the position \"{offer['titre']}\" at {ent}. The topic matches my work on {', '.join(present[:4]) or 'numerical simulation and quantum physics'}.",
                f"I have carried out several simulation projects, each validated against exact results. {p1['titre']}: {p1['puce']} {p2['titre']}: {p2['puce']}",
                "I write my own algorithms, quantify uncertainties and keep my code reproducible (automated tests, continuous integration). I intend to continue with a PhD and I am available for a Master's internship in 2027.",
                "I would welcome the opportunity to discuss how I could contribute to your project.",
            ], formule="Yours sincerely,")
        email = Email(objet=f"Application – {offer['titre']}",
                      corps=f"Dear Hiring Committee,\n\nPlease find attached my CV and cover letter for the position \"{offer['titre']}\". My simulation projects are presented in my portfolio: https://{profile['identite']['portfolio']}.\n\nI would be glad to discuss my application.\n\nBest regards,")
        accroche = (f"Master's student in Quantum Theories (University of Tours) focused on numerical simulation: "
                    f"{', '.join(present[:10])}. 12 simulation projects, 70 automated tests, all validated against exact solutions.")
    missing = [k for k in kws if k not in present]
    return Adaptation(langue=lang, titre_cv=offer["titre"], accroche=accroche, competences=comp,
                      projets=[ProjetChoisi(id=p["id"], puce=p["puce"]) for p in projs],
                      mots_cles_integres=present, points_faibles=missing[:8], lettre=lettre, email=email)


def validate(ad: Adaptation, profile: dict) -> Adaptation:
    """Garde-fou : retire tout projet inconnu (l'IA ne peut pas inventer de projet)."""
    known = project_by_id(profile)
    ad.projets = [p for p in ad.projets if p.id in known]
    if not ad.projets:
        raise ValueError("Aucun projet valide dans l'adaptation")
    return ad


def tailor(profile: dict, offer: dict, mode: str = "auto") -> tuple[Adaptation, str]:
    if mode == "auto":
        mode = "claude" if (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                            or os.path.isdir(os.path.expanduser("~/.config/anthropic"))) else "heuristique"
    ad = tailor_claude(profile, offer) if mode == "claude" else tailor_heuristic(profile, offer)
    return validate(ad, profile), mode
