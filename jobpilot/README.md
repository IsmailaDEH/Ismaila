# JobPilot : candidatures automatisées (offres → CV ATS + lettre en LaTeX → envoi validé)

Site local qui :
1. **cherche des offres** (Remotive, Arbeitnow, Adzuna, France Travail) ou en prend une collée à la main (ABG, EURAXESS, sites de labos, LinkedIn…) ;
2. **mesure la pertinence** de chaque offre pour ton profil et l'**analyse ATS** (mots-clés présents / à faire remonter / absents du profil) ;
3. **adapte le CV et la lettre** avec Claude (ou sans IA), à partir d'un profil maître unique : l'IA réordonne et reformule, **elle n'invente rien** (garde-fou dans le prompt et dans le code) ;
4. **compile en PDF via LaTeX** un CV une colonne, une page, au texte extractible par les ATS, et une lettre ;
5. **envoie par email** (SMTP) **après ta validation**, ou te renvoie vers le portail quand l'offre n'a pas d'adresse ;
6. **suit tes candidatures** : tableau de bord, statuts (envoyée, entretien, refus…), notes, **relance proposée après 10 jours** sans réponse.

### Les onglets
| Onglet | Ce qu'on y fait |
|---|---|
| Tableau de bord | chiffres clés, liste « à faire » (candidatures à valider, à déposer, relances dues) |
| Trouver des offres | recherche automatique, autopilote, ou offre collée à la main |
| Offres | filtre, **analyse ATS avant génération** (mots-clés couverts / absents de ton profil), génération, suppression |
| Candidatures | **modifier le CV, la lettre et l'email** (accroche, compétences, projets réordonnables, paragraphes, compteur de mots) puis régénérer les PDF ; envoi ; relance ; statut ; notes |
| Profil | modifier ton profil maître (YAML validé, sauvegarde `.bak`, pertinence des offres recalculée) |

## Installation et lancement

> **Important** : JobPilot est sur la branche `claude/funny-fermi-sqg1sd`, pas encore sur `main`.
> Télécharger le ZIP de `main` ne contient pas le dossier `jobpilot`.

**1. Récupérer le code**
```bash
git clone https://github.com/IsmailaDEH/Ismaila.git
cd Ismaila
git checkout claude/funny-fermi-sqg1sd
cd jobpilot
```
(Sans git : sur GitHub, choisis la branche `claude/funny-fermi-sqg1sd` dans le menu des branches, puis *Code → Download ZIP*.)

**2. Installer Python 3.10+ et les dépendances** (dans un environnement virtuel)
```bash
python -m venv .venv
# Windows :   .venv\Scripts\activate
# macOS/Linux : source .venv/bin/activate
pip install -r requirements.txt
```

