"""Modèles physiques alimentant le laboratoire 3D : orbitales de l'hydrogène, réseaux cristallins,
configurations de spins 3D. Toutes les données 3D sont calculées (échantillonnage de |ψ|²,
réseaux de Bravais, Metropolis), jamais dessinées à la main.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.spatial import cKDTree
from scipy.special import eval_genlaguerre, gammaln, sph_harm_y

from app.core.i18n import t
from app.sim.base import Param, ParamError, Result, Simulation, register
from app.sim.statistical import blocking_error

A0 = 0.529177210903       # rayon de Bohr, Å (CODATA 2018)
RY_EV = 13.605693122994   # énergie de Rydberg, eV (CODATA 2018)


# =========================================================================== 8. orbitales
def radial_R(n: int, l: int, r: np.ndarray) -> np.ndarray:
    """R_nl(r) normalisée (r en Å) : ∫ R² r² dr = 1."""
    rho = 2 * r / (n * A0)
    lognorm = 1.5 * math.log(2 / (n * A0)) + 0.5 * (gammaln(n - l) - math.log(2 * n) - gammaln(n + l + 1))
    return math.exp(lognorm) * np.exp(-rho / 2) * rho**l * eval_genlaguerre(n - l - 1, 2 * l + 1, rho)


def real_ylm(l: int, m: int, theta: np.ndarray, phi: np.ndarray) -> np.ndarray:
    """Harmoniques sphériques réelles (θ polaire, φ azimutal), normalisées sur la sphère."""
    if m == 0:
        return np.real(sph_harm_y(l, 0, theta, phi))
    Y = sph_harm_y(l, abs(m), theta, phi)
    if m > 0:
        return math.sqrt(2) * (-1) ** m * np.real(Y)
    return math.sqrt(2) * (-1) ** m * np.imag(Y)


ORBITAL_NAMES = {0: "s", 1: "p", 2: "d", 3: "f", 4: "g", 5: "h"}


@register
class HydrogenOrbital(Simulation):
    id = "hydrogen-orbital"
    domain = "quantum"
    title = t("Orbitales de l'atome d'hydrogène", "Hydrogen atom orbitals")
    summary = t("Nuage de points échantillonné selon |ψ_nlm|² exact (n ≤ 6), densité radiale et énergies.",
                "Point cloud sampled from the exact |ψ_nlm|² (n ≤ 6), radial density and energies.")
    equations = [
        r"\psi_{n\ell m}(r,\theta,\varphi) = R_{n\ell}(r)\,Y_{\ell m}(\theta,\varphi)",
        r"R_{n\ell}(r) = \sqrt{\left(\tfrac{2}{na_0}\right)^3\frac{(n-\ell-1)!}{2n\,(n+\ell)!}}\,e^{-\rho/2}\rho^\ell L^{2\ell+1}_{n-\ell-1}(\rho),\quad \rho = \frac{2r}{na_0}",
        r"E_n = -\frac{R_y}{n^2},\ R_y = 13.6057\ \text{eV},\qquad \langle r\rangle = \frac{a_0}{2}\left[3n^2-\ell(\ell+1)\right]",
    ]
    assumptions = [
        t("Atome d'hydrogène non relativiste, noyau infiniment lourd (masse réduite ignorée), sans spin ni structure fine.",
          "Non-relativistic hydrogen atom, infinitely heavy nucleus (reduced mass ignored), no spin or fine structure."),
        t("Harmoniques sphériques réelles (orbitales p_x, d_xy, …) ; couleur = signe de ψ.",
          "Real spherical harmonics (p_x, d_xy, … orbitals); colour = sign of ψ."),
        t("Points tirés par CDF inverse en r et par rejet en (θ, φ) : densité exacte à la statistique près.",
          "Points drawn by inverse CDF in r and rejection in (θ, φ): exact density up to sampling noise."),
    ]
    explanation = t(
        "Chaque point est un tirage indépendant de la densité de probabilité $|\\psi_{n\\ell m}|^2$ : le nuage *est* la "
        "distribution de position de l'électron. Le nombre de nœuds radiaux vaut $n-\\ell-1$ et le nombre de plans "
        "nodaux angulaires $\\ell$. Les contrôles vérifient la normalisation, $\\langle r\\rangle$ analytique et la "
        "moyenne échantillonnée (± erreur standard).",
        "Each point is an independent draw from the probability density $|\\psi_{n\\ell m}|^2$: the cloud *is* the "
        "electron position distribution. There are $n-\\ell-1$ radial nodes and $\\ell$ angular nodal planes. Checks "
        "verify normalisation, the analytic $\\langle r\\rangle$ and the sampled mean (± standard error).")
    params = [
        Param("n", t("Nombre quantique principal n", "Principal quantum number n"), 3, kind="int", min=1, max=6),
        Param("l", t("Nombre quantique orbital ℓ", "Orbital quantum number ℓ"), 2, kind="int", min=0, max=5),
        Param("m", t("Nombre quantique magnétique m (réel)", "Magnetic quantum number m (real)"), 0, kind="int", min=-5, max=5),
        Param("n_points", t("Nombre de points", "Number of points"), 6000, kind="int", min=100, max=30000),
    ]
    references = ["C. Cohen-Tannoudji, B. Diu, F. Laloë, Mécanique quantique, ch. VII (Hermann, 1973)",
                  "H. A. Bethe, E. E. Salpeter, Quantum Mechanics of One- and Two-Electron Atoms (Springer, 1957)"]
    stochastic = True
    tags = ["orbital", "3d", "hydrogen"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        n, l, m, N = p["n"], p["l"], p["m"], p["n_points"]
        if l >= n:
            raise ParamError("ℓ doit vérifier ℓ < n")
        if abs(m) > l:
            raise ParamError("|m| doit vérifier |m| ≤ ℓ")
        rmax = 2 * n * (n + 8) * A0
        r = np.linspace(0, rmax, 20001)
        P = (radial_R(n, l, r) * r) ** 2
        norm = float(np.trapezoid(P, r))
        rmean_num = float(np.trapezoid(r * P, r))
        rmean_th = A0 / 2 * (3 * n * n - l * (l + 1))
        res.check(t("Normalisation ∫R²r²dr = 1", "Normalisation ∫R²r²dr = 1"), norm, 1.0, tol=1e-6, mode="abs")
        res.check(t("⟨r⟩ numérique vs analytique", "Numerical ⟨r⟩ vs analytic"), rmean_num, rmean_th, tol=1e-6, mode="rel",
                  unit="Å", reference_label="(a₀/2)[3n²−ℓ(ℓ+1)]")
        # tirage de r par CDF inverse
        cdf = np.concatenate([[0], np.cumsum(0.5 * (P[1:] + P[:-1]) * np.diff(r))])
        cdf /= cdf[-1]
        rs = np.interp(rng.random(N), cdf, r)
        # tirage angulaire par rejet sur |Y|²
        th_g, ph_g = np.meshgrid(np.linspace(0, math.pi, 181), np.linspace(0, 2 * math.pi, 361), indexing="ij")
        ymax = float(np.max(real_ylm(l, m, th_g, ph_g) ** 2)) * 1.05
        th_s = np.empty(N)
        ph_s = np.empty(N)
        filled = 0
        while filled < N:
            k = (N - filled) * 4 + 64
            ct = rng.uniform(-1, 1, k)
            ph = rng.uniform(0, 2 * math.pi, k)
            th = np.arccos(ct)
            acc = rng.random(k) * ymax < real_ylm(l, m, th, ph) ** 2
            take = np.flatnonzero(acc)[: N - filled]
            th_s[filled:filled + len(take)] = th[take]
            ph_s[filled:filled + len(take)] = ph[take]
            filled += len(take)
        xyz = np.stack([rs * np.sin(th_s) * np.cos(ph_s), rs * np.sin(th_s) * np.sin(ph_s), rs * np.cos(th_s)], axis=1)
        sign = np.sign(radial_R(n, l, rs) * real_ylm(l, m, th_s, ph_s))
        sign[sign == 0] = 1
        rbar = float(rs.mean())
        sem = float(rs.std(ddof=1) / math.sqrt(N))
        res.check(t("⟨r⟩ échantillonné vs analytique (5σ)", "Sampled ⟨r⟩ vs analytic (5σ)"), rbar, rmean_th, tol=5 * sem, mode="abs",
                  unit="Å")
        r2_th = n * n * A0**2 / 2 * (5 * n * n + 1 - 3 * l * (l + 1))
        res.scalar("E_n", -RY_EV / n**2, "eV", t("Énergie E_n", "Energy E_n"))
        res.scalar("r_mean", rmean_th, "Å", t("⟨r⟩ analytique", "Analytic ⟨r⟩"))
        res.scalar("r_rms", math.sqrt(r2_th), "Å", t("√⟨r²⟩ analytique", "Analytic √⟨r²⟩"))
        res.scalar("r_mean_sampled", rbar, "Å", t("⟨r⟩ échantillonné", "Sampled ⟨r⟩"), sem)
        res.scalar("radial_nodes", n - l - 1, "", t("Nœuds radiaux", "Radial nodes"))
        res.scalar("angular_nodes", l, "", t("Nœuds angulaires", "Angular nodes"))
        res.error(t("Erreur standard de ⟨r⟩ échantillonné", "Standard error of sampled ⟨r⟩"), sem, t("σ_r/√N", "σ_r/√N"))
        rcut = float(np.interp(0.999, cdf, r))
        hist, edges = np.histogram(rs, bins=80, range=(0, rcut), density=True)
        mask = r <= rcut
        step = max(1, int(mask.sum() / 600))
        res.plot("radial", t("Densité radiale P(r) = r²R²", "Radial density P(r) = r²R²"), "r [Å]", "P(r) [1/Å]",
                 [{"name": "exact", "x": r[mask][::step].tolist(), "y": P[mask][::step].tolist(), "mode": "lines"},
                  {"name": f"{N} points", "x": (0.5 * (edges[1:] + edges[:-1])).tolist(), "y": hist.tolist(), "type": "bar"}])
        name = f"{n}{ORBITAL_NAMES.get(l, '?')} (m={m})"
        res.field_("orbital", "points3d", t(f"Orbitale {name}", f"Orbital {name}"),
                   {"points": np.round(xyz, 4).tolist(), "values": sign.astype(int).tolist(), "size": 0.06 * n,
                    "unit": "Å", "colormap": "diverging", "label": name})
        levels = [[k, -RY_EV / k**2] for k in range(1, 7)]
        res.table("levels", t("Niveaux d'énergie de l'hydrogène", "Hydrogen energy levels"), ["n", "E_n [eV]"], levels)


# =========================================================================== 9. cristaux
LATTICES: dict[str, dict[str, Any]] = {
    # cell : vecteurs de la maille (unités de a) ; basis : positions fractionnaires ; species
    "sc": {"cell": np.eye(3), "basis": [[0, 0, 0]], "nn": 1.0, "z": 6, "pf": math.pi / 6},
    "bcc": {"cell": np.eye(3), "basis": [[0, 0, 0], [.5, .5, .5]], "nn": math.sqrt(3) / 2, "z": 8, "pf": math.pi * math.sqrt(3) / 8},
    "fcc": {"cell": np.eye(3), "basis": [[0, 0, 0], [.5, .5, 0], [.5, 0, .5], [0, .5, .5]], "nn": 1 / math.sqrt(2), "z": 12,
            "pf": math.pi * math.sqrt(2) / 6},
    "diamond": {"cell": np.eye(3), "basis": [[0, 0, 0], [.5, .5, 0], [.5, 0, .5], [0, .5, .5],
                                              [.25, .25, .25], [.75, .75, .25], [.75, .25, .75], [.25, .75, .75]],
                "nn": math.sqrt(3) / 4, "z": 4, "pf": math.pi * math.sqrt(3) / 16},
    "nacl": {"cell": np.eye(3), "basis": [[0, 0, 0], [.5, .5, 0], [.5, 0, .5], [0, .5, .5],
                                           [.5, 0, 0], [0, .5, 0], [0, 0, .5], [.5, .5, .5]],
             "species": [0, 0, 0, 0, 1, 1, 1, 1], "nn": 0.5, "z": 6, "pf": None},
    "hcp": {"cell": np.array([[1, 0, 0], [0.5, math.sqrt(3) / 2, 0], [0, 0, math.sqrt(8 / 3)]]),
            "basis": [[0, 0, 0], [1 / 3, 1 / 3, 0.5]], "nn": 1.0, "z": 12, "pf": math.pi / (3 * math.sqrt(2))},
    "graphene": {"cell": np.array([[1, 0, 0], [0.5, math.sqrt(3) / 2, 0], [0, 0, 1]]),
                 "basis": [[1 / 3, 1 / 3, 0], [2 / 3, 2 / 3, 0]], "nn": 1 / math.sqrt(3), "z": 3, "pf": None, "2d": True},
}
DEFAULT_A = {"sc": 3.35, "bcc": 2.8665, "fcc": 3.6149, "diamond": 5.431, "nacl": 5.640, "hcp": 3.209, "graphene": 2.46}
CU_KALPHA = 1.5406  # Å


def build_lattice(kind: str, a: float, ncell: int) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    spec = LATTICES[kind]
    cell = spec["cell"] * a
    basis = np.array(spec["basis"], dtype=float)
    species = np.array(spec.get("species", [0] * len(basis)))
    nz = 1 if spec.get("2d") else ncell
    pts, sp = [], []
    for i in range(ncell):
        for j in range(ncell):
            for k in range(nz):
                for b, s in zip(basis, species):
                    pts.append((np.array([i, j, k]) + b) @ cell)
                    sp.append(s)
    return np.array(pts), np.array(sp), spec


def periodic_neighbours(kind: str, a: float) -> tuple[float, int]:
    """Distance et coordinence des premiers voisins d'un atome, réseau périodique (3×3×3 mailles)."""
    pts, _, spec = build_lattice(kind, a, 5)
    cell = spec["cell"] * a
    nz = 0 if spec.get("2d") else 2
    centre = (np.array([2, 2, nz]) + np.array(spec["basis"][0])) @ cell
    d = np.linalg.norm(pts - centre, axis=1)
    d = d[d > 1e-9]
    dmin = float(d.min())
    z = int(np.sum(d < dmin * (1 + 1e-6)))
    return dmin, z


