"""Analyse ATS : mots-clés d'une offre, couverture par le CV, mots-clés manquants.

Un ATS (Applicant Tracking System) compare surtout les termes exacts de l'offre
avec ceux du CV. On mesure donc la part des termes importants de l'offre qui
figurent dans le texte du CV, et on sépare les manquants en deux catégories :
- « justifiables » : présents dans le profil maître, donc à faire remonter ;
- « absents du profil » : à NE PAS ajouter (ce serait mentir), à travailler.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

STOP = set("""
a à au aux avec ce ces cette dans de des du elle en et être eux il ils je la le les leur lui ma mais me même mes moi mon ne nos notre nous on ou où par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous c d j l m n s t y été étée étés avoir ont sont est sera seront plus moins très tout tous toute toutes afin ainsi alors aussi autre autres car comme dont donc entre lors peut peuvent sans selon sous chez cet vers via etc
nous vous votre vos notre nos poste stage stagiaire candidat candidate profil mission missions offre entreprise équipe travail travailler rejoindre recherche recherchons cherchons souhaitez durée début date lieu niveau type contrat mois année années ans bonne bon bonnes bons capacité capacités connaissance connaissances compétences compétence expérience souhaitée souhaité requis requise idéalement apprécié appréciée sein cadre projet projets développement
the and or of to in for on with by an be is are as at from this that will you your we our us their they it its have has can may must should would about into within who what which also more other such than then there these those all any each both not no only own same so too very just over under again further once here when where why how job role position team work working internship intern candidate applicant experience skills skill knowledge strong good ability years year months month opportunity company join looking seeking offer offers based new including include etc
computationally tractable simuler étudier développer participer contribuer réaliser mettre contact candidature cv lettre motivation envoyer merci apply send please
""".split())

# Termes techniques composés à repérer comme un seul mot-clé.
PHRASES = [
    "ions piégés", "trapped ions", "trapped ion", "information quantique", "quantum information",
    "quantum computing", "calcul quantique", "systèmes quantiques ouverts", "open quantum systems",
    "matière condensée", "condensed matter", "physique statistique", "statistical physics",
    "monte-carlo", "monte carlo", "dynamique moléculaire", "molecular dynamics", "diagonalisation exacte",
    "exact diagonalization", "machine learning", "apprentissage automatique", "deep learning",
    "simulation numérique", "numerical simulation", "méthodes numériques", "numerical methods",
    "refroidissement laser", "laser cooling", "optique quantique", "quantum optics", "correction d'erreurs",
    "error correction", "circuit qed", "qubit supraconducteur", "superconducting qubit", "cat qubit",
    "qubit de chat", "théorie des champs", "field theory", "électrons corrélés", "correlated electrons",
    "processus gaussien", "gaussian process", "github actions", "contrôle quantique", "quantum control",
    "réseaux de tenseurs", "tensor networks", "physique atomique", "atomic physics", "spectroscopie laser",
    "master equation", "équation maîtresse", "multi-mode", "many-mode", "error probabilities", "error rates",
    "digital twin", "jumeau numérique", "surrogate models", "surrogate model", "modèles de substitution",
    "experimental data", "données expérimentales", "fault-tolerant", "uncertainty quantification",
    "quantification d'incertitude", "bosonic qubits", "qubits bosoniques", "cat qubits", "qubits de chat",
    "scientific computing", "calcul scientifique", "quantum error correction", "superconducting circuits",
    "circuits supraconducteurs", "data analysis", "analyse de données", "parameter estimation", "optimal control",
]
KNOWN_TECH = {
    "python", "numpy", "scipy", "matplotlib", "pytest", "git", "latex", "mathematica", "root", "c++", "c",
    "julia", "matlab", "fortran", "qutip", "qiskit", "cirq", "pennylane", "pytorch", "tensorflow", "jax",
    "linux", "hpc", "mpi", "openmp", "cuda", "lindblad", "lanczos", "hubbard", "ising", "kerr", "wigner",
    "qubit", "qubits", "décohérence", "decoherence", "ions", "laser", "lasers", "cavité", "cavity",
    "photonique", "photonics", "fpga", "labview", "sql", "docker", "rust",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).lower()
    return re.sub(r"[’`]", "'", s)


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _contains(text_n: str, term: str) -> bool:
    # « master-equation » = « master equation » ; accents ignorés
    t = strip_accents(term).replace("-", " ")
    if len(t) > 4 and t[-1] in "sx" and t[-2] not in "su":  # pluriel : « qubits » = « qubit »
        t = t[:-1]
    t = re.escape(t) + (r"[sx]?" if len(t) >= 4 and t[-1:].isalpha() else "")
    return re.search(rf"(?<![\w+]){t}(?![\w+])", strip_accents(text_n).replace("-", " ")) is not None


def _key(term: str) -> str:
    """Forme canonique pour dédoublonner « cat qubit » / « cat-qubits »."""
    w = strip_accents(term).replace("-", " ").split()
    return " ".join(x[:-1] if len(x) > 4 and x[-1] in "sx" and x[-2] not in "su" else x for x in w)


def extract_keywords(offer_text: str, top: int = 25) -> list[str]:
    """Mots-clés d'une offre : expressions techniques connues + termes fréquents/techniques."""
    t = norm(offer_text)
    t = re.sub(r"\S+@\S+|https?://\S+|www\.\S+", " ", t)  # emails et URL ne sont pas des compétences
    found: list[str] = []
    for p in PHRASES:
        if _contains(t, p) and _key(p) not in {_key(f) for f in found}:
            found.append(p)
    tokens = re.findall(r"[a-zà-ÿ+#][a-zà-ÿ0-9+#\-]{1,}", t)
    counts = Counter(w for w in tokens if w not in STOP and len(w) > 2 and not w.isdigit())
    scored = []
    for w, c in counts.items():
        if w not in KNOWN_TECH and c < 2:
            continue  # un mot isolé non technique est du bruit
        bonus = 3 if w in KNOWN_TECH else 0
        scored.append((c + bonus, w))
    scored.sort(reverse=True)
    for _, w in scored:
        if len(found) >= top:
            break
        if not any(_key(w) in _key(f).split() for f in found):
            found.append(w)
    return found[:top]


def score(cv_text: str, keywords: list[str], profile_text: str = "") -> dict:
    """Couverture des mots-clés de l'offre par le CV (0–100)."""
    cv_n, prof_n = norm(cv_text), norm(profile_text)
    present = [k for k in keywords if _contains(cv_n, k)]
    missing = [k for k in keywords if k not in present]
    justifiable = [k for k in missing if prof_n and _contains(prof_n, k)]
    absent = [k for k in missing if k not in justifiable]
    pct = round(100 * len(present) / len(keywords)) if keywords else 0
    return {"score": pct, "presents": present, "manquants_justifiables": justifiable,
            "absents_du_profil": absent}


def relevance(profile_text: str, offer_text: str) -> int:
    """Pertinence d'une offre pour le profil (0–100) : sert à filtrer la recherche."""
    kws = extract_keywords(offer_text, top=20)
    return score(profile_text, kws)["score"]
