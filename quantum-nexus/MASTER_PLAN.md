# MASTER PLAN — QUANTUM NEXUS

> Laboratoire scientifique numérique local : simulations validées, IDE isolé, visualisation 2D/3D,
> assistant optionnel, recherche bibliographique, rapports reproductibles, gestion de projets.

## Vision
Un étudiant, chercheur ou ingénieur lance **une seule application locale** (sans abonnement) pour
modéliser, calculer, visualiser, documenter et reproduire un travail scientifique. La rigueur prime :
chaque résultat affiché est calculé, accompagné de ses hypothèses, de ses unités, d'une estimation
d'erreur et de contrôles de validation contre une référence exacte quand elle existe.

## Principes directeurs
1. **Vérité numérique** — aucune donnée fabriquée ; validation à l'exécution + tests unitaires.
2. **Reproductibilité** — graine, paramètres et version du moteur stockés avec chaque résultat ;
   rapports avec annexe de reproductibilité ; notebooks à rejeu déterministe.
3. **Local d'abord** — fonctionne hors ligne (sauf recherche publique) ; IA optionnelle.
4. **Sécurité par couches** — code utilisateur isolé ; entrées validées ; aucun secret versionné.
5. **Évolutivité** — contrat de moteur unique, API documentée (OpenAPI), frontend modulaire.

## Phases

| Phase | Contenu | État |
|---|---|---|
| 0 | Analyse de l'environnement, architecture, contrat des moteurs, règles (CLAUDE.md) | ✅ |
| 1 | Noyau : Ising 1D/2D (Metropolis, Onsager, matrice de transfert), Schrödinger 1D, persistance, API, bac à sable, rapports, assistant référence | ✅ |
| 2 | Moteurs étendus : quantique (TDSE, oscillateur, effet tunnel, Bloch, Bell, Lindblad, circuits), labo 3D (orbitales, cristaux, Ising 3D), classique, ondes, ingénierie, cinétique | ✅ (voir PROGRESS) |
| 3 | Frontend complet : tableau de bord, projets, simulations (temps réel), labo 3D, IDE/notebooks, assistant, recherche, rapports, réglages, i18n, thèmes | ✅ (voir PROGRESS) |
| 4 | Tests de bout en bout (Playwright) des critères de réussite, captures, documentation | ✅ (voir PROGRESS) |
| 5 | Durcissement : seccomp/landlock, authentification optionnelle, performances (workers), PostgreSQL testé | ⏳ |
| 6 | Extensions : QuTiP/Qiskit optionnels, DFT jouet, éléments finis 2D, GPU (CuPy), collaboration | ⏳ |

## Architecture
Voir `ARCHITECTURE.md` (composants, contrat des moteurs, API) et `DECISIONS.md` (choix justifiés).

## Critères de réussite (tous couverts par des tests automatisés)
| Critère | Test |
|---|---|
| Lancer l'application localement | `make serve` ; e2e `webServer` |
| Créer un projet | `test_api.py::test_project_crud_files_versions`, e2e `critères` |
| Ising : exécuter, modifier T, observer | `test_ising_temperature_changes_results`, WebSocket, e2e |
| Résoudre Schrödinger | `test_schrodinger_against_exact`, e2e |
| Visualiser un état quantique | e2e (sphère de Bloch / fonctions d'onde) |
| Exécuter du Python isolé | `test_sandbox.py`, e2e IDE |
| Sauvegarder, fermer, rouvrir sans perte | e2e (redémarrage du serveur sur la même base) |
| Générer un rapport | `test_report_render_all_formats`, e2e |
| Exécuter les tests | `make test`, CI GitHub Actions |
