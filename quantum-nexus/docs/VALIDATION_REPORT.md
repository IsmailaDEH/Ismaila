# Rapport de validation scientifique — QUANTUM NEXUS

*Généré automatiquement le 2026-12-02 par `backend/scripts/validation_report.py`.*
Moteur 0.1.0 · Python 3.13.18 · NumPy 2.5.3 · SciPy 1.18.1 · graine 20261202

## Méthode

Chaque moteur déclare des **contrôles de validation calculés à l'exécution** : comparaison à une solution
analytique exacte (Onsager, ħω(n+½), formules de Rabi, Bateman, Kepler, d'Alembert…), à une loi de
conservation (norme, énergie, moment cinétique, trace), ou à une énumération exacte. Ce rapport exécute
**tous les moteurs avec leurs paramètres par défaut** et une graine fixe ; il est donc reproductible.
Les suites `pytest` ajoutent des tests plus exigeants (ordres de convergence, plusieurs régimes, énumération
exacte d'Ising 4×4 sur 65 536 états, reproductibilité des graines, rejet des entrées invalides).

## Synthèse

- **30 moteurs**, **79/79 contrôles réussis** avec les paramètres par défaut.
- Suite de tests automatisés : `(pytest non exécuté : list index out of range)`.

| Moteur | Titre | Contrôles | Statut | Durée |
|---|---|---|---|---|
| `crystal-lattice` | Réseaux cristallins et diffraction X | 3/3 | ✔ | 0.01 s |
| `double-pendulum` | Pendule double (chaos) | 1/1 | ✔ | 0.89 s |
| `electrostatics` | Électrostatique : charges et condensateur | 3/3 | ✔ | 0.01 s |
| `heat-equation` | Équation de la chaleur / diffusion | 2/2 | ✔ | 0.23 s |
| `interference-diffraction` | Interférences et diffraction | 1/1 | ✔ | 0.02 s |
| `magnetostatics` | Magnétostatique : spire et solénoïde (Biot–Savart) | 1/1 | ✔ | 0.01 s |
| `n-body` | Problème à N corps (gravitation) | 4/4 | ✔ | 0.07 s |
| `orbital-mechanics` | Mécanique orbitale (problème de Kepler) | 4/4 | ✔ | 0.12 s |
| `pendulum` | Pendule simple (non linéaire) | 2/2 | ✔ | 0.03 s |
| `wave-equation` | Équation d'onde 1D (corde vibrante) | 2/2 | ✔ | 0.05 s |
| `heat-transfer` | Transferts thermiques : paroi multicouche et refroidissement | 2/2 | ✔ | 0.00 s |
| `neutron-diffusion` | Diffusion neutronique à un groupe (modèle pédagogique) | 2/2 | ✔ | 0.01 s |
| `pid-control` | Asservissement PID | 2/2 | ✔ | 0.04 s |
| `radioactive-decay` | Décroissance radioactive et chaînes de filiation | 4/4 | ✔ | 0.32 s |
| `rlc-circuit` | Circuits RC, RL et RLC série | 3/3 | ✔ | 0.31 s |
| `signal-fourier` | Traitement du signal et transformée de Fourier | 3/3 | ✔ | 0.01 s |
| `bell-states` | Intrication : états de Bell et matrice densité | 6/6 | ✔ | 0.01 s |
| `decoherence-lindblad` | Décohérence d'un qubit (équation de Lindblad) | 5/5 | ✔ | 0.01 s |
| `harmonic-oscillator` | Oscillateur harmonique quantique | 4/4 | ✔ | 0.15 s |
| `hydrogen-orbital` | Orbitales de l'atome d'hydrogène | 3/3 | ✔ | 0.02 s |
| `quantum-circuit` | Circuits et algorithmes quantiques | 3/3 | ✔ | 0.00 s |
| `qubit-bloch` | Qubit et sphère de Bloch : oscillations de Rabi | 3/3 | ✔ | 0.01 s |
| `schrodinger-1d` | Équation de Schrödinger stationnaire 1D | 4/4 | ✔ | 0.02 s |
| `tdse-wavepacket` | Paquet d'ondes : Schrödinger dépendant du temps | 3/3 | ✔ | 0.27 s |
| `tunneling` | Effet tunnel : barrières simple et double | 2/2 | ✔ | 0.07 s |
| `ising-1d` | Modèle d'Ising 1D (Metropolis + solution exacte) | 1/1 | ✔ | 0.82 s |
| `ising-2d` | Modèle d'Ising 2D (Metropolis) | 1/1 | ✔ | 0.27 s |
| `kinetic-monte-carlo` | Monte-Carlo cinétique (BKL / Gillespie) | 1/1 | ✔ | 0.04 s |
| `random-walk-diffusion` | Marche aléatoire et diffusion | 4/4 | ✔ | 0.10 s |
| `spin-configuration-3d` | Configuration de spins 3D (Ising cubique) | 0/0 | — | 0.12 s |

## Physique quantique

### `bell-states` — Intrication : états de Bell et matrice densité

Matrice densité à deux qubits, entropie d'intrication, concurrence, inégalité CHSH, bruit et mesures simulées.

**Hypothèses :** Deux qubits idéaux ; le bruit est un canal dépolarisant global ou un déphasage local sur chaque qubit. ; Mesures projectives idéales ; les tirages utilisent une graine reproductible. ; L'entropie de ρ_A ne mesure l'intrication que pour un état global pur.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Tr ρ = 1 | 1  | 1 (réf.) | 2.220e-16 (abs) | 1.000e-12 | ✔ |
| ρ ≥ 0 (valeur propre min) | 0  | 0 (réf.) | 0 (abs) | 1.000e-12 | ✔ |
| Concurrence vs analytique | 1  | 1 (1 (Bell)) | 5.551e-16 (abs) | 1.000e-09 | ✔ |
| Entropie d'intrication vs analytique | 1 bit | 1 (réf.) | 0 (abs) | 1.000e-09 | ✔ |
| S_CHSH max vs analytique | 2.82843  | 2.82843 (2√(1+sin²2θ)) | 8.882e-16 (abs) | 1.000e-09 | ✔ |
| S échantillonné vs exact (5σ) | -0.007  | 1.110e-16 (Tr(ρ·B_CHSH)) | 0.007 (abs) | 0.112159 | ✔ |

- *Erreur numérique* — Erreur statistique sur S : 0.0224318 (Binomiale, √((1−E²)/N) par corrélateur)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `decoherence-lindblad` — Décohérence d'un qubit (équation de Lindblad)

Relaxation T₁, déphasage T_φ, franges de Ramsey et Rabi amorti ; comparaison aux exponentielles exactes.

**Hypothèses :** Bain markovien à température nulle (pas d'excitation thermique). ; Référentiel tournant : H = (ħ/2)(Δσz + Ωσx), fréquences en MHz, temps en µs. ; |0⟩ = état fondamental (pôle nord), |1⟩ = état excité.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Conservation de la trace | 6.661e-16  | 0 (réf.) | 6.661e-16 (abs) | 1.000e-10 | ✔ |
| Positivité de ρ | 0  | 0 (réf.) | 0 (abs) | 1.000e-10 | ✔ |
| ρ₁₁(t) vs e^{−t/T₁} | 2.220e-16  | 0 (réf.) | 2.220e-16 (abs) | 1.000e-09 | ✔ |
| ρ₀₁(t) vs e^{−iΔt−t/T₂} | 1.021e-15  | 0 (réf.) | 1.021e-15 (abs) | 1.000e-09 | ✔ |
| T₂ ajusté vs 1/(1/2T₁+1/T_φ) | 17.1429 µs | 17.1429 (réf.) | 8.290e-16 (rel) | 1.000e-06 | ✔ |

- *Erreur numérique* — Erreur de propagation (exponentielle exacte) : 6.661e-16 (e^{𝓛δt} calculée par Padé (expm) ; erreur ~ précision machine)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `harmonic-oscillator` — Oscillateur harmonique quantique

États propres de Hermite et évolution d'un état cohérent (mouvement quasi classique).

**Hypothèses :** Électron dans un potentiel parabolique parfait, 1D. ; État cohérent développé sur les n_max premiers états de Fock (troncature contrôlée). ; Fonctions propres évaluées par la récurrence stable de Hermite ; dérivées par différences finies.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Orthonormalité des ψₙ | 4.441e-15  | 0 (réf.) | 4.441e-15 (abs) | 1.000e-08 | ✔ |
| ⟨x⟩(t) vs trajectoire classique | 1.021e-14 nm | 0 (√2 x₀|α|cos(ωt−φ)) | 1.021e-14 (abs) | 8.729e-04 | ✔ |
| Δx·Δp / ħ (état cohérent) | 0.499837  | 0.5 (ħ/2) | 3.269e-04 (rel) | 0.002 | ✔ |
| ⟨H⟩ = ħω(|α|²+½) | 0.449911 eV | 0.45 (ħω(|α|²+½)) | 1.974e-04 (rel) | 0.002 | ✔ |

- *Erreur numérique* — Poids hors troncature de Fock : 3.331e-16 (1 − Σ|cₙ|²)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `hydrogen-orbital` — Orbitales de l'atome d'hydrogène

Nuage de points échantillonné selon |ψ_nlm|² exact (n ≤ 6), densité radiale et énergies.

**Hypothèses :** Atome d'hydrogène non relativiste, noyau infiniment lourd (masse réduite ignorée), sans spin ni structure fine. ; Harmoniques sphériques réelles (orbitales p_x, d_xy, …) ; couleur = signe de ψ. ; Points tirés par CDF inverse en r et par rejet en (θ, φ) : densité exacte à la statistique près.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Normalisation ∫R²r²dr = 1 | 1  | 1 (réf.) | 9.046e-13 (abs) | 1.000e-06 | ✔ |
| ⟨r⟩ numérique vs analytique | 5.55636 Å | 5.55636 ((a₀/2)[3n²−ℓ(ℓ+1)]) | 5.834e-12 (rel) | 1.000e-06 | ✔ |
| ⟨r⟩ échantillonné vs analytique (5σ) | 5.54397 Å | 5.55636 (réf.) | 0.0123887 (abs) | 0.137119 | ✔ |

- *Erreur numérique* — Erreur standard de ⟨r⟩ échantillonné : 0.0274238 (σ_r/√N)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `quantum-circuit` — Circuits et algorithmes quantiques

Simulateur de vecteur d'état (≤ 10 qubits) : Bell, GHZ, téléportation, Deutsch–Jozsa, Grover, QFT, circuit libre.

**Hypothèses :** Portes parfaites, aucun bruit ; mesure projective finale de tous les qubits. ; Téléportation : mesures différées (principe de mesure différée) remplacées par CNOT/CZ contrôlés. ; Qubit 0 = bit de poids fort de l'étiquette |q0 q1 …⟩.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Norme du vecteur d'état | 1  | 1 (réf.) | 2.220e-16 (abs) | 1.000e-12 | ✔ |
| Histogramme vs probabilités exactes | 0.760263 σ | 0 (≤ 6.7σ) | 0.760263 (abs) | 6.66511 | ✔ |
| P(00) = P(11) = ½ | 0.5  | 0.5 (réf.) | 1.110e-16 (abs) | 1.000e-12 | ✔ |

- *Erreur numérique* — Erreur d'arrondi sur la norme : 2.220e-16 (|Σ|a|² − 1|)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `qubit-bloch` — Qubit et sphère de Bloch : oscillations de Rabi

Précession d'un qubit piloté (Ω, Δ) intégrée numériquement et comparée à la formule de Rabi.

**Hypothèses :** Qubit isolé (pas de décohérence), référentiel tournant, approximation de l'onde tournante. ; Fréquences données en MHz (Ω/2π, Δ/2π), temps en µs.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| P₁(t) numérique vs exp(−iHt) | 2.163e-10  | 0 (réf.) | 2.163e-10 (abs) | 1.000e-07 | ✔ |
| |r| = 1 (état pur) | 3.698e-10  | 0 (réf.) | 3.698e-10 (abs) | 1.000e-07 | ✔ |
| Formule de Rabi | 2.163e-10  | 0 (Ω²/Ω'² sin²(Ω't/2)) | 2.163e-10 (abs) | 1.000e-07 | ✔ |

- *Erreur numérique* — Erreur max d'intégration RK : 2.163e-10 (vs exponentielle matricielle)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `schrodinger-1d` — Équation de Schrödinger stationnaire 1D

États propres et niveaux d'énergie d'un électron dans un potentiel 1D (puits, oscillateur, barrière, potentiel libre).

**Hypothèses :** Particule : électron (m = mₑ), non relativiste, sans spin. ; Domaine [−L/2, L/2] avec ψ = 0 aux bords (murs infinis). ; Différences finies centrées d'ordre 2 ; erreur sur E en O(Δx²). ; Pour un puits fini/oscillateur, le domaine doit être grand devant l'extension des états liés.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| E0 vs solution exacte | 0.0499999 eV | 0.05 (ħω(n+½)) | 1.024e-07 (abs) | 5.121e-07 | ✔ |
| E1 vs solution exacte | 0.149999 eV | 0.15 (ħω(n+½)) | 5.121e-07 (abs) | 2.561e-06 | ✔ |
| E2 vs solution exacte | 0.249999 eV | 0.25 (ħω(n+½)) | 1.332e-06 (abs) | 6.658e-06 | ✔ |
| Orthonormalité ⟨ψm|ψn⟩ = δmn | 7.772e-16  | 0 (réf.) | 7.772e-16 (abs) | 1.000e-08 | ✔ |

- *Erreur numérique* — Erreur de discrétisation max sur E (Richardson) : 6.248e-06 (Comparaison N / N/2, schéma O(Δx²))

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `tdse-wavepacket` — Paquet d'ondes : Schrödinger dépendant du temps

Évolution d'un paquet gaussien (Crank–Nicolson) : barrière, marche, particule libre, oscillateur.

**Hypothèses :** Électron non relativiste, 1D, sans spin ; domaine [−L/2, L/2] à murs infinis. ; Crank–Nicolson : unitaire (norme conservée exactement), erreur O(Δt²) sur la phase, O(Δx²) en espace. ; La durée est choisie pour que le paquet interagisse avec le potentiel sans atteindre les bords.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Conservation de la norme | 1  | 1 (CN unitaire / unitary CN) | 1.665e-14 (abs) | 1.000e-08 | ✔ |
| Conservation de l'énergie | 0.399502 eV | 0.399502 (⟨H⟩(0)) | 1.681e-14 (rel) | 1.000e-06 | ✔ |
| Transmission vs T(E) moyenné sur k | 0.0994778  | 0.100585 (∫|φ(k)|² T(E_k) dk) | 0.00110753 (abs) | 0.01 | ✔ |

- *Erreur numérique* — Dérive max de la norme : 1.665e-14 (max |N(t)−N(0)|)

- *Erreur numérique* — Erreur de phase par pas (ωΔt)³/12 : 1.800e-05 (Développement de l'approximant de Cayley)

- *Erreur numérique* — Dispersion numérique relative (k₀Δx)²/6 : 0.00437229 (Relation de dispersion du laplacien à 3 points)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `tunneling` — Effet tunnel : barrières simple et double

Transmission T(E) par matrices de transfert ; résonances de la double barrière.

**Hypothèses :** Potentiel constant par morceaux, électron non relativiste, ondes planes stationnaires. ; Masse effective = masse de l'électron libre (pas de modèle de bande).

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Conservation du courant max|T+R−1| | 4.598e-09  | 0 (réf.) | 4.598e-09 (abs) | 1.000e-07 | ✔ |
| T = 1 à la résonance (structure symétrique) | 1  | 1 (réf.) | 8.611e-11 (abs) | 1.000e-04 | ✔ |

- *Erreur numérique* — Résolution en énergie : 3.000e-04 (Pas de la grille en E)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

## Physique statistique

### `ising-1d` — Modèle d'Ising 1D (Metropolis + solution exacte)

Chaîne de spins : Monte-Carlo comparé à la matrice de transfert exacte ; pas de transition à T>0.

**Hypothèses :** Chaîne périodique de N spins, k_B=1. ; Metropolis à spin unique, balayage séquentiel aléatoire.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Énergie MC vs matrice de transfert | -0.761288 J | -0.761594 (Transfer matrix) | 3.062e-04 (abs) | 0.0104558 | ✔ |

- *Erreur numérique* — Erreur statistique (blocs) : 0.00209116 (20 blocs)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `ising-2d` — Modèle d'Ising 2D (Metropolis)

Réseau carré ferromagnétique : transition de phase, aimantation, capacité thermique, susceptibilité.

**Hypothèses :** Réseau carré L×L, conditions aux limites périodiques. ; Unités réduites : k_B = 1, énergies en unités de J, températures en J/k_B. ; Mise à jour Metropolis en damier (deux sous-réseaux indépendants). ; Effets de taille finie : la transition est arrondie et décalée pour L fini.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Énergie vs Onsager | -1.74607 J | -1.74556 (Onsager 1944) | 5.096e-04 (abs) | 0.0174556 | ✔ |

- *Erreur numérique* — Erreur statistique sur e (blocs) : 0.00194402 (Méthode des blocs, 20 blocs)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `kinetic-monte-carlo` — Monte-Carlo cinétique (BKL / Gillespie)

Diffusion d'adatomes sur réseau carré avec taux d'Arrhenius, et réaction stochastique A ⇌ B (algorithme de Gillespie).

**Hypothèses :** Adatomes indépendants (pas d'interaction ni de nucléation) sur un réseau carré infini. ; Taux de saut thermiquement activés (loi d'Arrhenius), préfacteur ν₀ constant. ; Réaction : molécules indépendantes, cinétique du premier ordre, système bien mélangé.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| D mesuré vs a²Γ | 2.505e-15 m²/s | 2.490e-15 (a²Γ) | 1.473e-17 (abs) | 3.288e-16 | ✔ |

- *Erreur numérique* — Erreur statistique sur D (1σ) : 8.220e-17 (σ(r²)/√N à t final)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `random-walk-diffusion` — Marche aléatoire et diffusion

Ensemble de marcheurs sur réseau en 1, 2 ou 3D : loi ⟨r²⟩ = 2dDt, théorème central limite, fluctuations.

**Hypothèses :** Marche sur réseau hypercubique : à chaque pas τ, un axe et un sens tirés uniformément. ; Marcheurs indépendants, milieu infini homogène.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| ⟨r²⟩ = 2dDt : D ajusté vs théorie | 252.42 µm²/s | 250 (a²/2dτ) | 2.4202 (abs) | 16.0562 | ✔ |
| ⟨x²⟩ = n a²/d | 244.12  | 250 (réf.) | 0.0235217 (rel) | 0.111803 | ✔ |
| Kurtosis en excès vs (d−3)/n (convergence gaussienne) | 0.0222357  | -0.002 ((d−3)/n) | 0.0242357 (abs) | 0.387298 | ✔ |
| Fluctuations σ(r²)/⟨r²⟩ → √(2/d) | 1.0184  | 1 (réf.) | 0.0183996 (rel) | 0.212114 | ✔ |

- *Erreur numérique* — Erreur statistique sur D (1σ) : 4.01404 (σ(r²)/√W au dernier pas)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `spin-configuration-3d` — Configuration de spins 3D (Ising cubique)

Metropolis sur un cube L³ : domaines magnétiques visualisés en 3D, énergie et aimantation.

**Hypothèses :** Réseau cubique simple L×L×L périodique, L pair, k_B = 1, h = 0. ; T_c 3D n'a pas de solution exacte : la valeur citée est numérique (Monte-Carlo haute précision).


- *Erreur numérique* — Erreur statistique sur e (blocs) : 0.0108436 (20 blocs)

> Régime intermédiaire : pas de solution analytique ; seule l'erreur statistique est fournie.

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

## Physique classique

### `crystal-lattice` — Réseaux cristallins et diffraction X

SC, CC, CFC, diamant, HC, NaCl, graphène : voisins, coordinence, compacité, pics de Bragg (Cu Kα).

**Hypothèses :** Cristal parfait, sans agitation thermique (pas de facteur de Debye–Waller). ; Facteurs de forme atomiques constants (f = Z pour NaCl, f = 1 sinon) : intensités relatives indicatives. ; HC : rapport c/a idéal √(8/3).

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Distance aux premiers voisins | 2.55612 Å | 2.55612 (géométrie / geometry) | 3.475e-16 (rel) | 1.000e-09 | ✔ |
| Coordinence | 12  | 12 (réf.) | 0 (abs) | 0 | ✔ |
| Compacité vs valeur exacte | 0.74048  | 0.74048 (réf.) | 7.497e-16 (rel) | 1.000e-09 | ✔ |

- *Erreur numérique* — Tolérance de détection des liaisons : 0.00255612 (d < d_nn (1 + 10⁻³))

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `double-pendulum` — Pendule double (chaos)

Système chaotique : sensibilité aux conditions initiales, exposant de Lyapunov, conservation de l'énergie.

**Hypothèses :** Masses ponctuelles, tiges rigides sans masse, pas de frottement. ; Intégrateur Runge–Kutta 4 à pas fixe Δt. ; λ estimé par renormalisation périodique d'une trajectoire voisine (δ₀ = 1e-8).

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Conservation de l'énergie (RK4) | 1.438e-06  | 0 (réf.) | 1.438e-06 (abs) | 1.000e-04 | ✔ |

- *Erreur numérique* — Erreur de troncature sur θ après 1 s (Δt vs Δt/2) : 1.943e-09 (Richardson, RK4 ordre 4)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `electrostatics` — Électrostatique : charges et condensateur

Champ et potentiel de charges ponctuelles (loi de Coulomb, théorème de Gauss) ; équation de Laplace (SOR) pour un condensateur plan.

**Hypothèses :** Vide (ε₀), charges ponctuelles immobiles. ; Condensateur : problème 2D (plaques infiniment longues selon z), boîte mise à la masse. ; Unités : q en nC, positions en cm, champ en V/m.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Gauss : sphère englobant tout | -9.992e-06 V·m | 0 (Q_int/ε₀) | 9.992e-06 (abs) | 0.0225882 | ✔ |
| Gauss : sphère autour de q₁ | 112.941 V·m | 112.941 (Q_int/ε₀) | 7.254e-07 (abs) | 0.0225882 | ✔ |
| Champ lointain sur l'axe vs 2kp/r³ | 0.359574  | 0.359502 (dipôle / dipole) | 2.000e-04 (rel) | 0.002 | ✔ |

- *Erreur numérique* — Erreur de quadrature du flux (Fibonacci, 20 000 points) : 9.992e-06 (Écart au théorème de Gauss (V·m))

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `heat-equation` — Équation de la chaleur / diffusion

Schémas FTCS et Crank–Nicolson en 1D comparés à la série de Fourier exacte ; diffusion 2D conservative.

**Hypothèses :** Milieu homogène, coefficient de diffusion D constant. ; 1D : conditions de Dirichlet u = 0 aux bords. 2D : flux nul (Neumann). ; Crank–Nicolson : inconditionnellement stable, ordre 2 en temps et en espace.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| FTCS vs série de Fourier exacte | 9.380e-05 K | 0 (Fourier (400 modes)) | 9.380e-05 (abs) | 0.005 | ✔ |
| CN vs série de Fourier exacte | 6.695e-05 K | 0 (Fourier (400 modes)) | 6.695e-05 (abs) | 0.005 | ✔ |

- *Erreur numérique* — Erreur de discrétisation (grille fine) : 6.695e-05 (Comparaison à la série exacte, ordre ≈ 2.01)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `interference-diffraction` — Interférences et diffraction

Fente simple, double fente, réseau, ouverture circulaire (Airy) : Fraunhofer analytique vs FFT numérique.

**Hypothèses :** Champ lointain (Fraunhofer) : nombre de Fresnel a²/(λz) ≪ 1. ; Onde plane monochromatique en incidence normale, approximation scalaire. ; Ouvertures parfaitement transparentes dans un écran opaque.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| FFT numérique vs Fraunhofer analytique | 0.0130474  | 0 (sinc²·(sin Nγ / N sin γ)²) | 0.0130474 (abs) | 0.03 | ✔ |

- *Erreur numérique* — Écart max d'intensité normalisée (échantillonnage) : 0.0130474 (64 points par fente, 2¹⁸ points FFT)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `magnetostatics` — Magnétostatique : spire et solénoïde (Biot–Savart)

Intégration numérique de la loi de Biot–Savart, comparée au champ exact sur l'axe.

**Hypothèses :** Fils filiformes, courant stationnaire, vide. ; Solénoïde modélisé par N spires circulaires coaxiales (pas d'hélicité). ; Discrétisation de chaque spire en segments (règle du point milieu).

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| B sur l'axe : Biot–Savart numérique vs exact | 5.022e-04  | 0 (μ₀IR²/2(R²+z²)^{3/2}) | 5.022e-04 (abs) | 0.00305176 | ✔ |

- *Erreur numérique* — Erreur de discrétisation (segments ×2) : 5.022e-04 (Richardson, règle du point milieu O(1/n²), relatif)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `n-body` — Problème à N corps (gravitation)

Intégrateur leapfrog : orbite en huit à trois corps, système Soleil–Terre–Jupiter, amas aléatoire.

**Hypothèses :** Gravitation newtonienne, masses ponctuelles, adoucissement ε (évite les singularités). ; Leapfrog kick–drift–kick (symplectique, ordre 2), pas fixe. ; Huit : unités G = m = 1 (Chenciner & Montgomery 2000). Soleil–Terre–Jupiter : orbites circulaires coplanaires approchées.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Conservation de l'impulsion totale | 7.597e-15  | 0 (réf.) | 7.597e-15 (abs) | 1.000e-10 | ✔ |
| Conservation du moment cinétique | 1.317e-15  | 0 (réf.) | 1.317e-15 (abs) | 1.000e-09 | ✔ |
| Énergie bornée (dérive relative) | 1.474e-06  | 0 (réf.) | 1.474e-06 (abs) | 1.000e-04 | ✔ |
| Retour aux positions initiales après une période | 5.128e-06  | 0 (T = 6.32591398) | 5.128e-06 (abs) | 0.001 | ✔ |

- *Erreur numérique* — Dérive d'énergie (indicateur d'erreur du leapfrog, O(Δt²)) : 1.474e-06 (max |ΔE/E₀|)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `orbital-mechanics` — Mécanique orbitale (problème de Kepler)

Orbite elliptique à deux corps : Verlet symplectique vs RK4, lois de Kepler, invariants.

**Hypothèses :** Problème réduit à un corps (masse réduite) ; pas de perturbations. ; Unités : UA, années, masses solaires ; G = 4π² UA³ M☉⁻¹ an⁻². ; Pas de temps fixe ; départ au périhélie.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Période vs 3e loi de Kepler | 1.00016 an | 1 (2π√(a³/μ)) | 1.626e-04 (rel) | 0.001 | ✔ |
| Moment cinétique conservé (Verlet) | 4.897e-15  | 0 (réf.) | 4.897e-15 (abs) | 1.000e-10 | ✔ |
| Énergie bornée (Verlet, erreur relative) | 1.073e-04  | 0 (réf.) | 1.073e-04 (abs) | 0.001 | ✔ |
| Excentricité vs valeur initiale | 0.500057  | 0.5 (réf.) | 5.664e-05 (abs) | 0.001 | ✔ |

- *Erreur numérique* — Erreur relative d'énergie Verlet (oscillation bornée) : 1.073e-04 (max |E−E_exact|/|E_exact|)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `pendulum` — Pendule simple (non linéaire)

Pendule pesant à grande amplitude : période exacte (intégrale elliptique), énergie, amortissement.

**Hypothèses :** Masse ponctuelle, tige rigide sans masse, pivot sans frottement. ; Amortissement visqueux linéaire γ (optionnel). ; Intégration DOP853 (Runge–Kutta d'ordre 8), tolérances 1e-11.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Période numérique vs intégrale elliptique | 2.15287 s | 2.15287 (4√(L/g) K(sin²(θ₀/2))) | 3.594e-10 (rel) | 1.000e-06 | ✔ |
| Conservation de l'énergie (dérive relative max) | 3.241e-11  | 0 (réf.) | 3.241e-11 (abs) | 1.000e-07 | ✔ |

- *Erreur numérique* — Écart max sur θ entre tolérances 1e-11 et 1e-8 : 1.489e-08 (Comparaison de tolérances (rad))

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `wave-equation` — Équation d'onde 1D (corde vibrante)

Corde fixée aux deux bouts : schéma saute-mouton, solution de d'Alembert, condition CFL, énergie.

**Hypothèses :** Petites déformations, corde homogène sans raideur ni amortissement. ; Vitesse initiale nulle. ; Différences finies centrées d'ordre 2 en espace et en temps.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Solution vs d'Alembert (t = t_max) | 4.724e-08 m | 0 (d'Alembert) | 4.724e-08 (abs) | 5.000e-04 | ✔ |
| Conservation de l'énergie discrète | 2.939e-15  | 0 (réf.) | 2.939e-15 (abs) | 1.000e-09 | ✔ |

- *Erreur numérique* — Erreur max vs solution exacte : 4.724e-08 (Comparaison directe à d'Alembert)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

## Ingénierie

### `heat-transfer` — Transferts thermiques : paroi multicouche et refroidissement

Conduction stationnaire (résistances thermiques en série) et refroidissement transitoire (capacité localisée, nombre de Biot).

**Hypothèses :** Conduction 1D, propriétés constantes, contact parfait entre couches. ; Convection décrite par des coefficients h constants ; pas de rayonnement. ; Refroidissement : plaque de demi-épaisseur L_c refroidie sur ses deux faces. ; Propriétés de matériaux par défaut : valeurs typiques de l'aluminium, indicatives.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Flux : volumes finis vs résistances en série | 8.40336 W/m² | 8.40336 (ΔT/R_tot) | 1.120e-14 (rel) | 1.000e-09 | ✔ |
| Température de surface intérieure | 18.9496 °C | 18.9496 (réf.) | 1.066e-14 (abs) | 2.500e-08 | ✔ |

- *Erreur numérique* — Écart volumes finis / analytique (profil linéaire → exact) : 9.415e-14 (W/m²)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `neutron-diffusion` — Diffusion neutronique à un groupe (modèle pédagogique)

Réacteur plaque 1D homogène : facteur de multiplication k_eff par itération de puissance, laplacien géométrique, taille critique.

**Hypothèses :** MODÈLE PÉDAGOGIQUE : théorie de la diffusion à un groupe d'énergie, milieu homogène, géométrie plaque infinie. ; Sections efficaces par défaut illustratives (pas de données nucléaires évaluées). ; Distance d'extrapolation d = 0,7104·3D ; pas de réflecteur, pas de contre-réaction thermique.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| k_eff numérique vs analytique | 1.00934  | 1.00934 (νΣf/(Σa+DB²)) | 2.472e-07 (rel) | 6.138e-04 | ✔ |
| Flux vs cos(B_g x) | 7.672e-06  | 0 (réf.) | 7.672e-06 (abs) | 0.001 | ✔ |

- *Erreur numérique* — Erreur de discrétisation sur k (Richardson, N/2) : 2.479e-07 (Schéma d'ordre 2)

> ⚠ Modèle pédagogique : NE PAS utiliser pour la conception, la sûreté ou la criticité de systèmes réels. Valeurs de sections efficaces illustratives.

> État : surcritique / supercritical (régime stationnaire de la valeur propre fondamentale).

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `pid-control` — Asservissement PID

Boucle fermée PID sur un procédé du 1er ou 2e ordre (avec retard de Padé) : réponse indicielle, marges de stabilité.

**Hypothèses :** Systèmes linéaires invariants ; consigne en échelon unité. ; Retard pur approché par Padé d'ordre 1. ; Dérivée filtrée (constante T_f) pour rendre le correcteur propre.

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Réponse indicielle : signal.step vs intégration d'état | 3.407e-07  | 0 (réf.) | 3.407e-07 (abs) | 1.000e-05 | ✔ |
| Valeur finale vs théorème de la valeur finale | 0.999751  | 1 (lim T(s), s→0) | 2.489e-04 (abs) | 0.005 | ✔ |

- *Erreur numérique* — Écart entre deux intégrations indépendantes : 3.407e-07 (signal.step vs DOP853)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `radioactive-decay` — Décroissance radioactive et chaînes de filiation

Équations de Bateman, intégration numérique et Monte-Carlo stochastique (fluctuations en √N).

**Hypothèses :** Chaîne linéaire sans embranchement ; dernier descendant stable. ; Désintégrations indépendantes (processus de Poisson). ; Monte-Carlo : tirages binomiaux par pas de temps (exact pour un seul nucléide).

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Intégration numérique vs Bateman | 3.305e-13 N/N₀ | 0 (Bateman) | 3.305e-13 (abs) | 1.000e-07 | ✔ |
| Maximum du descendant : t* = ln(λ₂/λ₁)/(λ₂−λ₁) | 7.51252 d | 7.44414 (réf.) | 0.0683826 (abs) | 0.250417 | ✔ |
| Moyenne MC de N₁ à T½ vs N₀/2 | 500.645  | 499.422 (N₀ e^{−λt}) | 1.22325 (abs) | 5.59017 | ✔ |
| Écart-type MC vs binomial √(N₀p(1−p)) | 15.252  | 15.8114 (binomial) | 0.0353811 (rel) | 0.250627 | ✔ |

- *Erreur numérique* — Écart max ODE/Bateman (fraction de N₀) : 3.305e-13 (Radau rtol 1e-11)

> Chaîne personnalisée : périodes illustratives saisies par l'utilisateur.

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `rlc-circuit` — Circuits RC, RL et RLC série

Réponse indicielle et sinusoïdale, régimes d'amortissement, résonance, facteur de qualité, diagramme de Bode.

**Hypothèses :** Composants idéaux linéaires, source de tension idéale. ; Conditions initiales nulles (circuit déchargé). ; Sortie : tension du condensateur (RC, RLC) ou de la résistance (RL).

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Réponse indicielle : ODE vs analytique | 1.266e-11 V | 0 (solution exacte) | 1.266e-11 (abs) | 1.000e-06 | ✔ |
| Bode direct vs scipy.signal | 0  | 0 (réf.) | 0 (abs) | 1.000e-09 | ✔ |
| |H(jω₀)| = Q | 1  | 1 (Q) | 2.220e-16 (rel) | 1.000e-09 | ✔ |

- *Erreur numérique* — Écart max ODE/analytique : 1.266e-11 (Radau rtol 1e-10)

> Régime : pseudo-périodique / underdamped

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

### `signal-fourier` — Traitement du signal et transformée de Fourier

Synthèse de signaux, spectre FFT, fenêtrage, théorème de Parseval, repliement, filtre de Butterworth.

**Hypothèses :** Échantillonnage uniforme à f_s ; transformée discrète (périodisation implicite). ; Bruit gaussien blanc reproductible (graine). ; Filtre numérique Butterworth (transformation bilinéaire, scipy.signal).

| Contrôle | Valeur calculée | Référence | Écart | Tolérance | Résultat |
|---|---|---|---|---|---|
| Théorème de Parseval | 1.819e-16  | 0 (réf.) | 1.819e-16 (abs) | 1.000e-10 | ✔ |
| Pic FFT vs fréquence (repliée) attendue | 50 Hz | 50 (f₁ (alias)) | 0 (abs) | 1 | ✔ |
| Butterworth : |H(f_c)| = 1/√2 | 0.707107  | 0.707107 (réf.) | 7.850e-16 (rel) | 1.000e-06 | ✔ |

- *Erreur numérique* — Résidu relatif de Parseval : 1.819e-16 (Arrondi flottant)

*Modèle pédagogique : résultats illustratifs, pas un simulateur certifié.*

## Limites connues

- Les modèles sont **pédagogiques** : ils ne remplacent pas des codes de production validés
  expérimentalement (en particulier la diffusion neutronique, explicitement illustrative).
- Les contrôles portent sur des cas où une référence exacte existe ; hors de ces régimes
  (ex. Ising près de T_c), seules les erreurs statistiques et de discrétisation sont rapportées.
- Les tolérances tiennent compte des erreurs statistiques (≈ 4–5 σ) et de discrétisation estimées.