def xrd_peaks(kind: str, a: float, wavelength: float = CU_KALPHA, hmax: int = 4) -> list[list[Any]]:
    """Pics de Bragg des réseaux cubiques/hexagonaux : |F|², multiplicité, 2θ, intensité relative (facteur LP)."""
    spec = LATTICES[kind]
    if spec.get("2d"):
        return []
    basis = np.array(spec["basis"], dtype=float)
    # facteurs de forme ~ numéro atomique à θ=0 (Na=11, Cl=17) ; atomes identiques sinon
    fs = np.array([11.0 if s == 0 else 17.0 for s in spec.get("species", [])]) if "species" in spec else np.ones(len(basis))
    peaks: dict[tuple[str, float], list[Any]] = {}
    rng_h = range(-hmax, hmax + 1)
    for h in rng_h:
        for k in rng_h:
            for l in rng_h:
                if h == k == l == 0:
                    continue
                if kind == "hcp":
                    c = a * math.sqrt(8 / 3)
                    inv_d2 = 4 / 3 * (h * h + h * k + k * k) / a**2 + l * l / c**2
                else:
                    inv_d2 = (h * h + k * k + l * l) / a**2
                d = 1 / math.sqrt(inv_d2)
                s = wavelength / (2 * d)
                if s >= 1:
                    continue
                F = np.sum(fs * np.exp(2j * math.pi * (basis @ np.array([h, k, l]))))
                F2 = float(abs(F) ** 2)
                if F2 < 1e-8:
                    continue
                key = (f"{round(d, 6)}", round(F2, 6))
                if key not in peaks:
                    th = math.asin(s)
                    lp = (1 + math.cos(2 * th) ** 2) / (math.sin(th) ** 2 * math.cos(th))
                    hkl = tuple(sorted((abs(h), abs(k), abs(l)), reverse=True)) if kind != "hcp" else (abs(h), abs(k), abs(l))
                    peaks[key] = [hkl, d, math.degrees(2 * th), F2, 0, lp]
                peaks[key][4] += 1
    rows = sorted(peaks.values(), key=lambda r: r[2])
    if not rows:
        return []
    Imax = max(r[3] * r[4] * r[5] for r in rows)
    return [["".join(str(v) for v in r[0]), r[1], r[2], r[3], r[4], 100 * r[3] * r[4] * r[5] / Imax] for r in rows[:15]]


