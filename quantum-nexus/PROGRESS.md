# PROGRESS — état réel (2026-12-02, fin de session 1)

## Résumé
Version **0.1.0 fonctionnelle**. Les 9 critères de réussite sont testés de bout en bout dans un vrai
navigateur (Playwright, 8/8 scénarios verts) et l'application se lance localement (`make serve`).

| Indicateur | Valeur |
|---|---|
| Moteurs de simulation | **30** (9 quantique, 5 statistique, 10 classique, 6 ingénierie) |
| Contrôles de validation (paramètres par défaut) | **79/79** réussis — `docs/VALIDATION_REPORT.md` |
| Tests backend (pytest) | **265** verts (~1 min) |
| Tests frontend | `tsc -b` propre ; vitest **18** verts ; Playwright **8** scénarios + captures |
| Pages | Tableau de bord, Projets, Simulations (+ temps réel), Labo 3D, IDE & notebooks, Assistant, Recherche, Rapports, Réglages |

## Vérifié manuellement / par captures (`docs/screenshots/`)
Tableau de bord, projets, Ising single + scan (pic de C à 2,3 ± 0,13 vs T_c = 2,269), Schrödinger,
sphère de Bloch, IDE (figure + console), labo 3D (orbitale 3d₀), assistant, rapport avec figure liée.

## Limites connues (honnêtes)
- **Recherche publique non testée en réel** : arXiv/Crossref/OpenAlex sont bloqués par le proxy de la
  session de développement ; les analyseurs sont testés sur des réponses synthétiques au format documenté.
  À vérifier sur une machine avec Internet.
- **PDF** : produit via Chromium (pas de LaTeX installé ici) ; le chemin LaTeX (pandoc → xelatex) est
  codé mais non exercé dans cette session ; l'image Docker inclut TeX Live.
- **Assistant IA** : seuls le mode référence et le code des fournisseurs existent ; aucun appel réel à
  Ollama/OpenAI/Anthropic n'a été testé (aucun modèle disponible).
- **Docker** : Dockerfile et compose écrits, **non construits** dans cette session.
- Lecteur PDF : non visible en Chromium *headless* (affichage normal dans un navigateur).
- `spin-configuration-3d` à T = 4 (défaut, près de T_c) : aucune référence exacte → aucun contrôle.
- Bundles Plotly et Monaco ≈ 4,6 Mo chacun (chargés à la demande).
- Les commits sont **locaux** : le push vers GitHub attend l'accord explicite de l'utilisateur.

## Prochaine action concrète
1. Obtenir l'accord pour pousser la branche `claude/confident-hopper-xugrix`.
2. Sur une machine avec Internet : tester la recherche réelle, `docker compose up --build`, un export PDF LaTeX.
3. Puis `TASKS.md` › « Prochaines tâches » (Wolff + taille finie, seccomp/Landlock, file de calcul).
