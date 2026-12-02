"""Assistant en mode « référence » : réponses déterministes, sans modèle de langage.

Il assemble des informations VÉRIFIABLES (métadonnées des moteurs, résultats calculés, analyse
des traces d'erreur, bibliothèque d'exemples, extraits littéraux de documents) et les présente
dans les mêmes sections que le mode IA. Il ne génère aucune interprétation libre.
"""
from __future__ import annotations

import math
import re
from typing import Any

from app.sandbox.examples import EXAMPLES, find_examples


def _L(d: Any, lang: str) -> str:
    if isinstance(d, dict):
        return str(d.get(lang) or d.get("en") or "")
    return str(d or "")


def _sections(lang: str, **kw: str) -> str:
    names = {
        "computed": ("Résultats calculés", "Computed results"),
        "assumptions": ("Hypothèses", "Assumptions"),
        "documents": ("Extraits des documents", "Document excerpts"),
        "interpretation": ("Explication (issue de la documentation du moteur)", "Explanation (from the engine documentation)"),
        "code": ("Code", "Code"),
        "diagnosis": ("Diagnostic", "Diagnosis"),
        "exercises": ("Exercices", "Exercises"),
    }
    i = 0 if lang == "fr" else 1
    return "\n\n".join(f"### {names[k][i]}\n\n{v.strip()}" for k, v in kw.items() if v and v.strip())


# ----------------------------------------------------------------------------- simulation
def explain_simulation(meta: dict[str, Any], result: dict[str, Any] | None, lang: str) -> str:
    eqs = "\n".join(f"$$ {e} $$" for e in meta.get("equations", []))
    assumptions = "\n".join(f"- {_L(a, lang)}" for a in meta.get("assumptions", []))
    computed = ""
    if result:
        rows = []
        for k, v in (result.get("scalars") or {}).items():
            if v.get("value") is None:
                continue
            u = f" ± {v['uncertainty']:.3g}" if v.get("uncertainty") is not None else ""
            rows.append(f"- {_L(v.get('label'), lang)} : **{v['value']:.6g}**{u} {v.get('unit', '')}")
        checks = []
        for c in result.get("validation") or []:
            mark = "✔" if c["passed"] else "✘"
            checks.append(f"- {mark} {_L(c['name'], lang)} : {c['value']:.6g} vs {c['reference']:.6g} "
                          f"(écart {c['error']:.2e}, tolérance {c['tol']:.1e})")
        params = ", ".join(f"{k} = {v}" for k, v in (result.get("params") or {}).items())
        computed = ("Paramètres : " if lang == "fr" else "Parameters: ") + params + f" ; seed = {result.get('seed')}\n\n" \
            + "\n".join(rows) + ("\n\n**Validation :**\n" + "\n".join(checks) if checks else "")
    refs = "\n".join(f"- {r}" for r in meta.get("references", []))
    expl = _L(meta.get("explanation"), lang) + "\n\n" + eqs + (("\n\n**Références :**\n" + refs) if refs else "")
    return _sections(lang, computed=computed, assumptions=assumptions, interpretation=expl)


