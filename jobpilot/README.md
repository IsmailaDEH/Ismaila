# JobPilot : candidatures automatisées (offres → CV ATS + lettre en LaTeX → envoi validé)

Site local qui :
1. **cherche des offres** (Remotive, Arbeitnow, Adzuna, France Travail) ou en prend une collée à la main (ABG, EURAXESS, sites de labos, LinkedIn…) ;
2. **mesure la pertinence** de chaque offre pour ton profil et l'**analyse ATS** (mots-clés présents / à faire remonter / absents du profil) ;
3. **adapte le CV et la lettre** avec Claude (ou sans IA), à partir d'un profil maître unique : l'IA réordonne et reformule, **elle n'invente rien** (garde-fou dans le prompt et dans le code) ;
4. **compile en PDF via LaTeX** un CV une colonne, une page, au texte extractible par les ATS, et une lettre ;
5. **envoie par email** (SMTP) **après ta validation**, ou te renvoie vers le portail quand l'offre n'a pas d'adresse ; suivi de toutes les candidatures.

## Installation

```bash
cd jobpilot
pip install -r requirements.txt
sudo apt install texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended texlive-lang-french lmodern
uvicorn app:app --reload        # puis http://127.0.0.1:8000
```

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
