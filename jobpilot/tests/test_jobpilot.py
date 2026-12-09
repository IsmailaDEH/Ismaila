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


# ---------------------------------------------------------------- v2 : édition, relance, profil, accès
def _candidature():
    oid = pipeline.add_manual_offer(titre="Stage M2 ions piégés", entreprise="Labo", description=OFFRE)
    return oid, pipeline.prepare(oid, mode="heuristique")["candidature"]


def test_modification_regenere_et_garde_les_faits():
    _, aid = _candidature()
    c = store.get_application(aid)["contenu"]
    c["accroche"] = "ACCROCHE MODIFIEE avec Lindblad"
    c["projets"] = c["projets"][:2] + [{"id": "inexistant", "puce": "faux projet"}]
    r = pipeline.update_content(aid, Adaptation.model_validate(c))
    a = store.get_application(aid)
    assert [p["id"] for p in a["contenu"]["projets"]] == [p["id"] for p in c["projets"][:2]]  # projet inventé retiré
    assert "ACCROCHE MODIFIEE" in render.pdf_text(Path(a["cv_pdf"]))
    assert r["ats_apres"] == a["ats_apres"]["score"]


def test_modification_interdite_apres_envoi():
    _, aid = _candidature()
    store.update_application(aid, statut="envoyee", envoyee_le=store.now())
    with pytest.raises(ValueError):
        pipeline.update_content(aid, Adaptation.model_validate(store.get_application(aid)["contenu"]))


def test_relance_due_et_apercu():
    _, aid = _candidature()
    store.update_application(aid, statut="envoyee", envoyee_le="2020-01-01T00:00:00+00:00")
    assert [r["id"] for r in store.due_followups()] == [aid]
    r = pipeline.followup(aid)
    assert r["envoye"] is False and r["apercu"]["objet"].startswith("Relance")
    assert store.stats()["a_relancer"] == 1


def test_profil_invalide_refuse(monkeypatch, tmp_path):
    from jobpilot import profile
    p = tmp_path / "p.yaml"
    p.write_text(profile.read_profile_text(), encoding="utf-8")
    monkeypatch.setenv("JOBPILOT_PROFILE", str(p))
    profile.load_profile.cache_clear()
    with pytest.raises(ValueError):
        profile.save_profile_text("identite: {nom: X}\n")
    with pytest.raises(ValueError):
        profile.save_profile_text("projets: [")
    profile.save_profile_text(p.read_text(encoding="utf-8"))
    assert (tmp_path / "p.yaml.bak").exists()
    profile.load_profile.cache_clear()


def test_pluriels_et_doublons():
    assert ats._contains("cat qubits", "cat qubit") and ats._contains("one cat qubit", "cat qubits")
    assert not ats._contains("mass", "mas")
    kws = ats.extract_keywords("cat qubit and cat qubits, surrogate model and surrogate models")
    assert kws.count("cat qubit") + kws.count("cat qubits") == 1


def test_acces_protege(monkeypatch):
    from fastapi.testclient import TestClient
    import app as webapp
    c = TestClient(webapp.app)
    assert c.get("/api/etat").status_code == 200
    monkeypatch.setenv("JOBPILOT_PASSWORD", "valeur-de-test")
    assert c.get("/api/etat").status_code == 401
    assert c.get("/api/etat", auth=("moi", "mauvaise")).status_code == 401
    assert c.get("/api/etat", auth=("moi", "valeur-de-test")).status_code == 200


def test_migration_ancienne_base(tmp_path, monkeypatch):
    import sqlite3
    db = tmp_path / "v1.sqlite"
    con = sqlite3.connect(db)
    con.executescript(store.SCHEMA)  # le schéma de base n'a pas relance_le : ajoutée par migration
    con.close()
    monkeypatch.setenv("JOBPILOT_DB", str(db))
    store.stats()
    cols = [r[1] for r in sqlite3.connect(db).execute("PRAGMA table_info(candidatures)")]
    assert "relance_le" in cols