# ----------------------------------------------------------------------------- erreurs
ERROR_HINTS: list[tuple[str, dict[str, str]]] = [
    (r"SandboxViolation", {"fr": "Le bac à sable a bloqué une opération interdite (réseau, sous-processus, fichiers hors du répertoire de travail, ctypes). Travaillez avec des fichiers du répertoire courant et n'accédez pas au réseau.",
                           "en": "The sandbox blocked a forbidden operation (network, subprocess, files outside the working directory, ctypes). Use files in the current directory and no network."}),
    (r"ModuleNotFoundError: No module named '([\w\.]+)'", {"fr": "Le module `{0}` n'est pas installé dans l'environnement d'exécution. Modules disponibles : numpy, scipy, sympy, matplotlib (et la bibliothèque standard).",
                                                         "en": "Module `{0}` is not installed in the runtime. Available: numpy, scipy, sympy, matplotlib (and the standard library)."}),
    (r"NameError: name '(\w+)' is not defined", {"fr": "La variable ou fonction `{0}` est utilisée avant d'être définie (faute de frappe, import manquant, ou cellule de notebook non exécutée).",
                                                 "en": "`{0}` is used before being defined (typo, missing import, or notebook cell not run)."}),
    (r"ZeroDivisionError", {"fr": "Division par zéro. Vérifiez les dénominateurs (pas de temps, normalisations) ; avec NumPy, utilisez `np.divide(..., where=den!=0)` si c'est attendu.",
                            "en": "Division by zero. Check denominators (time steps, normalisations); with NumPy use `np.divide(..., where=den!=0)` if expected."}),
    (r"operands could not be broadcast together with shapes ([^\n]+)", {"fr": "Formes de tableaux incompatibles : {0}. Vérifiez `x.shape` et utilisez `reshape`, `np.newaxis` ou une transposition.",
                                                                      "en": "Incompatible array shapes: {0}. Check `x.shape` and use `reshape`, `np.newaxis` or a transpose."}),
    (r"IndexError: index (-?\d+) is out of bounds for axis (\d+) with size (\d+)", {"fr": "Indice {0} hors limites sur l'axe {1} (taille {2}). Les indices Python vont de 0 à n−1 ; attention aux bornes de boucle `range(n+1)`.",
                                                                                 "en": "Index {0} out of bounds on axis {1} (size {2}). Python indices run 0..n−1; check loop bounds like `range(n+1)`."}),
    (r"IndexError", {"fr": "Indice hors limites : vérifiez les bornes de vos boucles et la taille des listes.", "en": "Index out of range: check loop bounds and list sizes."}),
    (r"TypeError: unsupported operand type\(s\)[^\n]*", {"fr": "Opération entre types incompatibles (ex. liste × flottant). Convertissez avec `np.asarray(...)`.",
                                                       "en": "Operation between incompatible types (e.g. list × float). Convert with `np.asarray(...)`."}),
    (r"TypeError", {"fr": "Erreur de type : vérifiez le nombre et le type des arguments passés aux fonctions.", "en": "Type error: check the number and types of the function arguments."}),
    (r"SyntaxError|IndentationError", {"fr": "Erreur de syntaxe : parenthèse/guillemet non fermé, `:` manquant ou indentation incohérente (utilisez 4 espaces).",
                                       "en": "Syntax error: unclosed bracket/quote, missing `:` or inconsistent indentation (use 4 spaces)."}),
    (r"MemoryError|limite mémoire", {"fr": "Limite mémoire atteinte. Réduisez la taille des tableaux (un tableau float64 de N éléments occupe 8N octets) ou traitez les données par blocs.",
                                     "en": "Memory limit reached. Reduce array sizes (a float64 array of N elements takes 8N bytes) or process in chunks."}),
    (r"délai dépassé|timeout", {"fr": "Délai d'exécution dépassé : boucle infinie probable, ou calcul trop coûteux. Vectorisez avec NumPy et réduisez le nombre d'itérations.",
                                "en": "Time limit exceeded: probable infinite loop or too costly computation. Vectorise with NumPy and reduce iterations."}),
    (r"LinAlgError", {"fr": "Erreur d'algèbre linéaire (matrice singulière ou mal conditionnée). Vérifiez les conditions aux limites et le conditionnement (`np.linalg.cond`).",
                      "en": "Linear-algebra error (singular or ill-conditioned matrix). Check boundary conditions and conditioning (`np.linalg.cond`)."}),
    (r"RuntimeWarning: overflow", {"fr": "Dépassement de capacité flottante : grandeurs trop grandes (exponentielles). Travaillez en logarithmes ou adimensionnez.",
                                   "en": "Floating-point overflow: values too large (exponentials). Use logarithms or non-dimensionalise."}),
    (r"ValueError", {"fr": "Valeur invalide passée à une fonction : lisez la dernière ligne du message et vérifiez les formes/domaines des arguments.",
                     "en": "Invalid value passed to a function: read the last line of the message and check argument shapes/domains."}),
]


def analyze_error(code: str, stderr: str, lang: str) -> str:
    diag = []
    for pat, msg in ERROR_HINTS:
        m = re.search(pat, stderr)
        if m:
            diag.append("- " + _L(msg, lang).format(*m.groups()))
            if len(diag) >= 2:
                break
    loc = re.findall(r'File "<(?:cellule \d+|script)>", line (\d+)', stderr)
    line_info = ""
    if loc and code:
        ln = int(loc[-1])
        lines = code.splitlines()
        if 1 <= ln <= len(lines):
            line_info = (f"Ligne {ln} :" if lang == "fr" else f"Line {ln}:") + f"\n```python\n{lines[ln - 1]}\n```"
    last = next((l for l in reversed(stderr.strip().splitlines()) if l.strip()), "")
    if not diag:
        diag.append("- " + ("Aucun motif connu ; message brut : " if lang == "fr" else "No known pattern; raw message: ") + f"`{last}`")
    return _sections(lang, diagnosis=(f"`{last}`\n\n" if last else "") + line_info + "\n\n" + "\n".join(diag))


