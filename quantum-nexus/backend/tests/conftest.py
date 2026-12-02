import os
import tempfile

import pytest

# Répertoire de données isolé pour toute la session de tests (jamais ~/.quantum-nexus)
_TMP = tempfile.mkdtemp(prefix="qn-tests-")
os.environ["QN_DATA_DIR"] = _TMP
os.environ.setdefault("QN_RESEARCH_OFFLINE", "1")


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.core.config import settings
    from app.main import app
    settings.data_dir = __import__("pathlib").Path(_TMP)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def project(client):
    p = client.post("/api/projects", json={"name": "Projet de test"}).json()
    yield p
    client.delete(f"/api/projects/{p['id']}")