**3. Installer LaTeX** (pour les PDF)
- Windows : [MiKTeX](https://miktex.org/download) (accepter l'installation automatique des paquets manquants)
- macOS : `brew install --cask mactex-no-gui` (ou MacTeX)
- Linux : `sudo apt install texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended texlive-lang-french lmodern`

**4. Lancer**
```bash
python app.py
```
Le navigateur s'ouvre sur http://127.0.0.1:8000. Le script prévient si LaTeX manque.

### Dépannage
| Symptôme | Cause / solution |
|---|---|
| `Internal Server Error` sur chaque page, `get_logger() takes 1 positional argument` | `opentelemetry-api` 1.46 incompatible : `pip install -r requirements.txt` (versions fixées) |
| `No module named ...` | l'environnement virtuel n'est pas activé, ou `pip install -r requirements.txt` non fait |
| `No such file or directory: jobpilot` | tu es sur `main` : `git checkout claude/funny-fermi-sqg1sd` |
| `Échec LaTeX` / `pdflatex introuvable` | installer LaTeX (étape 3) puis rouvrir le terminal |
| `address already in use` | un autre programme utilise le port 8000 : `JOBPILOT_PORT=8001 python app.py` |
| `python` introuvable (Windows) | utiliser `py app.py`, ou installer Python depuis python.org en cochant « Add to PATH » |

## Configuration (variables d'environnement, rien de privé dans le dépôt)

| Variable | Rôle |
|---|---|
| `JOBPILOT_EMAIL`, `JOBPILOT_PHONE` | tes coordonnées, ajoutées au CV, à la lettre et à l'expéditeur |
| `ANTHROPIC_API_KEY` (ou `ant auth login`) | adaptation par Claude (`claude-opus-5-5` par défaut, `JOBPILOT_MODEL` pour changer). Sans clé : mode « copier le prompt dans claude.ai » ou mode sans IA |
| `SMTP_USER`, `SMTP_PASSWORD` | envoi d'emails ; pour Gmail, un [mot de passe d'application](https://myaccount.google.com/apppasswords) (`SMTP_HOST`/`SMTP_PORT` sinon) |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | offres en France (clé gratuite, developer.adzuna.com) |
| `FT_CLIENT_ID`, `FT_CLIENT_SECRET` | API officielle France Travail (francetravail.io) |
| `JOBPILOT_MAX_PAR_JOUR` | plafond d'envois quotidiens (défaut 10) |
| `JOBPILOT_AUTO_SEND=1` | autorise l'envoi automatique par l'autopilote (désactivé par défaut) |
| `JOBPILOT_RELANCE_JOURS` | délai avant de proposer une relance (défaut 10) |
| `JOBPILOT_PASSWORD` | protège tout le site par un mot de passe (**obligatoire** pour le mettre en ligne) |
| `JOBPILOT_HOST`, `JOBPILOT_PORT` (ou `PORT`) | adresse d'écoute ; hors `127.0.0.1`, le site refuse de démarrer sans mot de passe |
| `JOBPILOT_DB`, `JOBPILOT_SORTIES` | emplacement de la base et des PDF (à mettre sur un disque persistant en ligne) |

## Mettre le site en ligne (lien public)

Le `Dockerfile` contient tout (Python, LaTeX). Sur un hébergeur qui accepte Docker (Render, Railway, Fly.io…) :
1. crée un service web à partir de ce dépôt, dossier `jobpilot/`, branche `claude/funny-fermi-sqg1sd` ;
2. définis les variables `JOBPILOT_PASSWORD` (obligatoire), `JOBPILOT_EMAIL`, `SMTP_USER`, `SMTP_PASSWORD`, éventuellement `ANTHROPIC_API_KEY` — **dans l'interface de l'hébergeur, jamais dans le dépôt** ;
3. monte un **disque persistant sur `/data`** (base et PDF) : sans lui, tout est effacé à chaque redémarrage ;
4. ouvre le lien donné par l'hébergeur ; le navigateur demande le mot de passe (identifiant : n'importe lequel).

En local, sans Docker : `python app.py` suffit (voir plus haut).

## Sécurité des envois
- Par défaut **rien ne part sans un clic « Valider et envoyer »** et une confirmation.
- L'autopilote prépare les candidatures ; il n'envoie que si `envoi_auto` est demandé **et** `JOBPILOT_AUTO_SEND=1` est défini (double verrou), dans la limite du plafond quotidien, et jamais deux fois la même candidature.
- Copie cachée de chaque envoi à toi-même (`JOBPILOT_BCC_SELF=1` par défaut).

## Fichiers
- `data/profile.yaml` : **profil maître**, seule source de vérité (tiré de ton portfolio). Champs `*_en` pour les CV en anglais.
- `jobpilot/tailor.py` : prompt système d'adaptation + sortie structurée (Pydantic) ; `jobpilot/ats.py` : analyse ATS ; `jobpilot/render.py` + `templates/` : LaTeX → PDF ; `jobpilot/pipeline.py` : orchestration ; `jobpilot/mailer.py` : SMTP.
- `PROMPT.md` : le même processus sous forme d'un prompt à coller dans Claude.
- `executions/2026-12-04/` : première exécution réelle (2 offres Alice & Bob), avec les adaptations et les PDF.

## Tests
```bash
python -m pytest -q tests
```
