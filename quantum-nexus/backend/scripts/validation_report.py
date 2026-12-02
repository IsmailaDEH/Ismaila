"""Génère docs/VALIDATION_REPORT.md en exécutant CHAQUE moteur avec ses paramètres par défaut
et une graine fixe, puis en consignant les contrôles de validation calculés à l'exécution.

Usage : cd backend && python scripts/validation_report.py
"""
from __future__ import annotations

import platform
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import scipy  # noqa: E402

from app.sim import REGISTRY  # noqa: E402
from app.sim.base import ENGINE_VERSION  # noqa: E402

SEED = 20261202
OUT = Path(__file__).resolve().parents[2] / "docs" / "VALIDATION_REPORT.md"
DOMAINS = {"quantum": "Physique quantique", "statistical": "Physique statistique",
           "classical": "Physique classique", "engineering": "Ingénierie"}


def fmt(x: float) -> str:
    if x is None:
        return "—"
    if x == 0:
        return "0"
    a = abs(x)
    return f"{x:.3e}" if a < 1e-3 or a >= 1e5 else f"{x:.6g}"


def main() -> None:
    lines: list[str] = []
    total = passed = 0
    summary_rows = []
    by_domain: dict[str, list[str]] = {}
    for sid, cls in sorted(REGISTRY.items(), key=lambda kv: (kv[1].domain, kv[0])):
        t0 = time.perf_counter()
        try:
            r = cls().run({}, seed=SEED)
        except Exception as exc:  # noqa: BLE001
            by_domain.setdefault(cls.domain, []).append(f"### `{sid}` — ÉCHEC D'EXÉCUTION\n\n`{exc}`\n")
            summary_rows.append(f"| `{sid}` | {cls.title['fr']} | — | ✘ erreur |")
            continue
        dt = time.perf_counter() - t0
        checks = r["validation"]
        n_ok = sum(c["passed"] for c in checks)
        total += len(checks)
        passed += n_ok
        status = "✔" if checks and n_ok == len(checks) else ("—" if not checks else "✘")
        summary_rows.append(f"| `{sid}` | {cls.title['fr']} | {n_ok}/{len(checks)} | {status} | {dt:.2f} s |")
        sec = [f"### `{sid}` — {cls.title['fr']}\n",
               f"{cls.summary['fr']}\n",
               "**Hypothèses :** " + " ; ".join(a["fr"] for a in cls.assumptions) + "\n"]
        if checks:
            sec.append("| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |\n|---|---|---|---|---|---|")
            for c in checks:
                sec.append(f"| {c['name']['fr']} | {fmt(c['value'])} {c.get('unit', '')} | {fmt(c['reference'])} "
                           f"({c.get('reference_label') or 'réf.'}) | {fmt(c['error'])} ({c['mode']}) | {fmt(c['tol'])} | "
                           f"{'✔' if c['passed'] else '✘'} |")
        for e in r["error_estimate"]:
            sec.append(f"\n- *Erreur numérique* — {e['name']['fr']} : {fmt(e['value'])} ({e['method']['fr']})")
        for n in r["notes"]:
            sec.append(f"\n> {n['fr'] if isinstance(n, dict) else n}")
        if cls.pedagogical:
            sec.append("\n*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*")
        by_domain.setdefault(cls.domain, []).append("\n".join(sec) + "\n")

    try:
        out = subprocess.run([sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
                             cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=3600)
        pytest_line = [l for l in out.stdout.strip().splitlines() if "passed" in l or "failed" in l][-1]
    except Exception as exc:  # noqa: BLE001
        pytest_line = f"(pytest non exécuté : {exc})"

    lines += [
        "# Rapport de validation scientifique — QUANTUM NEXUS",
        "",
        f"*Généré automatiquement le {date.today().isoformat()} par `backend/scripts/validation_report.py`.*",
        f"Moteur {ENGINE_VERSION} · Python {platform.python_version()} · NumPy {np.__version__} · SciPy {scipy.__version__} · graine {SEED}",
        "",
        "## Méthode",
        "",
        "Chaque moteur déclare des **contrôles de validation calculés à l'exécution** : comparaison à une solution",
        "analytique exacte (Onsager, ħω(n+½), formules de Rabi, Bateman, Kepler, d'Alembert…), à une loi de",
        "conservation (norme, énergie, moment cinétique, trace), ou à une énumération exacte. Ce rapport exécute",
        "**tous les moteurs avec leurs paramètres par défaut** et une graine fixe ; il est donc reproductible.",
        "Les suites `pytest` ajoutent des tests plus exigeants (ordres de convergence, plusieurs régimes, énumération",
        "exacte d'Ising 4×4 sur 65 536 états, reproductibilité des graines, rejet des entrées invalides).",
        "",
        "## Synthèse",
        "",
        f"- **{len(REGISTRY)} moteurs**, **{passed}/{total} contrôles réussis** avec les paramètres par défaut.",
        f"- Suite de tests automatisés : `{pytest_line}`.",
        "",
        "| Moteur | Titre | Contrôles | Statut | Durée |",
        "|---|---|---|---|---|",
        *summary_rows,
        "",
    ]
    for dom in ("quantum", "statistical", "classical", "engineering"):
        if dom in by_domain:
            lines += [f"## {DOMAINS[dom]}", "", *by_domain[dom]]
    lines += ["## Limites connues", "",
              "- Les modèles sont **pédagogiques** : ils ne remplacent pas des codes de production validés",
              "  expérimentalement (en particulier la diffusion neutronique, explicitement illustrative).",
              "- Les contrôles portent sur des cas où une référence exacte existe ; hors de ces régimes",
              "  (ex. Ising près de T_c), seules les erreurs statistiques et de discrétisation sont rapportées.",
              "- Les tolérances tiennent compte des erreurs statistiques (≈ 4–5 σ) et de discrétisation estimées.", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{OUT} : {passed}/{total} contrôles, {len(REGISTRY)} moteurs ; {pytest_line}")


if __name__ == "__main__":
    main()
