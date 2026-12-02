"""Physique quantique : équation de Schrödinger stationnaire 1D (différences finies)."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.linalg import eigh_tridiagonal

from app.core.i18n import t
from app.sim.base import Param, ParamError, Result, Simulation, register
from app.sim.safe_expr import compile_expression

# Constantes CODATA 2018 (exactes ou recommandées)
HBAR = 1.054571817e-34      # J·s
M_E = 9.1093837015e-31      # kg
EV = 1.602176634e-19        # J
NM = 1e-9
# ħ²/(2 m_e) en eV·nm²
HB2M = HBAR**2 / (2 * M_E) / EV / NM**2   # ≈ 0.0380998 eV·nm²


def build_potential(kind: str, x: np.ndarray, p: dict[str, Any]) -> np.ndarray:
    a, V0 = p["width"], p["V0"]
    if kind == "infinite_well":
        return np.zeros_like(x)  # murs infinis = bords de la grille (Dirichlet)
    if kind == "finite_well":
        return np.where(np.abs(x) <= a / 2, -V0, 0.0)
    if kind == "harmonic":
        # V = ½ m ω² x²  avec ħω en eV  →  V = (ħω)² x² / (4·ħ²/2m)
        hw = p["hbar_omega"]
        return hw**2 * x**2 / (4 * HB2M)
    if kind == "double_well":
        # V = V0 [(x/a)² − 1]²  (puits en ±a)
        return V0 * ((x / a) ** 2 - 1.0) ** 2
    if kind == "barrier":
        return np.where(np.abs(x) <= a / 2, V0, 0.0)
    if kind == "custom":
        f = compile_expression(p["expr"], ("x",))
        V = np.asarray(f(x=x), dtype=float) * np.ones_like(x)
        if not np.all(np.isfinite(V)):
            raise ParamError("V(x) non fini sur la grille")
        return V
    raise ParamError(f"potentiel inconnu : {kind}")


def solve_fd(V: np.ndarray, dx: float, k: int) -> tuple[np.ndarray, np.ndarray]:
    """H = -ħ²/2m d²/dx² + V, schéma centré d'ordre 2, Dirichlet ψ=0 aux bords."""
    n = len(V)
    c = HB2M / dx**2
    d = 2 * c + V
    e = -c * np.ones(n - 1)
    k = min(k, n)
    E, psi = eigh_tridiagonal(d, e, select="i", select_range=(0, k - 1))
    psi = psi / np.sqrt(dx)  # normalisation ∫|ψ|² dx = 1
    # convention de signe : premier lobe positif
    for j in range(psi.shape[1]):
        i0 = int(np.argmax(np.abs(psi[:, j]) > 1e-3 * np.abs(psi[:, j]).max()))
        if psi[i0, j] < 0:
            psi[:, j] *= -1
    return E, psi


def finite_well_exact(V0: float, a: float, n: int) -> list[float]:
    """Niveaux liés exacts du puits fini (profondeur V0, largeur a), E mesurée depuis le bas (−V0).

    Équations transcendantes : ξ tan ξ = η (pair), −ξ cot ξ = η (impair), ξ²+η² = R²,
    ξ = k a/2, R² = V0 a² /(4 ħ²/2m)."""
    from scipy.optimize import brentq
    R = math.sqrt(V0 * a * a / (4 * HB2M))
    roots = []
    m = 0
    while True:
        lo, hi = m * math.pi / 2 + 1e-12, min((m + 1) * math.pi / 2 - 1e-12, R)
        if lo >= R:
            break
        if m % 2 == 0:
            f = lambda xi: xi * math.tan(xi) - math.sqrt(max(R * R - xi * xi, 0.0))  # noqa: E731
        else:
            f = lambda xi: -xi / math.tan(xi) - math.sqrt(max(R * R - xi * xi, 0.0))  # noqa: E731
        try:
            if f(lo) * f(hi) < 0:
                roots.append(brentq(f, lo, hi, xtol=1e-14))
        except ValueError:
            pass
        m += 1
        if len(roots) >= n:
            break
    # E = ħ²k²/2m − V0 = 4 HB2M ξ²/a² − V0
    return [4 * HB2M * xi**2 / a**2 - V0 for xi in roots]


