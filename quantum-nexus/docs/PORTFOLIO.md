# QUANTUM NEXUS — présentation de projet

**Un laboratoire scientifique numérique local : simuler, valider, coder, documenter, reproduire.**

![Labo 3D : orbitale 3d₀ de l'hydrogène échantillonnée à partir de |ψ|²](screenshots/06-lab3d.png)

## Le problème
Un travail de physique numérique se disperse d'ordinaire entre des notebooks, des scripts de tracé, un
gestionnaire de références et un éditeur LaTeX. On perd alors la trace des paramètres qui ont produit
une figure. QUANTUM NEXUS réunit ces outils dans une application locale où **chaque résultat garde sa
provenance** (moteur, version, paramètres, graine) jusque dans le rapport final.

## Ce que j'ai construit
- **30 moteurs de simulation**. Ils couvrent la mécanique quantique (Schrödinger stationnaire et
  dépendant du temps, effet tunnel, Bloch, états de Bell, Lindblad, circuits quantiques, hydrogène),
  la physique statistique (Ising 1D/2D/3D, Monte-Carlo cinétique), la physique classique (chaos, N corps,
  ondes, chaleur, diffraction, électro- et magnétostatique) et l'ingénierie (RLC/Bode, Fourier, PID,
  transferts thermiques, décroissance radioactive, diffusion neutronique pédagogique).
- **Validation à chaque calcul** : chaque moteur se compare à une solution exacte ou à une loi de
  conservation, soit 79 contrôles automatiques.
- **Ising en temps réel** par WebSocket : la température se règle pendant que les spins évoluent.
- **IDE Python isolé** : Monaco, notebooks reproductibles, bac à sable (rlimits, espace de noms réseau,
  hook d'audit PEP 578).
- **Labo 3D** en Three.js, alimenté par les résultats réels des moteurs.
- **Rapports** Markdown/LaTeX dont les figures sont liées aux données sauvegardées. Export
  HTML/TeX/PDF, avec une annexe de reproductibilité générée automatiquement.
- **Recherche bibliographique** (arXiv, Crossref, OpenAlex) : PDF, annotations, BibTeX. Aucune
  référence inventée.
- **Assistant** : il fonctionne sans IA et peut se brancher sur Ollama en local. Il sépare
  systématiquement les résultats calculés de ses interprétations.

## Résultats scientifiques marquants
| Vérification | Résultat |
|---|---|
| Metropolis vs énumération exacte des 2¹⁶ états (Ising 4×4) | accord à 5σ, trois températures |
| Énergie d'Ising 2D vs Onsager (L = 32) | écart < 10⁻³ J loin de T_c |
| Pic de capacité thermique (scan, L = 32) | 2,3 ± 0,13 pour T_c = 2,269 |
| Schrödinger par différences finies | ordre de convergence mesuré 2,00 ; ħω(n+½) à 10⁻⁶ eV |
| Grover, QFT, téléportation | sin²((2k+1)θ), FFT NumPy, fidélité 1 |
| Kepler (Verlet) | moment cinétique conservé à 10⁻¹⁰ |
| Équation de la chaleur (Crank–Nicolson) | ordre 2,00 mesuré |

## Compétences mobilisées
Physique numérique (Monte-Carlo, différences finies, Crank–Nicolson, intégrateurs symplectiques,
équations maîtresses), validation scientifique, architecture logicielle (FastAPI, SQLAlchemy, contrat de
plugins), sécurité applicative (isolation de code non fiable), frontend moderne (React 19, TypeScript,
WebGL, WebSocket), tests à trois niveaux (pytest, vitest, Playwright), documentation et DevOps (Docker, CI).

## Chiffres
30 moteurs · 79 contrôles de validation · 265 tests backend · 18 tests unitaires frontend · 8 scénarios
de bout en bout · 9 modules d'interface · interface bilingue FR/EN · thèmes sombre et clair.
