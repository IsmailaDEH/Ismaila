# Guide d'installation

QUANTUM NEXUS fonctionne entièrement en local. Deux options : **installation native** (recommandée pour
développer) ou **Docker Compose** (recommandée pour un usage isolé, avec LaTeX inclus).

## Option A — installation native

### Prérequis
| Outil | Version | Rôle |
|---|---|---|
| Python | 3.11 – 3.13 | serveur, moteurs de calcul, bac à sable |
| Node.js | ≥ 20 (testé 22) | compilation du frontend |
| pandoc | ≥ 2.19 (testé 3.1) | export des rapports HTML / LaTeX / PDF |
| *optionnel* TeX Live / MiKTeX / tectonic | — | PDF typographié par LaTeX |
| *optionnel* Chromium / Chrome | — | PDF sans LaTeX (HTML + MathML) |
| *optionnel* Ollama | — | assistant IA local et gratuit |

### Étapes
```bash
git clone <votre-dépôt> && cd <dépôt>/quantum-nexus
python3 -m venv .venv && source .venv/bin/activate     # Windows : .venv\Scripts\activate
make install          # = pip install -r backend/requirements-dev.txt && (cd frontend && npm ci)
make serve            # compile le frontend puis sert l'application sur http://127.0.0.1:8000
```

Sans `make` (Windows) :
```bash
pip install -r backend/requirements-dev.txt
cd frontend && npm ci && npm run build && cd ..
cd backend && python -m app
```

Mode développement (rechargement à chaud, frontend sur :5173 qui relaie `/api` vers :8000) :
```bash
make dev
```

### Données
Tout est stocké dans `~/.quantum-nexus/` (base SQLite `quantum_nexus.db`, PDF, figures, rapports).
Changer d'emplacement : `QN_DATA_DIR=/chemin`. Sauvegarde complète : *Réglages › Sauvegarde* ou
`GET /api/backup` (archive ZIP), restauration additive via *Réglages › Restaurer*.

## Option B — Docker Compose
```bash
cd quantum-nexus
docker compose up --build       # http://127.0.0.1:8000
```
L'image inclut pandoc et TeX Live (PDF LaTeX natif). Le conteneur tourne sans privilèges
(`cap_drop: ALL`, système de fichiers en lecture seule, utilisateur non root) ; les données sont dans
le volume `qn-data`.

## Assistant IA (facultatif)
Sans configuration, l'assistant fonctionne en **mode référence** (déterministe). Pour un dialogue libre :

```bash
# Ollama (local, gratuit)
ollama pull llama3.1
export QN_LLM_PROVIDER=ollama QN_LLM_MODEL=llama3.1
```
Autres fournisseurs : `QN_LLM_PROVIDER=openai` (toute API compatible, `QN_OPENAI_BASE_URL`,
`QN_OPENAI_API_KEY`) ou `QN_LLM_PROVIDER=anthropic` (`QN_ANTHROPIC_API_KEY`). Copier
`backend/qn.env.example` en `backend/qn.env` (non versionné) pour conserver ces réglages.

## Vérifier l'installation
```bash
make test        # pytest (moteurs, API, sécurité) + typage TypeScript + vitest
make e2e         # scénarios complets dans un navigateur (Playwright)
cd backend && python scripts/validation_report.py   # régénère docs/VALIDATION_REPORT.md
```
`GET http://127.0.0.1:8000/api/health` indique les capacités détectées (moteur PDF, isolement réseau du
bac à sable, fournisseur IA). La documentation interactive de l'API est sur `/docs`.

## Dépannage
| Symptôme | Cause probable | Solution |
|---|---|---|
| « Le serveur local ne répond pas » | backend arrêté | `make serve` ou `make back` |
| Export PDF → erreur 503 | ni LaTeX ni Chromium | installer TeX Live/tectonic ou Chrome, ou utiliser l'export HTML |
| `network_isolated: false` | espaces de noms utilisateur désactivés (ex. AppArmor Ubuntu 24) | le hook d'audit bloque déjà le réseau ; pour une isolation noyau, utiliser Docker |
| Recherche → « source injoignable » | hors ligne / pare-feu | vérifier l'accès à export.arxiv.org, api.crossref.org, api.openalex.org |