# ----------------------------------------------------------------------------- code
def generate_code(request: str, lang: str) -> str:
    found = find_examples(request)
    if not found:
        listing = "\n".join(f"- `{e['id']}` — {_L(e['title'], lang)}" for e in EXAMPLES)
        msg = ("Le mode référence ne génère pas de code libre ; il propose des exemples validés de la bibliothèque. "
               "Aucun exemple ne correspond à la demande. Exemples disponibles :\n" if lang == "fr" else
               "Reference mode does not write free-form code; it offers validated examples from the library. "
               "None matches your request. Available examples:\n") + listing
        return _sections(lang, code=msg)
    ex = found[0]
    head = (f"Exemple validé de la bibliothèque : **{_L(ex['title'], lang)}** (`{ex['id']}`), exécutable dans le bac à sable."
            if lang == "fr" else f"Validated library example: **{_L(ex['title'], lang)}** (`{ex['id']}`), runnable in the sandbox.")
    others = ", ".join(f"`{e['id']}`" for e in found[1:4])
    tail = (("\n\nAutres exemples pertinents : " if lang == "fr" else "\n\nOther relevant examples: ") + others) if others else ""
    return _sections(lang, code=f"{head}\n\n```python\n{ex['code']}```{tail}")


# ----------------------------------------------------------------------------- exercices
def generate_exercises(topic: str, lang: str, seed: int = 0) -> str:
    """Exercices dont les solutions sont CALCULÉES (formules exactes)."""
    import numpy as np
    rng = np.random.default_rng(seed)
    from app.sim.quantum import HB2M
    from app.sim.statistical import TC_ONSAGER
    fr = lang == "fr"
    ex = []
    a = float(rng.choice([0.5, 1.0, 2.0]))
    E1 = math.pi**2 * HB2M / a**2
    ex.append((f"**1.** Un électron est confiné dans un puits infini de largeur $a = {a}$ nm. Calculer $E_1$ et $E_2$ en eV."
               if fr else f"**1.** An electron is confined in an infinite well of width $a = {a}$ nm. Compute $E_1$ and $E_2$ in eV.",
               f"$E_n = n^2\\pi^2\\hbar^2/(2m_ea^2)$ ⇒ $E_1 = {E1:.4f}$ eV, $E_2 = 4E_1 = {4 * E1:.4f}$ eV."))
    R, C = float(rng.choice([1e3, 4.7e3, 10e3])), float(rng.choice([1e-6, 2.2e-6, 10e-6]))
    ex.append((f"**2.** Circuit RC série, $R = {R:.0f}\\,\\Omega$, $C = {C * 1e6:.1f}\\,\\mu$F, échelon de 5 V. Donner $\\tau$ et $u_C(\\tau)$."
               if fr else f"**2.** Series RC circuit, $R = {R:.0f}\\,\\Omega$, $C = {C * 1e6:.1f}\\,\\mu$F, 5 V step. Give $\\tau$ and $u_C(\\tau)$.",
               f"$\\tau = RC = {R * C * 1e3:.3f}$ ms ; $u_C(\\tau) = 5(1-e^{{-1}}) = {5 * (1 - math.exp(-1)):.4f}$ V."))
    T12 = float(rng.choice([5730.0, 8.02, 30.08]))
    frac = 0.25
    ex.append((f"**3.** Un échantillon a une demi-vie $T_{{1/2}} = {T12}$ (unités de temps). Au bout de combien de temps reste-t-il {frac*100:.0f} % des noyaux ?"
               if fr else f"**3.** A sample has half-life $T_{{1/2}} = {T12}$ (time units). After how long do {frac*100:.0f}% of nuclei remain?",
               f"$N/N_0 = 2^{{-t/T_{{1/2}}}}$ ⇒ $t = T_{{1/2}}\\log_2 4 = {2 * T12:g}$."))
    ex.append(("**4.** Pour le modèle d'Ising 2D (réseau carré, $J>0$), donner $k_BT_c/J$ et l'énergie par spin à $T_c$."
               if fr else "**4.** For the 2D square-lattice Ising model ($J>0$), give $k_BT_c/J$ and the energy per spin at $T_c$.",
               f"$k_BT_c/J = 2/\\ln(1+\\sqrt2) = {TC_ONSAGER:.6f}$ ; $e(T_c) = -\\sqrt2\\,J = {-math.sqrt(2):.6f}\\,J$ (Onsager)."))
    body = "\n\n".join(f"{q}\n\n<details><summary>{'Correction' if fr else 'Solution'}</summary>\n\n{s}\n\n</details>" for q, s in ex)
    note = ("\n\n*Valeurs numériques calculées par l'application (CODATA 2018 pour ħ et mₑ).*" if fr else
            "\n\n*Numerical values computed by the application (CODATA 2018 for ħ and mₑ).*")
    return _sections(lang, exercises=body + note)


