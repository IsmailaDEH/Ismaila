# Rapport de sécurité — QUANTUM NEXUS 0.1

## Modèle de menace
Application **locale mono-utilisateur**. Les risques principaux sont :
1. du **code Python non fiable** exécuté dans l'IDE (exemple copié d'Internet, code généré par une IA) ;
2. des **fichiers importés** (PDF, archives de projet) malformés ou malveillants ;
3. des **entrées utilisateur** (paramètres, expressions mathématiques, chemins) ;
4. la **fuite de secrets** (clés d'API de l'assistant) ou de fichiers personnels ;
5. l'**exposition réseau** accidentelle du serveur.

Hors périmètre : multi-utilisateur, authentification (aucune — d'où l'écoute sur 127.0.0.1).

## Mesures

### Exécution du code utilisateur (`backend/app/sandbox/`)
| couche | effet | vérifié par |
|---|---|---|
| sous-processus `python -I`, environnement vidé (`PATH`, `HOME`=répertoire temporaire) | aucune variable secrète transmise | `test_environment_is_scrubbed` |
| `RLIMIT_CPU`, délai mural + `killpg` | boucles infinies interrompues | `test_timeout` |
| `RLIMIT_AS` | mémoire bornée (1 Go par défaut) | `test_memory_limit` |
| `RLIMIT_FSIZE`, `RLIMIT_NOFILE`, `RLIMIT_CORE=0` | disque, descripteurs, pas de core dump | — |
| `unshare --user --map-root-user --net` (si autorisé) | aucune interface réseau | `/api/sandbox/info` |
| hook d'audit PEP 578 | bloque `socket`, `urllib`, `subprocess`, `os.system/exec/fork/kill`, `ctypes` (dlopen, appels), lecture hors bibliothèques Python, écriture/suppression hors répertoire de travail, listage de répertoires personnels | `test_forbidden_operations_are_blocked` (11 cas) |
| répertoire de travail temporaire détruit après exécution | pas de persistance cachée | — |
| sorties tronquées (200 ko), ≤ 50 figures de ≤ 20 Mo | pas d'épuisement mémoire du serveur | — |
| traces nettoyées | les cadres internes du lanceur ne sont pas exposés | `test_error_traceback_hides_runner_frames` |

**Limite assumée.** Un hook d'audit n'est pas une frontière de sécurité au sens fort : une
extension C chargée (NumPy, SciPy) peut théoriquement être détournée par du code très ciblé.
Pour exécuter du code réellement hostile, utiliser le conteneur (`docker compose up`) qui ajoute :
système de fichiers en lecture seule, `cap_drop: ALL`, `no-new-privileges`, utilisateur non root,
limites mémoire/PIDs, port publié uniquement sur 127.0.0.1.

### Expressions mathématiques (potentiels personnalisés, etc.)
Jamais d'`eval` : analyse par l'AST Python avec **liste blanche** de nœuds (arithmétique,
comparaisons), de variables et de fonctions NumPy ; profondeur, longueur et exposants bornés
(`app/sim/safe_expr.py`, `test_safe_expression_rejects_code`). Le mini-langage des circuits
quantiques est analysé par un parseur dédié, sans `eval`.

### Entrées et fichiers
- Paramètres de simulation : types et bornes déclarés (`Param`), paramètres inconnus refusés (422).
- Pydantic sur toutes les routes : longueurs maximales, motifs (`status`, `colour`, DOI…).
- Chemins de fichiers de projet : pas de `..`, pas de chemin absolu (`test_project_crud_files_versions`).
- Figures servies uniquement si le nom correspond à `[0-9a-f]{32}.png`.
- PDF : signature `%PDF` exigée, taille ≤ 50 Mo, stockage sous un nom = SHA-256 du contenu.
- Archives ZIP : seul `project.json`/`backup.json` est lu (pas d'extraction sur disque → pas de
  « zip slip »), taille bornée ; restauration **additive** (ne supprime jamais de données).
- Routes `/api/*` inconnues → 404 (pas de repli sur la page web) ; fichiers statiques confinés à `dist/`.

### Secrets et confidentialité
- Aucun secret dans le code ; clés d'IA uniquement par variables d'environnement
  (`backend/qn.env`, ignoré par Git ; modèle : `qn.env.example`). Elles ne sont jamais renvoyées
  au client ni modifiables via l'API (`/api/settings` n'accepte qu'une liste blanche de clés).
- Les données restent dans `~/.quantum-nexus` (ou `QN_DATA_DIR`). Aucune télémétrie.
- Appels réseau sortants uniquement vers : arXiv, Crossref, OpenAlex (à la demande de l'utilisateur),
  et le fournisseur d'IA explicitement configuré. `QN_RESEARCH_OFFLINE=1` coupe la recherche.
- L'adresse de contact « polite pool » Crossref/OpenAlex n'est envoyée que si `QN_CONTACT_MAILTO` est défini.

### Serveur HTTP
- Écoute par défaut sur `127.0.0.1` ; le lanceur avertit si un autre hôte est demandé.
- CORS limité aux origines du serveur de développement local.
- En-têtes `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: SAMEORIGIN`.
- Rendu Markdown côté client sans HTML brut (react-markdown, pas de `rehype-raw`).
- Concurrence de calcul bornée (2 simulations simultanées), délai de 120 s par simulation.

## Points à surveiller (feuille de route sécurité)
- Authentification optionnelle si l'application est un jour partagée sur un réseau.
- Sandbox de niveau noyau (seccomp/landlock) sous Linux en complément du hook d'audit.
- Analyse antivirus optionnelle des PDF importés.
