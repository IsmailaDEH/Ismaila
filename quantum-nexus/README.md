<div align="center">

# ⚛ QUANTUM NEXUS

**Laboratoire scientifique numérique tout-en-un, local et open source**

Simulations physiques validées · IDE Python isolé · Labo 3D · Assistant scientifique · Recherche bibliographique · Rapports reproductibles

![Python](https://img.shields.io/badge/Python-3.11–3.13-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![React](https://img.shields.io/badge/React_19-20232A?logo=react&logoColor=61DAFB) ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white) ![Three.js](https://img.shields.io/badge/Three.js-000?logo=threedotjs) ![tests](https://img.shields.io/badge/tests-pytest%20·%20vitest%20·%20playwright-6e56cf)

</div>

![Simulation d'Ising 2D](docs/screenshots/02-ising.png)

## Pourquoi
Un étudiant ou un chercheur jongle d'ordinaire entre un notebook, des scripts de tracé, un gestionnaire
de références, un éditeur LaTeX et un tableur de suivi. QUANTUM NEXUS réunit ces outils dans **une seule
application locale**, sans abonnement, avec une exigence centrale : **chaque nombre affiché est calculé,
validé et reproductible**.

## Ce que fait l'application
| Module | Contenu |
|---|---|
| **Simulations** | 30 moteurs (quantique, statistique, classique, ingénierie) : équations, hypothèses, unités, paramètres interactifs, animations, **contrôles de validation contre des solutions exactes**, estimation d'erreur numérique, export CSV/JSON/PNG, sauvegarde |
| **Temps réel** | Ising 2D diffusé par WebSocket : la température se règle pendant que les spins évoluent |
| **Labo 3D** | Orbitales de l'hydrogène tirées de \|ψ\|², réseaux cristallins et pics de Bragg, spins 3D, champs E/B, N corps, sphère de Bloch (Three.js) |
| **IDE & notebooks** | Monaco, explorateur, console, figures, historique, versions, exemples ; exécution dans un **bac à sable** (rlimits, espace de noms réseau, hook d'audit) ; notebooks à rejeu déterministe |
| **Assistant** | Mode référence sans IA (toujours disponible) ou Ollama / API compatible OpenAI / Anthropic ; sépare résultats calculés, hypothèses, extraits et interprétation |
| **Recherche** | arXiv, Crossref, OpenAlex ; import PDF, annotations, notes, BibTeX, comparaison — jamais de référence inventée |
| **Rapports** | Markdown + LaTeX, figures et tableaux **liés aux runs sauvegardés**, numérotation, bibliographie, modèles universitaires, export HTML/TeX/PDF, annexe de reproductibilité, versions |
| **Projets** | Objectifs, tâches, calendrier, notes, historique et comparaison d'expériences, versions de fichiers, sauvegarde/restauration ZIP |

## Démarrage rapide
```bash
cd quantum-nexus
make install     # dépendances Python + npm
make serve       # http://127.0.0.1:8000
```
ou `docker compose up --build`. Détails : [docs/INSTALL.md](docs/INSTALL.md).

## Rigueur scientifique
Les moteurs déclarent des contrôles exécutés **à chaque calcul** et affichés dans l'onglet *Validation*.
Exemples : énergie d'Ising vs Onsager (1944) et énumération exacte des 65 536 états d'un réseau 4×4 ;
niveaux de Schrödinger vs ħω(n+½), n²π²ħ²/2mL² et équations transcendantes du puits fini, convergence
d'ordre 2 vérifiée ; Grover vs sin²((2k+1)θ), QFT vs FFT ; Lindblad vs exponentielles T₁/T₂ ;
pendule vs intégrale elliptique ; Kepler (3ᵉ loi, moment cinétique conservé à 10⁻¹⁰) ; Bateman ;
d'Alembert ; Airy (1,2197 λ/D) ; Biot–Savart sur l'axe…
→ **[Rapport de validation](docs/VALIDATION_REPORT.md)** (généré automatiquement, graine fixe).

## Architecture
```
frontend/  React 19 · TypeScript · Vite · Tailwind 4 · Plotly · Three.js · Monaco · KaTeX
backend/   FastAPI · SQLAlchemy (SQLite/PostgreSQL) · NumPy/SciPy/SymPy · pandoc
  app/sim/        30 moteurs, contrat commun Simulation/Result/Param
  app/sandbox/    exécution isolée du code utilisateur
  app/assistant/  fournisseurs IA optionnels + mode référence
  app/research/   arXiv · Crossref · OpenAlex · extraction PDF · BibTeX
  app/reports/    Markdown → HTML / LaTeX / PDF
```
Voir [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), API interactive sur `/docs`.

## Tests
```bash
make test   # pytest (moteurs, API, sécurité) + tsc + vitest
make e2e    # Playwright : critères de réussite dans un vrai navigateur
```

## Documentation
[Installation](docs/INSTALL.md) · [Manuel utilisateur](docs/USER_MANUAL.md) · [Validation scientifique](docs/VALIDATION_REPORT.md) · [Sécurité](docs/SECURITY.md) · [Feuille de route](docs/ROADMAP.md) · [Présentation portfolio](docs/PORTFOLIO.md)

## Captures d'écran
| | |
|---|---|
| ![Tableau de bord](docs/screenshots/00-dashboard.png) | ![Schrödinger](docs/screenshots/03-schrodinger.png) |
| ![IDE](docs/screenshots/05-ide.png) | ![Rapport](docs/screenshots/08-rapport.png) |

## Limites
Modèles **pédagogiques** : ils illustrent la physique et sont validés sur des cas de référence, mais ne
sont pas des simulateurs industriels certifiés. Le bac à sable est robuste pour un usage local ; pour du
code hostile, utiliser le conteneur Docker (voir [SECURITY.md](docs/SECURITY.md)).

Licence MIT.