@register
class CrystalLattice(Simulation):
    id = "crystal-lattice"
    domain = "classical"
    title = t("Réseaux cristallins et diffraction X", "Crystal lattices and X-ray diffraction")
    summary = t("SC, CC, CFC, diamant, HC, NaCl, graphène : voisins, coordinence, compacité, pics de Bragg (Cu Kα).",
                "SC, BCC, FCC, diamond, HCP, NaCl, graphene: neighbours, coordination, packing, Bragg peaks (Cu Kα).")
    equations = [
        r"\vec R = n_1\vec a_1 + n_2\vec a_2 + n_3\vec a_3 + \vec\tau_j",
        r"F_{hk\ell} = \sum_j f_j\,e^{2\pi i(hx_j+ky_j+\ell z_j)},\qquad I\propto |F_{hk\ell}|^2\,m_{hk\ell}\,\frac{1+\cos^22\theta}{\sin^2\theta\cos\theta}",
        r"\lambda = 2d_{hk\ell}\sin\theta,\qquad d_{hk\ell}^{\text{cub.}} = \frac{a}{\sqrt{h^2+k^2+\ell^2}}",
    ]
    assumptions = [
        t("Cristal parfait, sans agitation thermique (pas de facteur de Debye–Waller).", "Perfect crystal, no thermal motion (no Debye–Waller factor)."),
        t("Facteurs de forme atomiques constants (f = Z pour NaCl, f = 1 sinon) : intensités relatives indicatives.",
          "Constant atomic form factors (f = Z for NaCl, f = 1 otherwise): relative intensities are indicative."),
        t("HC : rapport c/a idéal √(8/3).", "HCP: ideal c/a ratio √(8/3)."),
    ]
    explanation = t(
        "Le réseau est construit à partir des vecteurs de maille et du motif. La distance et la coordinence des premiers "
        "voisins sont mesurées sur le réseau périodique et comparées aux valeurs géométriques exactes. Le facteur de "
        "structure produit les règles d'extinction (CFC : $h,k,\\ell$ de même parité ; CC : $h+k+\\ell$ pair ; diamant : "
        "en plus $h+k+\\ell \\neq 4n+2$).",
        "The lattice is built from cell vectors and basis. Nearest-neighbour distance and coordination are measured on "
        "the periodic lattice and compared with exact geometric values. The structure factor produces the extinction "
        "rules (FCC: $h,k,\\ell$ unmixed; BCC: $h+k+\\ell$ even; diamond: additionally $h+k+\\ell \\neq 4n+2$).")
    params = [
        Param("lattice", t("Réseau", "Lattice"), "fcc", kind="choice", choices=list(LATTICES)),
        Param("a", t("Paramètre de maille a (0 = valeur typique)", "Lattice constant a (0 = typical value)"), 0.0, unit="Å",
              min=0.0, max=20.0, step=0.001),
        Param("cells", t("Mailles par direction", "Cells per direction"), 3, kind="int", min=1, max=8),
        Param("wavelength", t("Longueur d'onde X", "X-ray wavelength"), CU_KALPHA, unit="Å", min=0.1, max=5.0, step=0.0001),
    ]
    references = ["N. W. Ashcroft, N. D. Mermin, Solid State Physics (Saunders, 1976)",
                  "C. Kittel, Introduction to Solid State Physics, 8th ed. (Wiley, 2005)",
                  "B. D. Cullity, S. R. Stock, Elements of X-Ray Diffraction, 3rd ed. (Prentice Hall, 2001)"]
    tags = ["crystal", "3d", "diffraction"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        kind = p["lattice"]
        a = p["a"] if p["a"] > 0 else DEFAULT_A[kind]
        pts, sp, spec = build_lattice(kind, a, p["cells"])
        dnn, z = periodic_neighbours(kind, a)
        res.check(t("Distance aux premiers voisins", "Nearest-neighbour distance"), dnn, spec["nn"] * a, tol=1e-9, mode="rel",
                  unit="Å", reference_label="géométrie / geometry")
        res.check(t("Coordinence", "Coordination number"), z, spec["z"], tol=0, mode="abs")
        res.scalar("d_nn", dnn, "Å", t("Distance premiers voisins", "Nearest-neighbour distance"))
        res.scalar("z", z, "", t("Coordinence", "Coordination number"))
        res.scalar("a", a, "Å", t("Paramètre de maille", "Lattice constant"))
        cell = spec["cell"] * a
        nb = len(spec["basis"])
        if spec.get("2d"):
            area = float(np.linalg.norm(np.cross(cell[0], cell[1])))
            res.scalar("density2d", nb / area, "atomes/Å²", t("Densité surfacique", "Areal density"))
        else:
            vol = float(abs(np.linalg.det(cell)))
            res.scalar("density", nb / vol, "atomes/Å³", t("Densité atomique", "Atomic density"))
            if spec["pf"] is not None:
                pf = nb * 4 / 3 * math.pi * (dnn / 2) ** 3 / vol
                res.scalar("packing", pf, "", t("Compacité (sphères dures)", "Packing fraction (hard spheres)"))
                res.check(t("Compacité vs valeur exacte", "Packing fraction vs exact value"), pf, spec["pf"], tol=1e-9, mode="rel")
        tree = cKDTree(pts)
        bonds = sorted(tree.query_pairs(dnn * (1 + 1e-3)))
        res.scalar("n_atoms", len(pts), "", t("Atomes affichés", "Atoms shown"))
        res.field_("crystal", "points3d", t(f"Réseau {kind.upper()}", f"{kind.upper()} lattice"),
                   {"points": np.round(pts, 5).tolist(), "values": sp.tolist(), "bonds": [list(b) for b in bonds],
                    "size": 0.18 * dnn, "unit": "Å", "colormap": "species",
                    "species_names": ["Na", "Cl"] if kind == "nacl" else None})
        rows = xrd_peaks(kind, a, p["wavelength"])
        if rows:
            res.table("xrd", t("Pics de diffraction (Bragg)", "Diffraction peaks (Bragg)"),
                      ["hkl", "d [Å]", "2θ [°]", "|F|²", "multiplicité / multiplicity", "I_rel [%]"], rows)
            res.plot("xrd", t(f"Diagramme de poudre (λ = {p['wavelength']} Å)", f"Powder pattern (λ = {p['wavelength']} Å)"),
                     "2θ [°]", "I_rel [%]",
                     [{"name": "Bragg", "x": [r[2] for r in rows], "y": [r[5] for r in rows], "type": "bar",
                       "text": [r[0] for r in rows]}])
        else:
            res.note(t("Graphène : structure 2D, pas de diagramme de poudre 3D.", "Graphene: 2D structure, no 3D powder pattern."))
        res.error(t("Tolérance de détection des liaisons", "Bond detection tolerance"), 1e-3 * dnn, t("d < d_nn (1 + 10⁻³)", "d < d_nn (1 + 10⁻³)"))


# =========================================================================== 10. Ising 3D
def ising3d_metropolis(L: int, T: float, J: float, n_equil: int, n_meas: int, rng: np.random.Generator,
                       init: str = "random") -> dict[str, Any]:
    if L % 2:
        raise ParamError("L doit être pair (damier)")
    s = np.ones((L, L, L), dtype=np.int8) if init == "up" else rng.choice(np.array([-1, 1], dtype=np.int8), size=(L, L, L))
    ii, jj, kk = np.indices((L, L, L))
    masks = [((ii + jj + kk) % 2 == c) for c in (0, 1)]
    beta = 1 / T
    N = L**3

    def nb(sv: np.ndarray) -> np.ndarray:
        x = sv.astype(np.int32)
        return sum(np.roll(x, d, ax) for ax in range(3) for d in (1, -1))

    def energy(sv: np.ndarray) -> float:
        x = sv.astype(np.int32)
        return float(-J * np.sum(x * (np.roll(x, 1, 0) + np.roll(x, 1, 1) + np.roll(x, 1, 2))))

    E, M = np.empty(n_meas), np.empty(n_meas)
    for sweep in range(n_equil + n_meas):
        for msk in masks:
            dE = 2.0 * J * s * nb(s)
            flip = msk & ((dE <= 0) | (rng.random(s.shape) < np.exp(-beta * np.clip(dE, 0, None))))
            s[flip] *= -1
        if sweep >= n_equil:
            E[sweep - n_equil] = energy(s)
            M[sweep - n_equil] = s.sum()
    e = E / N
    return {"s": s, "e": float(e.mean()), "e_err": blocking_error(e), "m": float(np.mean(np.abs(M)) / N),
            "m_err": blocking_error(np.abs(M) / N), "E": E, "M": M,
            "C": float(beta**2 * E.var() / N), "chi": float(beta * (np.mean(M**2) - np.mean(np.abs(M)) ** 2) / N)}


TC_3D = 4.5115  # Ferrenberg & Landau (1991)


@register
class SpinConfiguration3D(Simulation):
    id = "spin-configuration-3d"
    domain = "statistical"
    title = t("Configuration de spins 3D (Ising cubique)", "3D spin configuration (cubic Ising)")
    summary = t("Metropolis sur un cube L³ : domaines magnétiques visualisés en 3D, énergie et aimantation.",
                "Metropolis on an L³ cube: magnetic domains visualised in 3D, energy and magnetisation.")
    equations = [
        r"H = -J\sum_{\langle i,j\rangle}s_is_j,\quad z=6",
        r"e(T\to0) \simeq -3J + 12J\,e^{-12J/k_BT},\qquad k_BT_c/J \approx 4.5115",
    ]
    assumptions = [
        t("Réseau cubique simple L×L×L périodique, L pair, k_B = 1, h = 0.", "Periodic L×L×L simple cubic lattice, even L, k_B = 1, h = 0."),
        t("T_c 3D n'a pas de solution exacte : la valeur citée est numérique (Monte-Carlo haute précision).",
          "The 3D T_c has no exact solution: the quoted value is numerical (high-precision Monte Carlo)."),
    ]
    explanation = t(
        "À basse température, les spins forment un domaine ordonné ; la première excitation (retournement d'un spin isolé) "
        "coûte $12J$, d'où le développement de basse température utilisé comme contrôle. Au voisinage de "
        "$T_c\\approx4{,}51\\,J/k_B$ les domaines fluctuent à toutes les échelles. Contrôle à haute température : "
        "$\\langle s_is_j\\rangle \\approx \\tanh(\\beta J)$ au premier ordre.",
        "At low temperature spins form an ordered domain; the first excitation (one isolated flipped spin) costs $12J$, "
        "hence the low-temperature expansion used as a check. Near $T_c\\approx4.51\\,J/k_B$ domains fluctuate on all "
        "scales. High-temperature check: $\\langle s_is_j\\rangle \\approx \\tanh(\\beta J)$ at first order.")
    params = [
        Param("L", t("Taille L", "Size L"), 10, kind="int", min=4, max=16, step=2),
        Param("T", t("Température", "Temperature"), 4.0, unit="J/k_B", min=0.2, max=50.0, step=0.01),
        Param("J", t("Couplage J", "Coupling J"), 1.0, unit="J", min=0.1, max=2.0, step=0.1),
        Param("n_equil", t("Balayages de thermalisation", "Equilibration sweeps"), 300, kind="int", min=0, max=5000),
        Param("n_meas", t("Balayages de mesure", "Measurement sweeps"), 600, kind="int", min=20, max=10000),
    ]
    references = ["A. M. Ferrenberg, D. P. Landau, Phys. Rev. B 44, 5081 (1991)",
                  "M. E. J. Newman, G. T. Barkema, Monte Carlo Methods in Statistical Physics (OUP, 1999)"]
    stochastic = True
    tags = ["monte-carlo", "3d", "ising"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        L, T, J = p["L"], p["T"], p["J"]
        if L % 2:
            raise ParamError("L doit être pair")
        if L**3 * (p["n_equil"] + p["n_meas"]) > 2e7:
            raise ParamError("budget dépassé : L³·(n_equil+n_meas) ≤ 2·10⁷")
        Tr = T / J
        r = ising3d_metropolis(L, T, J, p["n_equil"], p["n_meas"], rng, init="up" if Tr < TC_3D else "random")
        res.scalar("e", r["e"], "J", t("Énergie par spin", "Energy per spin"), r["e_err"])
        res.scalar("m", r["m"], "", t("Aimantation ⟨|m|⟩", "Magnetisation ⟨|m|⟩"), r["m_err"])
        res.scalar("C", r["C"], "k_B", t("Capacité thermique par spin", "Heat capacity per spin"))
        res.scalar("chi", r["chi"], "1/J", t("Susceptibilité par spin", "Susceptibility per spin"))
        res.scalar("Tc", TC_3D * J, "J/k_B", t("T_c (Ferrenberg–Landau 1991)", "T_c (Ferrenberg–Landau 1991)"))
        if Tr <= 2.5:
            e_ref = -3 * J + 12 * J * math.exp(-12 / Tr)
            res.check(t("e vs développement basse température", "e vs low-temperature expansion"), r["e"], e_ref,
                      tol=4 * r["e_err"] + 50 * J * math.exp(-20 / Tr) + 1e-4, mode="abs", unit="J",
                      reference_label="−3J + 12J e^{−12J/T}")
        elif Tr >= 12:
            tb = math.tanh(1 / Tr)
            e_ref = -3 * J * tb
            res.check(t("e vs développement haute température", "e vs high-temperature expansion"), r["e"], e_ref,
                      tol=4 * r["e_err"] + 3 * J * 6 * tb**3, mode="abs", unit="J", reference_label="−3J tanh(βJ)")
        else:
            res.note(t("Régime intermédiaire : pas de solution analytique ; seule l'erreur statistique est fournie.",
                       "Intermediate regime: no analytic solution; only the statistical error is provided."))
        res.error(t("Erreur statistique sur e (blocs)", "Statistical error on e (blocking)"), r["e_err"], t("20 blocs", "20 blocks"))
        N = L**3
        idx = np.arange(p["n_meas"])
        res.plot("timeseries", t("Séries temporelles", "Time series"), "balayage / sweep", "valeur / value",
                 [{"name": "e", "x": idx.tolist(), "y": (r["E"] / N).tolist(), "mode": "lines"},
                  {"name": "m", "x": idx.tolist(), "y": (r["M"] / N).tolist(), "mode": "lines"}])
        pts = np.argwhere(np.ones((L, L, L), dtype=bool)).astype(float) - (L - 1) / 2
        res.field_("spins3d", "points3d", t("Spins (bleu ↑, rouge ↓)", "Spins (blue ↑, red ↓)"),
                   {"points": pts.tolist(), "values": r["s"].ravel().astype(int).tolist(), "size": 0.45, "unit": "a",
                    "colormap": "spins", "box": L})
