# DECISIONS — journal des décisions techniques (ADR condensés)

Format : contexte → décision → conséquences. Les décisions les plus récentes en bas.

### D1 — Monorepo dans `quantum-nexus/` du dépôt portfolio existant
Le dépôt contenait déjà un portfolio (12 projets de physique numérique, CI dédiée). QUANTUM NEXUS est
placé dans un sous-dossier autonome avec sa propre CI (`.github/workflows/quantum-nexus.yml`, filtrée
par chemin) pour ne rien casser. Extraction dans un dépôt dédié possible sans modification.

### D2 — Moteurs maison NumPy/SciPy plutôt que QuTiP/Qiskit
QuTiP et Qiskit ne sont pas installés dans l'environnement et sont lourds (Qiskit ≈ 200 Mo de
dépendances, cycles de version rapides). Les besoins (≤ 10 qubits, qubit/2 qubits ouverts) sont
couverts par un simulateur à vecteur d'état et des superopérateurs de Lindblad écrits en NumPy,
**validés contre des résultats analytiques** (Grover, QFT ↔ FFT, téléportation, exponentielles
T₁/T₂, formule de Rabi). L'interface `Simulation` permet d'ajouter plus tard un moteur QuTiP/Qiskit
optionnel sans changer l'API.

### D3 — SQLite par défaut, PostgreSQL possible
Usage local, mono-utilisateur, sans service à installer → SQLite (mode WAL, clés étrangères).
SQLAlchemy 2 rend PostgreSQL disponible via `QN_DATABASE_URL`. Les résultats de simulation sont
stockés en JSON avec paramètres, graine et version du moteur → reproductibilité.

### D4 — Bac à sable par sous-processus + hook d'audit + rlimits + netns (pas de Docker obligatoire)
Exiger Docker pour exécuter un script rendrait l'application lourde en local. On empile :
`python -I`, environnement vidé, `setrlimit` (CPU, mémoire, fichiers, descripteurs), espace de
noms réseau vide via `unshare --user --net` quand le noyau le permet, et un hook d'audit PEP 578
(non désinstallable depuis Python) bloquant réseau, sous-processus, `ctypes` et accès fichiers hors
périmètre. Limite connue : un hook d'audit n'est pas une frontière de sécurité absolue (extensions
C) — pour du code réellement hostile, utiliser le conteneur fourni (`read_only`, `cap_drop: ALL`,
utilisateur non root). Documenté dans `docs/SECURITY.md`.

### D5 — Notebooks à rejeu déterministe
Un noyau persistant garderait un état caché (cellules exécutées dans le désordre) et compliquerait
l'isolation. Chaque exécution rejoue les cellules de code dans l'ordre dans un interpréteur vierge :
les notebooks sont reproductibles par construction. Coût : recalcul des cellules précédentes.

### D6 — Assistant : mode « référence » déterministe + fournisseurs optionnels
Aucune API payante n'est obligatoire. Sans modèle configuré, l'assistant assemble uniquement des
informations vérifiables (documentation des moteurs, résultats calculés, diagnostic d'erreurs par
motifs, exemples validés, exercices à solutions calculées, résumé extractif). Ollama (local),
toute API compatible OpenAI, ou Anthropic se branchent par variables d'environnement. Le prompt
système impose les sections « Résultats calculés / Hypothèses / Extraits / Interprétation ».

### D7 — PDF des rapports : LaTeX si présent, sinon Chromium (HTML + MathML)
L'installation de TeX Live a été refusée dans l'environnement de développement (action privilégiée).
Chaîne retenue : Markdown → pandoc → LaTeX → PDF si un moteur (tectonic/xelatex/lualatex/pdflatex)
existe ; sinon pandoc → HTML autonome (MathML) → Chromium headless → PDF. L'export `.tex` reste
toujours disponible. L'image Docker inclut TeX Live (rendu typographique LaTeX natif).

### D8 — TypeScript 5.9 plutôt que 7.0
`typescript@7` (portage natif) était la dernière version publiée ; l'écosystème (plugins Vite,
types) est validé sur 5.x. Version 5.9 épinglée. `@playwright/test` épinglé sur 1.63.0 pour
correspondre au navigateur Chromium préinstallé.

### D9 — Monaco embarqué (pas de CDN)
`@monaco-editor/react` charge Monaco depuis un CDN par défaut : incompatible avec l'usage hors
ligne. Monaco est importé localement (`loader.config({ monaco })`) avec ses workers Vite.

### D10 — Recherche académique : jamais de résultat de substitution
En cas d'échec réseau, l'API renvoie 503 avec un message explicite. Les métadonnées issues d'un PDF
sont marquées « non vérifiées » jusqu'à confirmation via Crossref (`/papers/{id}/verify`). Le BibTeX
n'émet que les champs connus et signale les métadonnées non vérifiées.

### D11 — Unités
Quantique 1D : électron, eV, nm, fs (ħ²/2mₑ = 0,0380998 eV·nm², CODATA 2018). Statistique : unités
réduites (k_B = J = 1). Classique/ingénierie : SI (sauf mécanique céleste : UA, an, M☉). Chaque
paramètre et grandeur affiche son unité.

### D12 — Développement parallèle par sous-agents
Les moteurs (quantique ; classique/ingénierie) et le frontend (science/visualisation ; flux de
travail) ont été développés par des sous-agents sur des fichiers disjoints, à partir d'un contrat
écrit (`ARCHITECTURE.md`, `app/sim/base.py`, socle UI) — puis intégrés et testés ensemble.