# ----------------------------------------------------------------------------- documents
def summarize_document(text: str, question: str, lang: str, max_sentences: int = 6) -> str:
    """Résumé EXTRACTIF : sélectionne des phrases littérales du document (aucune génération)."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text)) if 40 < len(s.strip()) < 600]
    if not sentences:
        return _sections(lang, documents="(texte vide ou non extractible — PDF scanné ?)" if lang == "fr" else "(empty or non-extractable text — scanned PDF?)")
    stop = set("the of and to in a is for on with that this we by are as an be from at it which le la les de des du et en un une est pour par sur dans que qui avec".split())
    words = [w for w in re.findall(r"[a-zA-Zéèàùç]{4,}", text.lower()) if w not in stop]
    freq: dict[str, int] = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    qwords = {w for w in re.findall(r"[a-zA-Zéèàùç]{4,}", question.lower()) if w not in stop}
    def score(s: str) -> float:
        ws = re.findall(r"[a-zA-Zéèàùç]{4,}", s.lower())
        return (sum(freq.get(w, 0) for w in ws) / (len(ws) + 5)) + 5 * sum(1 for w in ws if w in qwords)
    best = sorted(range(len(sentences)), key=lambda i: -score(sentences[i]))[:max_sentences]
    quotes = "\n".join(f"> « {sentences[i]} »" for i in sorted(best))
    kws = ", ".join(sorted(freq, key=lambda w: -freq[w])[:12])
    doi = sorted(set(re.findall(r"\b10\.\d{4,9}/[^\s\"<>]+", text)))[:10]
    extra = (("\n\n**Mots-clés fréquents :** " if lang == "fr" else "\n\n**Frequent keywords:** ") + kws +
             (("\n\n**DOI mentionnés dans le texte (à vérifier) :** " if lang == "fr" else "\n\n**DOIs mentioned in the text (to verify):** ") + ", ".join(doi) if doi else ""))
    method = ("Résumé extractif : phrases citées littéralement, choisies par fréquence de mots-clés"
              + (" et pertinence pour la question." if question else ".") if lang == "fr" else
              "Extractive summary: sentences quoted verbatim, ranked by keyword frequency" + (" and relevance to the question." if question else "."))
    return _sections(lang, documents=quotes + extra, interpretation=method)


REPORT_HELP = {
    "fr": """Le rapport accepte du Markdown, des équations LaTeX (`$...$`, `$$...$$`) et des **directives** reliées aux données sauvegardées :

- `{{figure:run=12:plot=energy|caption=Énergie par spin|label=fig-e}}` — figure numérotée issue d'une simulation
- `{{table:run=12:table=levels|caption=...|label=tab-n}}` — tableau numéroté
- `{{scalars:run=12}}`, `{{params:run=12}}`, `{{validation:run=12}}` — résultats, paramètres, contrôles
- `{{figure:exec=<fichier.png>|caption=...}}` — figure produite dans l'IDE
- `{{ref:fig-e}}` — renvoi « Figure 1 » ; `[@clé]` — citation de la bibliothèque

Plan conseillé : objectif → modèle (équations, hypothèses) → méthode numérique (schéma, pas, convergence) → résultats avec incertitudes → validation (comparaison analytique) → limites → conclusion. Une annexe de reproductibilité (moteur, version, paramètres, graine) est ajoutée automatiquement.""",
    "en": """Reports accept Markdown, LaTeX equations (`$...$`, `$$...$$`) and **directives** linked to saved data:

- `{{figure:run=12:plot=energy|caption=Energy per spin|label=fig-e}}` — numbered figure from a simulation
- `{{table:run=12:table=levels|caption=...|label=tab-n}}` — numbered table
- `{{scalars:run=12}}`, `{{params:run=12}}`, `{{validation:run=12}}` — results, parameters, checks
- `{{figure:exec=<file.png>|caption=...}}` — figure produced in the IDE
- `{{ref:fig-e}}` — cross-reference; `[@key]` — library citation

Suggested outline: goal → model (equations, assumptions) → numerical method (scheme, step, convergence) → results with uncertainties → validation (analytic comparison) → limitations → conclusion. A reproducibility appendix (engine, version, parameters, seed) is added automatically.""",
}
