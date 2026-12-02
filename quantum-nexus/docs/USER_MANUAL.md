# Manuel utilisateur — QUANTUM NEXUS

Interface en français ou en anglais (bouton **FR/EN** en haut à droite), thème sombre ou clair
(icône soleil/lune). Navigation : barre latérale ou **Alt+1 … Alt+8**. Le sélecteur **Projet** en haut
définit le projet courant : simulations sauvegardées, fichiers, exécutions et rapports s'y rattachent.

## 1. Tableau de bord (Alt+1)
Indicateurs réels de votre base : projets, simulations (et part validée), exécutions, articles,
rapports, tâches. Activité des 30 derniers jours, échéances (en retard surlignées), dernières
simulations (clic → résultat rechargé). Tant que la base est vide, une liste « Premiers pas » guide
le parcours : créer un projet → lancer Ising → coder → rédiger un rapport.

## 2. Projets (Alt+2)
- **Créer** : nom, description, objectifs (Markdown), statut, étiquettes, couleur.
- Onglets du projet : *Vue d'ensemble* (objectifs, avancement), *Tâches* (tâches, objectifs, jalons,
  événements ; priorité, échéance, statut), *Calendrier* (vue mensuelle des échéances), *Notes*
  (Markdown + LaTeX), *Simulations* (historique ; sélectionner plusieurs runs → **Comparer** :
  paramètres et résultats côte à côte), *Fichiers* (ouvrir dans l'IDE), *Versions* (restaurer une
  version antérieure d'un fichier), *Sauvegarde* (export ZIP du projet, import, sauvegarde complète).

## 3. Simulations (Alt+3)
Catalogue de **30 moteurs** classés par domaine (quantique, statistique, classique, ingénierie).

Plan de travail d'une simulation :
1. **Paramètres** (à gauche) : curseurs et champs numériques avec unités et bornes ; la **graine**
   rend les modèles stochastiques reproductibles (bouton dé pour en tirer une nouvelle).
2. **Exécuter** (Ctrl+Entrée). Cochez *Sauvegarder dans le projet* pour conserver le résultat.
3. Onglets : **Résultats** (grandeurs ± incertitudes, graphiques interactifs, visualisations 2D/3D,
   animation, tableaux, estimation d'erreur numérique), **Validation** (chaque contrôle : valeur,
   référence exacte, écart, tolérance, ✔/✘), **Théorie** (équations, hypothèses, explication,
   références), **Historique** (runs sauvegardés, comparaison), **Export** (CSV, JSON ; PNG via
   l'icône appareil photo de chaque graphique).
4. **Mode temps réel** (Ising 2D) : les spins évoluent en direct ; déplacez le curseur de
   température au-dessus/au-dessous de $T_c \approx 2{,}269$ et observez la (dés)aimantation.

Un bandeau signale les **modèles pédagogiques** : ils illustrent la physique, ils ne remplacent pas
un code de production certifié.

### Parcours conseillé : la transition de phase d'Ising
1. `ising-2d`, mode *single*, L = 32, T = 1,5 → |m| ≈ 0,99 ; T = 3,5 → |m| ≈ 0.
2. Mode *scan* de 1,5 à 3,5 : la capacité thermique présente un pic près de $T_c$ ; les courbes
   pointillées sont les solutions exactes d'Onsager. L'onglet Validation compare le pic à $T_c$.
3. Augmentez L (16 → 64) : le pic s'affine (effet de taille finie).

## 4. Labo 3D (Alt+4)
Visualisations 3D **calculées** par les moteurs : orbitales de l'hydrogène (nuage de points tiré de
$|\psi_{nlm}|^2$), réseaux cristallins (premiers voisins, pics de diffraction), configurations de
spins 3D, champs électriques et magnétiques, trajectoires de N corps, sphère de Bloch. Souris :
rotation (gauche), déplacement (droit), zoom (molette) ; boutons *Recentrer* et *Capture PNG*.

## 5. IDE & notebooks (Alt+5)
- Explorateur de fichiers du projet, éditeur Monaco (coloration Python), **sauvegarde automatique** ;
  **Ctrl+S** crée une version explicite.
- **Ctrl+Entrée** exécute le fichier dans le **bac à sable isolé** (NumPy, SciPy, SymPy, Matplotlib ;
  pas de réseau, pas d'accès à vos fichiers personnels, 20 s et 1 Go par défaut).
- Panneau inférieur : *Console* (sorties, erreurs, durée, statut), *Figures* (chaque `plt.show()`
  produit une image), *Historique* (exécutions passées), *Versions*.
- **Expliquer l'erreur** : diagnostic de la trace (ligne fautive, cause probable, correction).
- **Exemples** : bibliothèque de scripts scientifiques validés (Ising, Schrödinger, FFT, pendule,
  CHSH, Crank–Nicolson, SymPy, Bode, Kepler, ajustement).
- **Notebooks** : cellules Markdown et code. *Tout exécuter* / *Exécuter jusqu'ici* rejoue les
  cellules dans l'ordre dans un interpréteur neuf : le notebook est reproductible par construction.

## 6. Assistant (Alt+6)
Deux modes, indiqués en permanence :
- **Mode référence** (par défaut, sans IA) : explique une simulation à partir de sa documentation
  et des résultats calculés, diagnostique une erreur, propose un exemple validé, génère des exercices
  dont les solutions sont calculées, résume un document par extraits littéraux.
- **Mode IA** (Ollama local, API compatible OpenAI ou Anthropic — voir INSTALL) : dialogue libre.

Chaque réponse sépare **Résultats calculés**, **Hypothèses**, **Extraits des documents** et
**Interprétation**, et liste le contexte transmis (simulation, run, code, document).

## 7. Recherche (Alt+7)
- **Rechercher** sur arXiv, Crossref ou OpenAlex (connexion Internet requise). Les résultats sont
  affichés tels que renvoyés par l'API ; en cas d'échec, un message l'indique — jamais de résultat inventé.
- **Bibliothèque** : ajout depuis la recherche, import de PDF (texte et métadonnées extraits ;
  DOI détecté proposé à la **vérification Crossref**), étiquettes, statut de lecture, clé BibTeX,
  export BibTeX (article ou bibliothèque entière). Badge *vérifié* = métadonnées issues d'une base publique.
- **Lecteur** : PDF intégré, annotations (page, citation, commentaire, couleur), notes liées.
- **Comparer** 2 à 8 articles : champs côte à côte et mots-clés partagés (fréquences, sans interprétation).

## 8. Rapports (Alt+8)
Modèles : article, compte rendu de TP, chapitre de mémoire, rapport de stage, vierge. Éditeur
Markdown + LaTeX à gauche, **aperçu en direct** à droite (équations KaTeX, figures interactives).

Directives reliées aux **données sauvegardées** (insérées par la barre d'outils) :

| Directive | Effet |
|---|---|
| `{{figure:run=12:plot=energy\|caption=…\|label=fig-e}}` | figure numérotée issue du run 12 |
| `{{table:run=12:table=levels\|caption=…}}` | tableau numéroté |
| `{{scalars:run=12}}` · `{{params:run=12}}` · `{{validation:run=12}}` | résultats, paramètres, contrôles |
| `{{figure:exec=<fichier>.png\|caption=…}}` | figure produite dans l'IDE |
| `{{ref:fig-e}}` | renvoi « Figure 1 » |
| `[@clé]` | citation de la bibliothèque (bibliographie générée) |

Export **Markdown, HTML, LaTeX (.tex) et PDF**. Une **annexe de reproductibilité** (moteur, version,
paramètres, graine, empreinte des résultats) est ajoutée automatiquement. *Versions* : enregistrer
un instantané commenté, restaurer une version antérieure.

## 9. Réglages
Langue, thème, nom d'auteur, réduction des animations, taille de police de l'éditeur ; informations
système (moteur PDF, isolement réseau du bac à sable, fournisseur IA) ; sauvegarde/restauration
complète ; raccourcis clavier.

## Raccourcis
| Touche | Action |
|---|---|
| Alt+1 … Alt+8 | changer de module |
| Ctrl+Entrée | exécuter (simulation, script) |
| Ctrl+S | instantané versionné du fichier (IDE) |
| ← → sur un onglet | onglet précédent/suivant |
| ← → sur une poignée de panneau | redimensionner |
