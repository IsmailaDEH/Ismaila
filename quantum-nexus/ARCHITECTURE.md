# ARCHITECTURE — QUANTUM NEXUS

## Vue d'ensemble

```
┌──────────────────────────── navigateur ────────────────────────────┐
│ React 19 + TypeScript + Vite + Tailwind v4                         │
│ Pages : Tableau de bord · Projets · Simulations · Labo 3D · IDE    │
│         (Monaco, notebooks) · Assistant · Recherche · Rapports     │
│ Visualisation : Plotly (2D), Three.js/WebGL (3D), Canvas (spins)   │
└──────────────┬──────────────────────────────┬──────────────────────┘
               │ REST JSON (/api/*)            │ WebSocket (/api/ws/*)
┌──────────────▼──────────────────────────────▼──────────────────────┐
│ FastAPI (uvicorn), 127.0.0.1:8000 — sert aussi frontend/dist        │
│  app/api/*        routeurs HTTP/WS, validation Pydantic             │
│  app/sim/*        moteurs (NumPy/SciPy) — contrat base.Simulation   │
│  app/sandbox/*    exécution isolée du code utilisateur              │
│  app/assistant/*  fournisseurs IA (none | ollama | openai | anthropic)│
│  app/research/*   arXiv · Crossref · OpenAlex · extraction PDF      │
│  app/reports/*    Markdown+LaTeX → HTML / .tex / PDF                │
│  app/core/*       config (env), base SQLAlchemy, modèles            │
└──────────────┬─────────────────────────────────────────────────────┘
               │ SQLAlchemy 2
        SQLite (~/.quantum-nexus/quantum_nexus.db) ou PostgreSQL (QN_DATABASE_URL)
        Fichiers : ~/.quantum-nexus/files/{papers,figures,reports}
```

## Contrat des simulations (`backend/app/sim/base.py`)

Chaque modèle est une sous-classe de `Simulation` décorée par `@register` :

| attribut | rôle |
|---|---|
| `id`, `domain` | identifiant unique ; `quantum` \| `statistical` \| `classical` \| `engineering` |
| `title`, `summary`, `explanation` | chaînes bilingues `t(fr, en)` ; `explanation` en Markdown + `$LaTeX$` |
| `equations` | liste de chaînes LaTeX (rendues par KaTeX) |
| `assumptions` | hypothèses du modèle (bilingues) |
| `params` | `Param(name, label, default, unit, kind, min, max, step, choices, help, log)` |
| `references` | ouvrages / articles RÉELS (classiques) |
| `pedagogical`, `stochastic`, `streamable` | drapeaux |

`compute(p, rng, res)` remplit un `Result` :

- `res.scalar(key, value, unit, label, uncertainty)`
- `res.plot(id, title, x_label, y_label, traces, kind="xy", log_x, log_y)` — trace :
  `{name, x, y, mode: "lines"|"markers"|"markers+lines", type?: "bar"|"heatmap", error_y?, dash?, color?, z?}`
- `res.field_(id, kind, title, data)` — champs pour visualisations spécialisées (voir ci-dessous)
- `res.check(name, value, reference, tol, mode="rel"|"abs", unit, reference_label)` — validation
- `res.error(name, value, method)` — estimation d'erreur numérique
- `res.table(id, title, columns, rows)`, `res.note(text)`
- `res.animation = {"kind": ..., "dt": s, "frames": [...], ...}`

### Types de `fields` (consommés par le frontend)

| kind | data |
|---|---|
| `spins2d` | `{L, spins: int[][] (±1)}` (chaîne 1D : `rows: 1`) |
| `wave1d` | `{x: [], V: [], E: [], psi: [[...]]}` |
| `heatmap` | `{x: [], y: [], z: [[...]], x_label, y_label, z_label, colorscale?}` |
| `bloch` | `{vectors: [[x,y,z],...], labels?: [], trajectory?: [[x,y,z],...]}` |
| `points3d` | `{points: [[x,y,z],...], values?: [], colors?: [], size?, bonds?: [[i,j],...], unit}` |
| `vectors3d` | `{origins: [[...]], vectors: [[...]], magnitudes: [], charges?: [{pos, q}], unit}` |
| `surface` | `{x: [], y: [], z: [[...]], x_label, y_label, z_label}` |
| `trajectories3d` | `{paths: [[[x,y,z],...], ...], names: [], unit}` |
| `circuit` | `{n_qubits, gates: [{name, targets, controls, params}]}` |
| `density_matrix` | `{re: [[...]], im: [[...]], labels: []}` |

### Animations (`res.animation`)

