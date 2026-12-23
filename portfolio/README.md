# Ismaila Amadou DEH · Portfolio M2

Portfolio bilingue réalisé avec React, TypeScript, Vite et KaTeX. L’anglais est la langue initiale. La bascule française ajoute `?lang=fr` à l’URL. Les polices et les figures sont locales. Le site statique ne requiert ni serveur applicatif ni clé d’API.

## Développement

Depuis le dossier `portfolio/`, avec Node.js 24 et npm, exécuter les commandes suivantes.

```sh
npm ci
npm run dev
```

Le chemin de base relatif de Vite permet de servir le dossier `dist/` à la racine ou sous `/Ismaila/`. Les ancres fonctionnent sans réécriture serveur. Pour ouvrir directement le test CHSH en français, ajouter `?lang=fr#lab-chsh` à l’URL du site.

## Vérification

```sh
npm run check
npm run preview -- --port 4173 --strictPort
```

Dans un autre terminal ouvert dans le même dossier, lancer les vérifications sur la version compilée.

```sh
npm run test:browser
```

- `npm run check` lance les tests Vitest, le contrôle TypeScript et la compilation Vite. Les tests Python des projets restent indépendants.
- Le test navigateur utilise Playwright Core et axe-core. Il attend Chromium à `/usr/bin/chromium`. Les variables `CHROMIUM` et `PORTFOLIO_URL` permettent de changer le binaire et l’URL de base, avec barre oblique finale. Il vérifie cinq largeurs de 320 à 1 440 pixels, la bascule de langue, les liens internes, l’ouverture des fiches, le clavier, les paramètres, la pause, la remise à zéro et les règles WCAG automatisables sur mobile et ordinateur.
- Contrôler aussi le rendu avec zoom, navigation au clavier et lecteur d’écran. Les contrôles automatiques ne certifient pas la conformité WCAG. Les animations respectent `prefers-reduced-motion`. Les expériences démarrent sur action explicite.
- Pour mesurer Lighthouse, tester l’accueil sur le serveur de prévisualisation, puis sur l’hébergement définitif. Utiliser les profils mobile et ordinateur. Les quatre scores visés dépassent 90. Le réseau, le navigateur et la machine influencent les mesures.

## Contenu

- `src/ui.tsx` et `src/profile.tsx` portent la présentation, la recherche, le parcours, les compétences et le contact. `src/locales.ts` regroupe la navigation et les URL des profils.
- `src/projects.tsx` présente quatre sources publiques avec des démonstrations pédagogiques. La figure d’accueil représente la fonction de Wigner de l’état chat pair de paramètre réel α = 2 dans la convention [x,p] = i. La coupe à x = 0 est analytique. Le modèle de thermométrie compare les bandes latérales d’un mode thermique en excitation faible. La trajectoire du pendule est un exemple simulé.
- [TODO.md](TODO.md) recense les informations encore à confirmer. Les projets sans preuve suffisante et les témoignages personnels non confirmés restent hors du contenu servi.
- Les PDF français et anglais se trouvent dans `public/`. Le CV, l’illustration Open Graph et la trajectoire sont versionnés pour que la compilation courante ne dépende que de Node.js.

### Régénération des fichiers

Une installation Python avec NumPy, ReportLab, FontTools et Brotli permet de récréer les PDF et les données du pendule. Depuis `portfolio/`, après `npm ci`, les commandes suivantes lisent les polices locales et le modèle Python du dépôt parent.

```sh
python scripts/cv.py
python scripts/pendulum.py
```

Contrôler la pagination, les liens et l’absence de données privées avant de remplacer les PDF. Pour recréer l’image Open Graph 1 200 × 630, démarrer la prévisualisation locale décrite ci-dessus, lancer `node scripts/social.mjs`, puis refaire le build.

## Quantum Lab

Les calculs sont isolés dans `src/lab/physics.ts`. Les expériences et KaTeX sont chargés à l’approche du laboratoire. Les valeurs sont des prédictions ou simulations, sans résultats expérimentaux attribués à l’auteur.

| Ancre | Modèle et unités | Vérifications |
| --- | --- | --- |
| `#lab-ising` | Ising ferromagnétique classique, grille 48 × 48 périodique, champ nul, température kBT/J. Metropolis à sites aléatoires avec remise. Une graine reproductible et 40 balayages initiaux à 2,25 fixent l’image de départ. | Énergie par spin −2J pour les spins alignés, coût 8J pour un retournement isolé, variation locale contre recalcul global. Le compteur mesure les balayages, sans garantie d’équilibre. |
| `#lab-wave` | Paquet gaussien libre 1D d’incertitude minimale, ℏ = m = σ₀ = 1. | Normalisation sur un grand domaine, centre k₀t, variance 1 + t²/4. |
| `#lab-slits` | Deux fentes identiques en régime de Fraunhofer. Conversion de la longueur d’onde en μm. | Maximum central, symétrie et zéros d’interférence et de diffraction. |
| `#lab-bloch` | État pur à deux niveaux en projection orthographique. Saisie en degrés. | Norme unitaire, pôles, équateur et probabilités de Born. |
| `#lab-chsh` | Singulet de spin, directions coplanaires. Convention du [modèle Python](../projets/08-inegalites-bell-chsh/src/chsh.py). | Corrélation −cos(a−b), énumération des 16 réponses locales déterministes, S = −2√2 pour 0°, 90°, 45°, 135°. Ce module ne simule pas le modèle fermionique de Freund. |

## Publication manuelle sur GitHub Pages

Le workflow [Portfolio M2](../.github/workflows/portfolio.yml) vérifie les pull requests touchant le site. Aucun push ni aucune pull request ne déclenche la publication. Seule l’action manuelle `workflow_dispatch` publie `portfolio/dist/`. Le dossier historique `docs/` et les sources scientifiques restent intacts.

Après accord de publication, intégrer le workflow sur la branche par défaut, puis sélectionner **Settings → Pages → Source → GitHub Actions**. Dans **Actions → Portfolio M2 → Run workflow**, choisir la révision validée. Ce lancement déclenche la mise en ligne après réussite des vérifications. Vérifier ensuite les liens des deux PDF et les cinq expériences.

L’adresse canonique et les balises Open Graph supposent `https://ismailadeh.github.io/Ismaila/`. Si la destination change, mettre à jour `index.html`. Le fichier robots.txt d’un site de projet ne contrôle pas les règles à la racine de l’ensemble du domaine GitHub Pages.
