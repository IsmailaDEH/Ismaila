import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jobpilot import ats, pipeline, render, store  # noqa: E402
from jobpilot.profile import load_profile, profile_text  # noqa: E402
from jobpilot.tailor import Adaptation, tailor_heuristic, validate  # noqa: E402

OFFRE = ("Stage M2 – simulation de qubits à ions piégés. Missions : refroidissement laser, équation maîtresse "
         "de Lindblad, optique quantique. Compétences : Python, QuTiP, C++. Contact : rh@labo.example.org")


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBPILOT_DB", str(tmp_path / "t.sqlite"))
    monkeypatch.setattr(render, "OUT", tmp_path / "sorties")


def test_mots_cles_sans_bruit():
    kws = ats.extract_keywords(OFFRE)
    assert "ions piégés" in kws and "lindblad" in kws and "qutip" in kws
    assert not any("@" in k or k in {"org", "example", "contact"} for k in kws)


def test_trait_union_et_accents():
    assert ats._contains("exact master-equation results", "master equation")
    assert ats._contains("ions pieges", "ions piégés")


def test_score_separe_justifiable_et_absent():
    s = ats.score("Python Lindblad", ["python", "lindblad", "ions piégés", "qutip"], profile_text(load_profile()))
    assert s["score"] == 50
    assert "ions piégés" in s["manquants_justifiables"]
    assert "qutip" in s["absents_du_profil"]  # jamais revendiqué : absent du profil


def test_validate_retire_projet_invente():
    prof = load_profile()
    ad = tailor_heuristic(prof, {"titre": "Stage", "entreprise": "X", "lieu": "", "description": OFFRE, "url": ""})
    data = ad.model_dump()
    data["projets"].append({"id": "projet-invente", "puce": "faux"})
    ad2 = validate(Adaptation.model_validate(data), prof)
    assert all(p.id != "projet-invente" for p in ad2.projets)


def test_echappement_latex():
    assert render.tex("50% & R&D_1 #2") == r"50\% \& R\&D\_1 \#2"
    assert render.tex("10^5") == r"10\textsuperscript{5}"


def test_pipeline_complet_sans_envoi():
    oid = pipeline.add_manual_offer(titre="Stage M2 ions piégés", entreprise="Labo", description=OFFRE)
    r = pipeline.prepare(oid, mode="heuristique")
    assert Path(r["cv"]).exists() and Path(r["lettre"]).exists()
    assert r["ats_apres"] >= r["ats_avant"]
    assert "Lindblad" in render.pdf_text(Path(r["cv"]))  # le PDF est lisible par un ATS
    apercu = pipeline.send_application(r["candidature"])  # sans confirmation : rien ne part
    assert apercu["envoye"] is False and apercu["apercu"]["a"] == "rh@labo.example.org"
    assert store.get_application(r["candidature"])["statut"] == "pret"
