# TASKS — état des tâches

Légende : ✅ fait et testé · 🟡 partiel · ⏳ à faire

## Phase 0–1 : fondations
- ✅ Analyse de l'environnement (Python 3.13, Node 22, pandoc, Chromium ; pas de LaTeX ; API académiques bloquées par le proxy de la session cloud)
- ✅ CLAUDE.md, MASTER_PLAN.md, ARCHITECTURE.md, DECISIONS.md
- ✅ Contrat `Simulation` / `Result` / `Param` (validation, unités, bilingue, sérialisation)
- ✅ Persistance SQLAlchemy (13 tables), dossiers de données
- ✅ Bac à sable (rlimits, netns, hook d'audit, figures, cellules) + 23 tests de sécurité
- ✅ API REST + WebSocket (simulations, projets, tâches, notes, fichiers versionnés, notebooks, exécutions, recherche, rapports, assistant, sauvegarde, réglages)
- ✅ Rapports : directives liées aux données, numérotation, bibliographie, annexe de reproductibilité, export md/html/tex/pdf
- ✅ Assistant mode référence + fournisseurs Ollama/OpenAI-compatible/Anthropic

## Phase 2 : moteurs (30)
- ✅ Statistique : `ising-1d`, `ising-2d` (+ temps réel), `spin-configuration-3d`, `kinetic-monte-carlo`, `random-walk-diffusion`
- ✅ Quantique : `schrodinger-1d`, `tdse-wavepacket`, `harmonic-oscillator`, `tunneling`, `qubit-bloch`, `bell-states`, `decoherence-lindblad`, `quantum-circuit`, `hydrogen-orbital`
- ✅ Classique : `pendulum`, `double-pendulum`, `orbital-mechanics`, `n-body`, `wave-equation`, `heat-equation`, `interference-diffraction`, `electrostatics`, `magnetostatics`, `crystal-lattice`
- ✅ Ingénierie : `rlc-circuit`, `signal-fourier`, `pid-control`, `heat-transfer`, `radioactive-decay`, `neutron-diffusion` (pédagogique)
- ✅ Rapport de validation généré (`docs/VALIDATION_REPORT.md`)

## Phase 3 : interface
- ✅ Socle : thèmes sombre/clair, FR/EN, navigation latérale (Alt+1…8), panneaux redimensionnables, primitives accessibles
- ✅ 9 pages : tableau de bord, projets (tâches, calendrier, notes, comparaison, versions, sauvegarde), simulations (temps réel, validation, théorie, export), labo 3D, IDE (Monaco, console, figures, historique, versions, exemples) & notebooks, assistant, recherche (recherche, bibliothèque, lecteur, comparaison), rapports (aperçu en direct, directives, versions, export), réglages

## Phase 4 : bout en bout
- ✅ Spécifications Playwright des critères de réussite (8/8)
- ✅ Captures d'écran réelles, manuel utilisateur, README, présentation portfolio
- ⏳ Tester sur une machine avec Internet : recherche réelle, Docker, PDF LaTeX, Ollama

## Prochaines tâches (après 0.1)
- ⏳ Ising : algorithme de Wolff + analyse de taille finie automatisée
- ⏳ seccomp/Landlock pour le bac à sable
- ⏳ File de calcul avec progression/annulation
- ⏳ Import/export `.ipynb`
- ⏳ Arrondi des grands tableaux d'animation (taille JSON) — compression gzip déjà active