@register
class SchrodingerStationary(Simulation):
    id = "schrodinger-1d"
    domain = "quantum"
    title = t("Équation de Schrödinger stationnaire 1D", "1D time-independent Schrödinger equation")
    summary = t("États propres et niveaux d'énergie d'un électron dans un potentiel 1D (puits, oscillateur, barrière, potentiel libre).",
                "Eigenstates and energy levels of an electron in a 1D potential (wells, oscillator, barrier, custom).")
    equations = [
        r"-\frac{\hbar^2}{2m_e}\frac{d^2\psi}{dx^2} + V(x)\psi = E\psi",
        r"\frac{d^2\psi}{dx^2}\Big|_i \approx \frac{\psi_{i+1}-2\psi_i+\psi_{i-1}}{\Delta x^2} + O(\Delta x^2)",
        r"E_n^{\text{puits infini}} = \frac{n^2\pi^2\hbar^2}{2m_eL^2},\qquad E_n^{\text{osc.}} = \hbar\omega\left(n+\tfrac12\right)",
    ]
    assumptions = [
        t("Particule : électron (m = mₑ), non relativiste, sans spin.", "Particle: electron (m = mₑ), non-relativistic, spinless."),
        t("Domaine [−L/2, L/2] avec ψ = 0 aux bords (murs infinis).", "Domain [−L/2, L/2] with ψ = 0 at the edges (hard walls)."),
        t("Différences finies centrées d'ordre 2 ; erreur sur E en O(Δx²).", "Second-order centred finite differences; error on E is O(Δx²)."),
        t("Pour un puits fini/oscillateur, le domaine doit être grand devant l'extension des états liés.", "For finite wells/oscillators the domain must be large compared to the bound states."),
    ]
    explanation = t(
        "On discrétise le hamiltonien sur une grille uniforme : il devient une matrice tridiagonale "
        "symétrique dont on calcule les plus petites valeurs propres (LAPACK `stemr`). Les énergies sont "
        "en eV et les longueurs en nm, avec $\\hbar^2/2m_e = 0{,}0381$ eV·nm². L'erreur de discrétisation "
        "est estimée par extrapolation de Richardson (calcul à $N$ et $N/2$ points). Pour le puits infini et "
        "l'oscillateur harmonique, les énergies sont comparées aux formules exactes ; pour le puits fini, "
        "aux racines des équations transcendantes.",
        "The Hamiltonian is discretised on a uniform grid into a symmetric tridiagonal matrix whose lowest "
        "eigenvalues are computed (LAPACK `stemr`). Energies are in eV and lengths in nm, with "
        "$\\hbar^2/2m_e = 0.0381$ eV·nm². Discretisation error is estimated by Richardson extrapolation "
        "($N$ vs $N/2$ points). Infinite-well and harmonic-oscillator energies are compared with exact "
        "formulas; finite-well energies with the roots of the transcendental equations.")
    params = [
        Param("potential", t("Potentiel", "Potential"), "harmonic", kind="choice",
              choices=["infinite_well", "finite_well", "harmonic", "double_well", "barrier", "custom"]),
        Param("L", t("Taille du domaine L", "Domain size L"), 10.0, unit="nm", min=0.1, max=200.0, step=0.1),
        Param("width", t("Largeur a", "Width a"), 2.0, unit="nm", min=0.01, max=100.0, step=0.01),
        Param("V0", t("Hauteur/profondeur V₀", "Height/depth V₀"), 0.5, unit="eV", min=0.0, max=100.0, step=0.01),
        Param("hbar_omega", t("Énergie ħω (oscillateur)", "Energy ħω (oscillator)"), 0.1, unit="eV", min=1e-4, max=10.0, step=0.001),
        Param("expr", t("V(x) personnalisé [eV], x en nm", "Custom V(x) [eV], x in nm"), "0.05*x**2", kind="str"),
        Param("N", t("Points de grille", "Grid points"), 2000, kind="int", min=50, max=20000),
        Param("n_states", t("Nombre d'états", "Number of states"), 6, kind="int", min=1, max=40),
    ]
    references = ["D. J. Griffiths, Introduction to Quantum Mechanics, 3rd ed. (CUP, 2018)",
                  "C. Cohen-Tannoudji, B. Diu, F. Laloë, Mécanique quantique (Hermann, 1973)"]
    tags = ["eigenproblem", "finite-differences"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        kind, L, N, k = p["potential"], p["L"], p["N"], p["n_states"]
        if len(p["expr"]) > 200:
            raise ParamError("expression trop longue")
        x = np.linspace(-L / 2, L / 2, N + 2)[1:-1]
        dx = x[1] - x[0]
        V = build_potential(kind, x, p)
        E, psi = solve_fd(V, dx, k)
        # Richardson : grille 2× plus grossière (même domaine)
        x2 = np.linspace(-L / 2, L / 2, N // 2 + 2)[1:-1]
        E2, _ = solve_fd(build_potential(kind, x2, p), x2[1] - x2[0], k)
        dx2 = x2[1] - x2[0]
        # E(h) = E* + c h²  →  E* = (E(h) dx2² − E(h2) dx²)/(dx2² − dx²)
        E_rich = (E * dx2**2 - E2 * dx**2) / (dx2**2 - dx**2)
        err = np.abs(E - E_rich)

        exact: list[float] | None = None
        ref_label = ""
        if kind == "infinite_well":
            exact = [(n + 1) ** 2 * math.pi**2 * HB2M / L**2 for n in range(k)]
            ref_label = "n²π²ħ²/2mL²"
        elif kind == "harmonic":
            exact = [p["hbar_omega"] * (n + 0.5) for n in range(k)]
            ref_label = "ħω(n+½)"
            # validité : extension des états ≪ L
            x_cl = math.sqrt(2 * (k + 0.5) * p["hbar_omega"] / (p["hbar_omega"] ** 2 / (4 * HB2M) * 2))
            if x_cl > 0.4 * L:
                res.note(t("Attention : les états élevés touchent les bords du domaine ; augmenter L.",
                           "Warning: high states reach the domain edges; increase L."))
        elif kind == "finite_well":
            ex = finite_well_exact(p["V0"], p["width"], k)
            if ex:
                exact = ex
                ref_label = "transcendental eq."
        rows = []
        for n in range(len(E)):
            row = [n, float(E[n]), float(E_rich[n]), float(err[n])]
            if exact is not None and n < len(exact):
                row += [exact[n], abs(E[n] - exact[n])]
            rows.append(row)
        cols = ["n", "E [eV]", "E_Richardson [eV]", "|E−E_R| [eV]"] + (["E_exact [eV]", "|E−E_exact| [eV]"] if exact else [])
        res.table("levels", t("Niveaux d'énergie", "Energy levels"), cols, rows)
        for n in range(min(len(E), 3)):
            res.scalar(f"E{n}", float(E[n]), "eV", t(f"Énergie E{n}", f"Energy E{n}"), float(err[n]))
        if exact:
            for n in range(min(len(E), len(exact), 3)):
                tol = max(5 * float(err[n]), 1e-6 * abs(exact[n]) + 1e-9)
                if kind == "finite_well":
                    # La boîte finie L tronque les queues évanescentes : on ajoute une tolérance relative
                    tol = max(tol, 1e-3 * abs(exact[n]))
                res.check(t(f"E{n} vs solution exacte", f"E{n} vs exact solution"), float(E[n]), exact[n],
                          tol=tol, mode="abs", unit="eV", reference_label=ref_label)
        # Normalisation et orthogonalité
        S = psi.T @ psi * dx
        ortho = float(np.max(np.abs(S - np.eye(S.shape[0]))))
        res.check(t("Orthonormalité ⟨ψm|ψn⟩ = δmn", "Orthonormality ⟨ψm|ψn⟩ = δmn"), ortho, 0.0, tol=1e-8, mode="abs")
        res.error(t("Erreur de discrétisation max sur E (Richardson)", "Max discretisation error on E (Richardson)"),
                  float(err.max()), t("Comparaison N / N/2, schéma O(Δx²)", "N vs N/2 comparison, O(Δx²) scheme"))

        idx = np.unique(np.linspace(0, N - 1, min(N, 800)).astype(int))
        xs = x[idx].tolist()
        Vmax_plot = float(np.max(E)) + 0.6 * float(np.ptp(E) + 1e-3) if len(E) > 1 else float(E[0]) * 2 + 0.1
        Vplot = np.clip(V[idx], None, Vmax_plot)
        scale = 0.4 * (float(E[1] - E[0]) if len(E) > 1 else max(abs(float(E[0])), 0.1)) / max(float(np.max(np.abs(psi))), 1e-12)
        traces = [{"name": "V(x)", "x": xs, "y": Vplot.tolist(), "mode": "lines", "color": "#94a3b8", "width": 3}]
        for n in range(len(E)):
            traces.append({"name": f"ψ{n} (E={E[n]:.4g} eV)", "x": xs, "y": (E[n] + scale * psi[idx, n]).tolist(), "mode": "lines"})
        res.plot("wavefunctions", t("Fonctions d'onde (décalées de Eₙ)", "Wavefunctions (offset by Eₙ)"), "x [nm]", "E [eV]", traces)
        res.plot("densities", t("Densités de probabilité |ψₙ|²", "Probability densities |ψₙ|²"), "x [nm]", "|ψ|² [1/nm]",
                 [{"name": f"|ψ{n}|²", "x": xs, "y": (psi[idx, n] ** 2).tolist(), "mode": "lines"} for n in range(len(E))])
        # Convergence O(Δx²) pour le fondamental
        Ns = [max(50, N // 16), max(60, N // 8), N // 4, N // 2, N]
        conv = []
        for Nc in Ns:
            xc = np.linspace(-L / 2, L / 2, Nc + 2)[1:-1]
            Ec, _ = solve_fd(build_potential(kind, xc, p), xc[1] - xc[0], 1)
            ref = exact[0] if exact else float(E_rich[0])
            conv.append((float(xc[1] - xc[0]), abs(float(Ec[0]) - ref)))
        res.plot("convergence", t("Convergence de E₀", "Convergence of E₀"), "Δx [nm]", "|E₀ − E_ref| [eV]",
                 [{"name": "|ΔE₀|", "x": [c[0] for c in conv], "y": [c[1] for c in conv], "mode": "markers+lines"}],
                 log_x=True, log_y=True)
        res.field_("psi", "wave1d", t("Fonctions d'onde", "Wavefunctions"),
                   {"x": xs, "V": Vplot.tolist(), "E": E.tolist(), "psi": psi[idx, :].T.tolist()})
