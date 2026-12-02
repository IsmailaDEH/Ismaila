"""Lanceur local : `python -m app` (depuis backend/) → http://127.0.0.1:8000."""
import argparse
import threading
import webbrowser

import uvicorn

from app.core.config import settings


def main() -> None:
    ap = argparse.ArgumentParser(description="QUANTUM NEXUS — serveur local")
    ap.add_argument("--host", default=settings.host)
    ap.add_argument("--port", type=int, default=settings.port)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--reload", action="store_true")
    a = ap.parse_args()
    if a.host not in ("127.0.0.1", "localhost"):
        print(f"⚠  Écoute sur {a.host} : l'application devient accessible depuis le réseau. "
              "Il n'y a pas d'authentification : réservez cet usage à un conteneur ou un réseau de confiance.")
    if not a.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{a.port}")).start()
    uvicorn.run("app.main:app", host=a.host, port=a.port, reload=a.reload)


if __name__ == "__main__":
    main()
