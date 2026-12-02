# CLAUDE.md — Règles permanentes du projet QUANTUM NEXUS

Ce fichier est lu par chaque session Claude Code. Il prime sur les habitudes par défaut.

## Reprise de session
1. Lire `PROGRESS.md` (état réel), puis `TASKS.md` (prochaine tâche), puis `DECISIONS.md`.
2. Lancer les tests avant toute modification : `make test` (ou voir « Commandes »).
3. À la fin de chaque phase : mettre à jour `MASTER_PLAN.md`, `TASKS.md`, `PROGRESS.md`,
   `ARCHITECTURE.md`, `DECISIONS.md`.

## Commandes
```bash
cd quantum-nexus
make install        # dépendances backend (pip) + frontend (npm)
make dev            # backend :8000 + frontend :5173
make test           # pytest + vitest
make e2e            # Playwright (backend + frontend build servis par FastAPI)
make serve          # application complète servie sur http://localhost:8000
```

## Rigueur scientifique (non négociable)
- Toute simulation déclare : équations (LaTeX), hypothèses, paramètres avec unités et bornes,
  explication, estimation d'erreur numérique quand possible, et des contrôles de validation
  (`validation`) calculés à l'exécution contre une référence analytique ou une loi de conservation.
- Chaque moteur a des tests `backend/tests/test_sim_*.py` comparant à des solutions exactes.
- Graines aléatoires explicites (`seed`) et reproductibles ; la graine est stockée avec le résultat.
- Ne JAMAIS fabriquer de données. Les données de démonstration sont marquées `demo: true`.
- Ne jamais présenter un modèle pédagogique comme un simulateur industriel certifié
  (champ `pedagogical: true` + bandeau dans l'UI).
- Ne jamais inventer de références, DOI ou résultats. Le centre de recherche n'affiche que
  ce que renvoient arXiv / Crossref / OpenAlex ou ce qui est extrait des PDF importés.

## Sécurité
- Aucun secret dans le code : variables d'environnement (`.env`, non versionné ; voir `.env.example`).
- Le code utilisateur ne s'exécute QUE via `app/sandbox` (sous-processus, rlimits, hook d'audit,
  espace de noms réseau si disponible, répertoire temporaire). Ne jamais appeler `exec`/`eval`
  sur du code utilisateur dans le processus serveur.
- Valider toutes les entrées (Pydantic, bornes des paramètres, tailles de fichiers, chemins).
- Le serveur écoute sur 127.0.0.1 par défaut.
- Aucune API payante obligatoire ; l'assistant IA est optionnel.

## Conventions de code
- Backend : Python ≥ 3.11, FastAPI, SQLAlchemy 2 (SQLite par défaut), type hints, `ruff`-compatible.
- Simulations : une classe par modèle dans `app/sim/<domaine>.py`, enregistrée via `@register`.
  Les chaînes visibles sont bilingues via `t(fr, en)`.
- Frontend : React + TypeScript strict, Tailwind v4, composants dans `src/components`,
  pages dans `src/pages`, i18n dans `src/i18n`. Pas de bouton factice : un bouton non câblé
  n'est pas affiché.
- Ne jamais déclarer une fonctionnalité « terminée » sans test qui passe.
