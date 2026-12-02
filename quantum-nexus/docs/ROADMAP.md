# Feuille de route

## Court terme (0.2)
- **Sandbox noyau** : profil seccomp-bpf + Landlock (Linux ≥ 5.13) en plus du hook d'audit ; exécution
  dans un conteneur éphémère optionnelle (`QN_SANDBOX_BACKEND=docker`).
- **Workers de calcul** : file de tâches (processus séparés) pour les simulations longues, barre de
  progression via WebSocket, annulation.
- **Ising** : algorithme de Wolff (clusters) pour réduire le ralentissement critique ; analyse de taille
  finie automatique (croisement des cumulants de Binder, exposants critiques).
- **Rapports** : éditeur WYSIWYG optionnel, styles CSL multiples, gabarits de laboratoires.

## Moyen terme (0.3–0.5)
- Moteurs optionnels **QuTiP / Qiskit** derrière le même contrat (`Simulation`), détection automatique.
- **Éléments finis 2D** (Poisson, chaleur, élasticité linéaire) avec maillage et estimation d'erreur a posteriori.
- **Analyse de données expérimentales** : import CSV/HDF5, ajustements avec incertitudes (bootstrap,
  MCMC), propagation d'incertitudes, unités vérifiées (pint).
- **Assistant** : outils (exécuter une simulation, lire un résultat) appelables par le modèle, RAG sur la
  bibliothèque de PDF avec citations de passages.
- **Notebooks** : export/import `.ipynb`, cellules avec widgets de paramètres.

## Long terme
- Calcul GPU (CuPy/JAX) pour Monte-Carlo et EDP ; parallélisme multi-cœurs.
- Collaboration (partage chiffré de projets, commentaires) avec authentification.
- Application de bureau (Tauri) embarquant le serveur Python.
- Catalogue de moteurs communautaires (paquets Python déclarant des `Simulation`).
