"""Rendu LaTeX (Jinja2) et compilation PDF (pdflatex, ou tectonic si présent)."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import jinja2

from . import OUT, ROOT
from .profile import project_by_id

LATEX_SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
                 "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
UNICODE_MATH = {"±": r"$\pm$", "×": r"$\times$", "≤": r"$\le$", "≥": r"$\ge$", "≈": r"$\approx$", "∝": r"$\propto$",
                "√": r"$\sqrt{}$", "α": r"$\alpha$", "χ": r"$\chi$", "η": r"$\eta$", "λ": r"$\lambda$", "Ω": r"$\Omega$",
                "μ": r"$\mu$", "µ": r"$\mu$", "σ": r"$\sigma$", "π": r"$\pi$", "Γ": r"$\Gamma$", "→": r"$\to$",
                "↔": r"$\leftrightarrow$", "²": r"\textsuperscript{2}", "³": r"\textsuperscript{3}",
                "⁻": r"\textsuperscript{-}", "–": "--", "—": "---", "’": "'", "…": "...", "\u00a0": "~", "\u202f": r"\,"}

LABELS = {
    "fr": dict(profil="Profil", competences="Compétences", projets="Projets de simulation (sélection)",
               experience="Expérience de recherche", formation="Formation", langues="Langues",
               code="Code et résultats", objet="Objet", dp=" :", babel="french"),
    "en": dict(profil="Profile", competences="Skills", projets="Selected simulation projects",
               experience="Research experience", formation="Education", langues="Languages",
               code="Code and results", objet="Subject", dp=":", babel="english"),
}


def tex(s) -> str:
    s = str(s)
    s = "".join(LATEX_SPECIAL.get(c, c) for c in s)
    s = "".join(UNICODE_MATH.get(c, c) for c in s)
    # exposants écrits 10^5, 10^-5 -> vrais exposants
    s = re.sub(r"\\textasciicircum\{\}(-?[\w.,]+)", r"\\textsuperscript{\1}", s)
    return s


def _env() -> jinja2.Environment:
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(ROOT / "templates"),
        block_start_string="((*", block_end_string="*))", variable_start_string="(((",
        variable_end_string=")))", comment_start_string="((=", comment_end_string="=))",
        trim_blocks=True, lstrip_blocks=True, autoescape=False, finalize=lambda x: x)
    return env


def _esc(obj):
    if isinstance(obj, str):
        return tex(obj)
    if isinstance(obj, list):
        return [_esc(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _esc(v) for k, v in obj.items()}
    return obj


def compile_pdf(tex_src: str, out_pdf: Path) -> Path:
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "doc.tex"
        src.write_text(tex_src, encoding="utf-8")
        if shutil.which("pdflatex"):
            cmd = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "doc.tex"]
        elif shutil.which("tectonic"):
            cmd = ["tectonic", "doc.tex"]
        else:
            raise RuntimeError("Ni pdflatex ni tectonic installés")
        r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, errors="replace", timeout=120)
        if r.returncode != 0 or not (Path(d) / "doc.pdf").exists():
            log = (Path(d) / "doc.log").read_text(errors="ignore") if (Path(d) / "doc.log").exists() else r.stdout
            err = "\n".join(l for l in log.splitlines() if l.startswith("!") or "Error" in l)[:1500]
            raise RuntimeError(f"Échec LaTeX : {err or log[-1500:]}")
        shutil.copy(Path(d) / "doc.pdf", out_pdf)
    out_pdf.with_suffix(".tex").write_text(tex_src, encoding="utf-8")  # source gardée pour retouche
    return out_pdf


def _contact(ident: dict) -> list[str]:
    return [x for x in (ident.get("email"), ident.get("telephone"), ident.get("ville"),
                        ident.get("linkedin"), ident.get("portfolio")) if x]


def render_cv_tex(profile: dict, ad) -> str:
    lang = ad.langue if ad.langue in LABELS else "fr"
    projs = project_by_id(profile)
    ident = profile["identite"]
    exp, form, langues = profile["experience"], profile["formation"], profile["langues"]
    titre = {pid: p["titre"] for pid, p in projs.items()}
    if lang == "en":  # champs *_en du profil s'ils existent
        exp = [{**e, "poste": e.get("poste_en", e["poste"]), "puces": e.get("puces_en", e["puces"])} for e in exp]
        form = [{**f, "diplome": f.get("diplome_en", f["diplome"]), "details": f.get("details_en", f.get("details", ""))} for f in form]
        langues = profile.get("langues_en", langues)
        titre = {pid: p.get("titre_en", p["titre"]) for pid, p in projs.items()}
    ctx = _esc({
        "nom": ident["nom"], "titre_cv": ad.titre_cv, "contact": "", "accroche": ad.accroche,
        "competences": [g.model_dump() for g in ad.competences],
        "projets": [{"titre": titre[p.id], "puce": p.puce} for p in ad.projets],
        "experience": exp, "formation": form, "langues": langues,
        "github": ident["github"],
    })
    ctx["contact"] = r" \textbar{} ".join(tex(c) for c in _contact(ident))
    ctx["L"] = LABELS[lang]
    ctx["babel"] = LABELS[lang]["babel"]
    return _env().get_template("cv.tex.j2").render(**ctx)


def render_letter_tex(profile: dict, ad, offer: dict) -> str:
    lang = ad.langue if ad.langue in LABELS else "fr"
    ident = profile["identite"]
    l = ad.lettre
    d = date.today()
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    date_txt = f"le {d.day} {mois[d.month - 1]} {d.year}" if lang == "fr" else d.strftime("%B %d, %Y")
    ctx = _esc({"nom": ident["nom"], "entreprise": offer.get("entreprise") or "", "lieu": offer.get("lieu") or "",
                "ville": ident["ville"].split(",")[0], "date": date_txt, "objet": l.objet,
                "destinataire": l.destinataire, "paragraphes": l.paragraphes, "formule": l.formule})
    ctx["contact_lignes"] = r"\\ ".join(tex(c) for c in _contact(ident))
    ctx["L"] = LABELS[lang]
    ctx["babel"] = LABELS[lang]["babel"]
    return _env().get_template("lettre.tex.j2").render(**ctx)


def slug(s: str) -> str:
    import unicodedata
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")[:50] or "offre"


def render_all(profile: dict, ad, offer: dict, app_id: int | str) -> tuple[Path, Path]:
    base = OUT / f"{app_id:0>3}-{slug(offer.get('entreprise') or '')}-{slug(offer['titre'])}"
    nom = slug(profile["identite"]["nom"])
    cv = compile_pdf(render_cv_tex(profile, ad), base / f"CV_{nom}.pdf")
    lt = compile_pdf(render_letter_tex(profile, ad, offer), base / f"Lettre_{nom}.pdf")
    return cv, lt


def pdf_text(path: Path) -> str:
    """Texte tel qu'un ATS le lira dans le PDF (vérifie que le CV est lisible par machine)."""
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)