| kind | frames |
|---|---|
| `lines` | `{t, traces: [{name, x, y}]}` (ex. paquet d'onde, corde vibrante) |
| `heatmap` | `{t, z: [[...]]}` (champ 2D, diffusion) |
| `particles2d` | `{t, points: [[x,y],...]}` (+ `trail: true`) ; `pendulum` : `{t, points}` avec `pivot` |

Taille : les moteurs sous-échantillonnent (≤ ~800 points par trace, ≤ ~200 images).

### Réponse `POST /api/simulations/{id}/run`

```json
{ "simulation": "ising-2d", "engine_version": "0.1.0", "params": {...}, "seed": 42,
  "runtime_s": 0.3, "scalars": {...}, "plots": [...], "fields": [...], "animation": null,
  "validation": [...], "error_estimate": [...], "tables": [...], "notes": [...],
  "pedagogical": true, "all_checks_passed": true, "run_id": 12 }
```

## API REST (préfixe `/api`)

| méthode | chemin | rôle |
|---|---|---|
| GET | `/health` | état, version, capacités (LaTeX, isolement réseau, IA) |
| GET | `/simulations` · `/simulations/{id}` | catalogue / métadonnées |
| POST | `/simulations/{id}/run` | `{params, seed?, project_id?, save?, name?}` |
| WS | `/ws/simulations/{id}?params=<json>&seed=` | flux ; le client envoie `{"T":2.5}`, `{"reset":true}`, `{"stop":true}` |
| GET/DELETE | `/runs`, `/runs/{id}` | historique (`?project_id=`) |
| GET | `/runs/{id}/export?format=json\|csv` | export (CSV : tous les graphiques/tableaux) |
| POST | `/runs/compare` | `{ids:[...]}` → paramètres + scalaires côte à côte |
| CRUD | `/projects`, `/projects/{id}` | projets (objectifs, statut, tags) |
| GET/POST | `/projects/{id}/export` · `/projects/import` | sauvegarde/restauration ZIP |
| CRUD | `/projects/{id}/tasks`, `/tasks/{id}` | tâches/objectifs/jalons (calendrier via `due_date`) |
| CRUD | `/projects/{id}/notes`, `/notes/{id}` | notes de recherche |
| CRUD | `/projects/{id}/files`, `/files/{id}` | fichiers de l'IDE ; `/files/{id}/versions` |
| POST | `/sandbox/run` | `{code, project_id?, file_id?}` → `{status, stdout, stderr, figures, duration_s, ...}` |
| GET | `/executions` | historique d'exécution |
| CRUD | `/notebooks`, `/notebooks/{id}` ; POST `/notebooks/{id}/run` | notebooks (rejeu déterministe des cellules) |
| GET | `/examples` | bibliothèque d'exemples scientifiques |
| GET | `/assistant/status` · POST `/assistant/chat` | assistant (fonctionne sans IA : mode « référence ») |
| GET | `/research/search?q=&source=arxiv\|crossref\|openalex` | recherche publique |
| CRUD | `/papers`, POST `/papers/upload`, GET `/papers/{id}/pdf`, `/papers/{id}/bibtex` | bibliothèque |
| CRUD | `/papers/{id}/annotations` | annotations |
| CRUD | `/reports`, GET `/reports/templates`, POST `/reports/{id}/render?format=html\|pdf\|tex\|md` | rapports ; `/reports/{id}/versions` |
| GET | `/dashboard` | statistiques |
| GET | `/backup` · POST `/restore` | sauvegarde complète |
| GET/PUT | `/settings` | préférences non secrètes |

OpenAPI : `http://localhost:8000/docs`.

## Exécution isolée (`app/sandbox`)
Sous-processus `python -I -S` dans un répertoire temporaire, environnement vidé ; `setrlimit`
(CPU, mémoire virtuelle, taille fichier, nombre de processus, descripteurs) ; espace de noms
réseau vide via `unshare --user --net` lorsque disponible ; hook d'audit Python (PEP 578)
installé avant le code utilisateur interdisant sockets, sous-processus, `ctypes`, écriture hors
du répertoire de travail ; délai mural ; sortie tronquée. Voir `docs/SECURITY.md`.

## Persistance
Tables : `projects, tasks, notes, files, file_versions, simulation_runs, executions, notebooks,
papers, annotations, reports, report_versions, settings`. Les résultats de simulation sont stockés
en JSON (colonne `result`) avec paramètres, graine et version du moteur → reproductibilité.

### Champs optionnels ajoutés par les moteurs
Animations : `pivot`, `chain`, `trail`, `bounds`, `fixed`, `names`, `y_range` ; graphiques : `equal_axes`.
Le frontend les utilise s'ils sont présents et les ignore sinon. Les réponses HTTP volumineuses sont
compressées (gzip).
