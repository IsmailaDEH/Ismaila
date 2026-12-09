"""JobPilot : recherche d'offres, CV ATS et lettre adaptés en LaTeX, envoi validé."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = Path(os.environ.get("JOBPILOT_SORTIES") or ROOT / "sorties")
