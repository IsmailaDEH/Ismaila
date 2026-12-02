"""Tests de bout en bout de l'API (scénarios des critères de réussite)."""
import io
import zipfile

import pytest


def test_health(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["simulations"] >= 2


def test_catalogue_metadata(client):
    sims = client.get("/api/simulations").json()
    ids = {s["id"] for s in sims}
    assert {"ising-2d", "schrodinger-1d"} <= ids
    for s in sims:
        assert s["equations"] and s["params"] is not None
    assert client.get("/api/simulations/nope").status_code == 404


def test_run_validation_errors(client):
    assert client.post("/api/simulations/ising-2d/run", json={"params": {"L": 9999}}).status_code == 422
    assert client.post("/api/simulations/ising-2d/run", json={"params": {"bogus": 1}}).status_code == 422
    assert client.post("/api/simulations/ising-2d/run", json={"seed": -1}).status_code == 422


def test_ising_temperature_changes_results(client, project):
    """Critère : exécuter Ising, modifier T et observer les résultats."""
    lo = client.post("/api/simulations/ising-2d/run", json={"params": {"L": 16, "T": 1.5, "n_meas": 400}, "seed": 1,
                                                           "save": True, "project_id": project["id"]}).json()
    hi = client.post("/api/simulations/ising-2d/run", json={"params": {"L": 16, "T": 3.5, "n_meas": 400}, "seed": 1,
                                                           "save": True, "project_id": project["id"]}).json()
    assert lo["scalars"]["m"]["value"] > 0.9 > 0.3 > hi["scalars"]["m"]["value"]
    assert lo["run_id"] and hi["run_id"]
    cmp = client.post("/api/runs/compare", json={"ids": [lo["run_id"], hi["run_id"]]}).json()
    assert cmp["params"]["T"] == [1.5, 3.5]
    runs = client.get(f"/api/runs?project_id={project['id']}").json()
    assert len(runs) == 2
    csv = client.get(f"/api/runs/{lo['run_id']}/export?format=csv").text
    assert "[scalars]" in csv and "ising-2d" in csv


def test_schrodinger_run(client):
    r = client.post("/api/simulations/schrodinger-1d/run", json={"params": {"potential": "harmonic"}}).json()
    assert r["all_checks_passed"] is True
    assert any(f["kind"] == "wave1d" for f in r["fields"])


def test_websocket_stream_and_control(client):
    import json
    with client.websocket_connect("/api/ws/simulations/ising-2d?params=" + json.dumps({"L": 16, "T": 1.0}) + "&seed=3") as ws:
        f1 = ws.receive_json()
        assert f1["L"] == 16 and len(f1["spins"]) == 256
        ws.send_json({"T": 4.0})
        for _ in range(10):
            f = ws.receive_json()
        assert f["T"] == 4.0
        ws.send_json({"stop": True})


def test_project_crud_files_versions(client, project):
    pid = project["id"]
    files = client.get(f"/api/projects/{pid}/files").json()
    assert files[0]["path"] == "main.py"
    fid = files[0]["id"]
    client.patch(f"/api/files/{fid}", json={"content": "print(1)"})
    client.patch(f"/api/files/{fid}", json={"content": "print(2)", "snapshot": True})
    vers = client.get(f"/api/files/{fid}/versions").json()
    assert len(vers) >= 1
    restored = client.post(f"/api/files/{fid}/restore/{vers[0]['version']}").json()
    assert restored["content"] == "print(1)"
    assert client.post(f"/api/projects/{pid}/files", json={"path": "../evil.py"}).status_code == 422
    assert client.post(f"/api/projects/{pid}/files", json={"path": "/abs.py"}).status_code == 422
    assert client.post(f"/api/projects/{pid}/files", json={"path": "main.py"}).status_code == 409


def test_tasks_and_dashboard(client, project):
    pid = project["id"]
    t = client.post(f"/api/projects/{pid}/tasks", json={"title": "Comparer à Onsager", "due_date": "2027-01-15"}).json()
    assert client.post(f"/api/projects/{pid}/tasks", json={"title": "x", "due_date": "15/01/2027"}).status_code == 422
    client.patch(f"/api/tasks/{t['id']}", json={"status": "done"})
    d = client.get("/api/dashboard").json()
    assert d["counts"]["tasks_done"] >= 1 and len(d["activity"]) == 30


def test_sandbox_endpoint_and_history(client, project):
    r = client.post("/api/sandbox/run", json={"code": "import numpy as np\nprint(np.pi)", "project_id": project["id"]}).json()
    assert r["status"] == "ok" and r["stdout"].startswith("3.14159")
    hist = client.get(f"/api/executions?project_id={project['id']}").json()
    assert hist[0]["id"] == r["id"]
    assert client.get("/api/figures/..%2F..%2Fetc%2Fpasswd").status_code in (400, 404)
    assert "root:" not in client.get("/api/figures/../../etc/passwd").text  # normalisé → jamais le fichier hôte
    assert "root:" not in client.get("/..%2F..%2F..%2Fetc%2Fpasswd").text


def test_notebook_replay(client, project):
    nb = client.post("/api/notebooks", json={"title": "NB", "project_id": project["id"], "cells": [
        {"type": "code", "source": "x = 3"}, {"type": "markdown", "source": "# titre"},
        {"type": "code", "source": "print(x ** 2)"}, {"type": "code", "source": "1/0"},
        {"type": "code", "source": "print('after')"}]}).json()
    out = client.post(f"/api/notebooks/{nb['id']}/run", json={}).json()
    st = [c.get("outputs", {}) and c["outputs"]["status"] for c in out["cells"]]
    assert st == ["ok", None, "ok", "error", "skipped"]
    assert out["cells"][2]["outputs"]["stdout"].strip() == "9"


def test_report_render_all_formats(client, project):
    run = client.post("/api/simulations/schrodinger-1d/run", json={"params": {"potential": "infinite_well"}, "save": True,
                                                                  "project_id": project["id"]}).json()
    paper = client.post("/api/papers", json={"title": "Crystal statistics", "authors": ["Lars Onsager"], "year": 1944,
                                             "venue": "Physical Review", "source": "manual"}).json()
    content = (f"Résultats du puits infini.\n\n{{{{figure:run={run['run_id']}:plot=wavefunctions|caption=Fonctions d'onde|label=fig-psi}}}}\n\n"
               f"Voir {{{{ref:fig-psi}}}}. {{{{table:run={run['run_id']}:table=levels|caption=Niveaux}}}}\n\n"
               f"{{{{validation:run={run['run_id']}}}}}\n\nSolution exacte d'Onsager [@{paper['bibkey']}].\n")
    rep = client.post("/api/reports", json={"title": "Rapport test", "template": "lab", "project_id": project["id"]}).json()
    client.patch(f"/api/reports/{rep['id']}", json={"content": content})
    md = client.post(f"/api/reports/{rep['id']}/render?format=md").text
    assert "Figure 1" in md and "Annexe : reproductibilité" in md and str(run["seed"]) in md
    html = client.post(f"/api/reports/{rep['id']}/render?format=html")
    assert html.status_code == 200 and b"<img" in html.content
    assert client.post(f"/api/reports/{rep['id']}/render?format=tex").status_code == 200
    pdf = client.post(f"/api/reports/{rep['id']}/render?format=pdf")
    if pdf.status_code == 200:
        assert pdf.content[:4] == b"%PDF"
    else:  # aucun moteur PDF sur la machine de test
        assert pdf.status_code == 503
    v = client.post(f"/api/reports/{rep['id']}/versions", json={"message": "v1"}).json()
    assert v["version"] == 1
    prev = client.post("/api/reports/preview/resolve", json={"content": content}).json()
    assert "[[Figure 1]]" in prev["markdown"] and str(run["run_id"]) in {str(k) for k in prev["runs"]}


def test_project_export_import_roundtrip(client, project):
    pid = project["id"]
    client.post(f"/api/projects/{pid}/tasks", json={"title": "Tâche exportée"})
    client.post("/api/simulations/ising-1d/run", json={"params": {"N": 20, "n_meas": 200}, "save": True, "project_id": pid})
    z = client.get(f"/api/projects/{pid}/export").content
    assert zipfile.ZipFile(io.BytesIO(z)).read("files/main.py")
    imp = client.post("/api/projects/import", files={"file": ("p.zip", z, "application/zip")}).json()
    assert imp["counts"]["tasks"] >= 1 and imp["counts"]["runs"] >= 1
    assert client.post("/api/projects/import", files={"file": ("x.zip", b"garbage", "application/zip")}).status_code == 422
    client.delete(f"/api/projects/{imp['id']}")


def test_full_backup_restore(client, project):
    z = client.get("/api/backup").content
    before = len(client.get("/api/projects").json())
    r = client.post("/api/restore", files={"file": ("b.zip", z, "application/zip")}).json()
    assert r["projects"] >= 1
    assert len(client.get("/api/projects").json()) == before + r["projects"]


def test_assistant_reference_mode(client):
    st = client.get("/api/assistant/status").json()
    assert st["provider"] == "none"
    r = client.post("/api/assistant/chat", json={"task": "explain_simulation", "simulation_id": "ising-2d",
                                                 "messages": [{"role": "user", "content": "Explique"}]}).json()
    assert r["mode"] == "reference" and "Onsager" in r["reply"]
    d = client.post("/api/assistant/chat", json={"task": "debug", "code": "import foo",
                                                 "stderr": "ModuleNotFoundError: No module named 'foo'"}).json()
    assert "foo" in d["reply"]
    c = client.post("/api/assistant/chat", json={"task": "generate_code", "messages": [{"role": "user", "content": "code FFT d'un signal"}]}).json()
    assert "```python" in c["reply"]
    e = client.post("/api/assistant/chat", json={"task": "exercises", "lang": "en"}).json()
    assert "Solution" in e["reply"]


def test_settings_whitelist(client):
    assert client.put("/api/settings", json={"language": "en"}).json()["language"] == "en"
    assert client.put("/api/settings", json={"api_key": "x"}).status_code == 422


def test_research_offline_is_explicit(client):
    r = client.get("/api/research/search?q=ising&source=arxiv")
    assert r.status_code == 503  # jamais de résultats inventés


def test_paper_library_and_pdf_upload(client):
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.setTitle("Document de test (données de test)")
    c.setAuthor("Auteur Test")
    c.drawString(72, 750, "Test document. Identifier: 10.0000/qn.test.fixture")
    c.drawString(72, 730, "The Ising model exhibits a phase transition in two dimensions.")
    c.save()
    up = client.post("/api/papers/upload", files={"file": ("test.pdf", buf.getvalue(), "application/pdf")}).json()
    assert up["title"].startswith("Document de test") and up["metadata_verified"] is False
    assert up["extraction"]["doi_candidate"] == "10.0000/qn.test.fixture"
    assert client.post("/api/papers/upload", files={"file": ("x.pdf", b"not a pdf", "application/pdf")}).status_code == 415
    pid = up["id"]
    a = client.post(f"/api/papers/{pid}/annotations", json={"page": 1, "quote": "phase transition", "comment": "clé"}).json()
    assert a["paper_id"] == pid
    bib = client.get(f"/api/papers/{pid}/bibtex").text
    assert bib.startswith("@misc{") and "non vérifiées" in bib
    assert client.get(f"/api/papers/{pid}/pdf").content[:4] == b"%PDF"
    s = client.post("/api/assistant/chat", json={"task": "summarize_document", "paper_id": pid}).json()
    assert "Ising" in s["reply"]
