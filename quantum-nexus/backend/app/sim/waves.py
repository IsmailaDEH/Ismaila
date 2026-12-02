"""Ondes, diffusion, optique ondulatoire et électromagnétisme."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.fft import dst, fft2, fftshift, idst
from scipy.special import j1

from app.core.i18n import t
from app.sim.base import Param, ParamError, Result, Simulation, downsample, register

EPS0 = 8.8541878128e-12   # F/m (CODATA 2018)
MU0 = 1.25663706212e-6    # N/A² (CODATA 2018)
K_E = 1.0 / (4 * math.pi * EPS0)


def _frames(n: int, nmax: int = 120) -> np.ndarray:
    return np.unique(np.linspace(0, n - 1, min(n, nmax)).astype(int))


# =========================================================================== corde vibrante
def _wave_initial(kind: str, x: np.ndarray, L: float, A: float, x0: float, w: float) -> np.ndarray:
    if kind == "pluck":
        return np.where(x <= x0, A * x / x0, A * (L - x) / (L - x0))
    if kind == "gaussian":
        return A * np.exp(-((x - x0) ** 2) / (2 * w**2))
    if kind == "mode":
        return A * np.sin(math.pi * x / L)
    raise ParamError(kind)


def _odd_periodic(f, L: float):  # noqa: ANN001
    """Prolongement impair 2L-périodique de f définie sur [0, L]."""
    def g(x: np.ndarray) -> np.ndarray:
        y = np.mod(x, 2 * L)
        out = np.where(y <= L, f(np.minimum(y, L)), -f(np.clip(2 * L - y, 0, L)))
        return out
    return g


def _solve_wave(p: dict[str, Any], nx: int, courant: float, t_max: float):  # noqa: ANN202
    L, c = p["L"], p["c"]
    x = np.linspace(0, L, nx + 1)
    dx = L / nx
    dt = courant * dx / c
    nt = max(1, int(math.ceil(t_max / dt)))
    dt = t_max / nt
    C2 = (c * dt / dx) ** 2
    u0 = _wave_initial(p["init"], x, L, p["amplitude"], p["x0"] * L, p["width"] * L)
    u0[0] = u0[-1] = 0.0
    lap = lambda u: np.concatenate([[0.0], u[2:] - 2 * u[1:-1] + u[:-2], [0.0]])  # noqa: E731
    up = u0.copy()
    u = u0 + 0.5 * C2 * lap(u0)  # vitesse initiale nulle (développement de Taylor)
    return x, dx, dt, nt, C2, u0, up, u, lap


@register
class WaveEquation(Simulation):
    id = "wave-equation"
    domain = "classical"
    title = t("Équation d'onde 1D (corde vibrante)", "1D wave equation (vibrating string)")
    summary = t("Corde fixée aux deux bouts : schéma saute-mouton, solution de d'Alembert, condition CFL, énergie.",
                "String fixed at both ends: leapfrog scheme, d'Alembert solution, CFL condition, energy.")
    equations = [
        r"\frac{\partial^2u}{\partial t^2} = c^2\frac{\partial^2u}{\partial x^2},\qquad u(0,t)=u(L,t)=0",
        r"u_i^{n+1} = 2u_i^n - u_i^{n-1} + C^2\left(u_{i+1}^n-2u_i^n+u_{i-1}^n\right),\quad C=\frac{c\Delta t}{\Delta x}\le 1",
        r"u(x,t) = \tfrac12\left[\tilde f(x-ct)+\tilde f(x+ct)\right]\quad\text{(d'Alembert, }\tilde f\text{ impaire, 2L-périodique)}",
    ]
    assumptions = [
        t("Petites déformations, corde homogène sans raideur ni amortissement.", "Small deformations, homogeneous string, no stiffness or damping."),
        t("Vitesse initiale nulle.", "Zero initial velocity."),
        t("Différences finies centrées d'ordre 2 en espace et en temps.", "Second-order centred finite differences in space and time."),
    ]
    explanation = t(
        "Le schéma saute-mouton est stable si le nombre de Courant $C=c\\Delta t/\\Delta x\\le1$ (condition CFL) ; "
        "pour $C=1$ il est exact sur la grille. La solution exacte de d'Alembert (prolongement impair périodique de la "
        "condition initiale) sert de référence. L'énergie discrète du schéma est un invariant exact : sa conservation "
        "à la précision machine valide l'implémentation.",
        "The leapfrog scheme is stable if the Courant number $C=c\\Delta t/\\Delta x\\le1$ (CFL condition); for $C=1$ "
        "it is exact on the grid. d'Alembert's exact solution (odd periodic extension of the initial condition) is the "
        "reference. The scheme's discrete energy is an exact invariant: its conservation to machine precision "
        "validates the implementation.")
    params = [
        Param("L", t("Longueur L", "Length L"), 1.0, unit="m", min=0.01, max=100.0),
        Param("c", t("Célérité c", "Wave speed c"), 1.0, unit="m/s", min=0.01, max=1000.0),
        Param("init", t("Condition initiale", "Initial condition"), "gaussian", kind="choice", choices=["pluck", "gaussian", "mode"]),
        Param("amplitude", t("Amplitude", "Amplitude"), 0.01, unit="m", min=1e-6, max=1.0),
        Param("x0", t("Position (fraction de L)", "Position (fraction of L)"), 0.3, min=0.05, max=0.95),
        Param("width", t("Largeur gaussienne (fraction de L)", "Gaussian width (fraction of L)"), 0.05, min=0.005, max=0.3),
        Param("nx", t("Intervalles spatiaux", "Spatial intervals"), 400, kind="int", min=20, max=5000),
        Param("courant", t("Nombre de Courant C", "Courant number C"), 0.9, min=0.05, max=1.2, step=0.01),
        Param("t_max", t("Durée (en L/c)", "Duration (in L/c)"), 2.0, min=0.01, max=20.0),
    ]
    references = ["W. A. Strauss, Partial Differential Equations: An Introduction (Wiley, 2008)",
                  "R. J. LeVeque, Finite Difference Methods for ODEs and PDEs (SIAM, 2007)"]
    tags = ["pde", "hyperbolic", "cfl"]

    def _run(self, p: dict[str, Any], nx: int, courant: float):  # noqa: ANN202
        L, c = p["L"], p["c"]
        T = p["t_max"] * L / c
        x, dx, dt, nt, C2, u0, up, u, lap = _solve_wave(p, nx, courant, T)
        frames_at = set(_frames(nt + 1, 80).tolist())
        snaps = {0: up.copy()}
        energies = []
        def energy(unew: np.ndarray, uold: np.ndarray) -> float:
            kin = 0.5 * np.sum(((unew - uold) / dt) ** 2) * dx
            pot = 0.5 * c**2 * np.sum(np.diff(unew) * np.diff(uold)) / dx
            return float(kin + pot)
        energies.append(energy(u, up))
        if 1 in frames_at:
            snaps[1] = u.copy()
        blew = False
        for n in range(1, nt):
            un = 2 * u - up + C2 * lap(u)
            up, u = u, un
            energies.append(energy(u, up))
            if n + 1 in frames_at:
                snaps[n + 1] = u.copy()
            if not np.all(np.isfinite(u)) or np.max(np.abs(u)) > 1e6 * p["amplitude"]:
                blew = True
                break
        return x, dt, nt, u, snaps, np.array(energies), blew

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        L, c, A = p["L"], p["c"], p["amplitude"]
        if p["nx"] * p["nx"] * p["t_max"] / p["courant"] > 4e7:
            raise ParamError("problème trop grand (nx² × t_max / C > 4e7)")
        x, dt, nt, u, snaps, E, blew = self._run(p, p["nx"], p["courant"])
        f = lambda xx: _wave_initial(p["init"], xx, L, A, p["x0"] * L, p["width"] * L)  # noqa: E731
        fe = _odd_periodic(f, L)
        T = p["t_max"] * L / c
        exact = 0.5 * (fe(x - c * T) + fe(x + c * T))
        res.scalar("courant", p["courant"], "", t("Nombre de Courant", "Courant number"))
        res.scalar("dt", dt, "s", t("Pas de temps", "Time step"))
        if p["courant"] > 1.0:
            res.note(t("C > 1 : la condition CFL est violée, le schéma est instable.", "C > 1: the CFL condition is violated, the scheme is unstable."))
        if blew:
            res.note(t("Divergence numérique détectée : simulation interrompue.", "Numerical blow-up detected: simulation stopped."))
            res.check(t("Stabilité (CFL)", "Stability (CFL)"), p["courant"], 1.0, tol=0.0, mode="abs")
            return
        err = float(np.max(np.abs(u - exact)))
        res.scalar("max_error", err, "m", t("Erreur max vs d'Alembert", "Max error vs d'Alembert"))
        smooth = p["init"] != "pluck"
        tol = (0.05 if smooth else 0.15) * A if p["courant"] < 1 else 1e-6 * A  # C=1 : exact sur la grille (aux queues gaussiennes près)
        res.check(t("Solution vs d'Alembert (t = t_max)", "Solution vs d'Alembert (t = t_max)"), err, 0.0, tol=tol, mode="abs", unit="m",
                  reference_label="d'Alembert")
        dE = float(np.max(np.abs(E - E[0])) / abs(E[0]))
        res.check(t("Conservation de l'énergie discrète", "Discrete energy conservation"), dE, 0.0, tol=1e-9, mode="abs")
        # Ordre de convergence (grille 2× plus grossière, même C)
        if p["courant"] < 1:
            p2 = dict(p)
            x2, _, _, u2, _, _, _ = self._run(p2, p["nx"] // 2, p["courant"])
            ex2 = 0.5 * (fe(x2 - c * T) + fe(x2 + c * T))
            err2 = float(np.max(np.abs(u2 - ex2)))
            if err > 0 and err2 > 0:
                order = math.log(err2 / err, 2)
                res.scalar("order", order, "", t("Ordre de convergence observé", "Observed convergence order"))
            res.error(t("Erreur max vs solution exacte", "Max error vs exact solution"), err,
                      t("Comparaison directe à d'Alembert", "Direct comparison to d'Alembert"))
        idx = downsample(x, 800)
        res.plot("final", t("Profil à t = t_max", "Profile at t = t_max"), "x [m]", "u [m]",
                 [{"name": "numérique / numerical", "x": x[idx], "y": u[idx], "mode": "lines"},
                  {"name": "d'Alembert", "x": x[idx], "y": exact[idx], "mode": "lines", "dash": "dash"}])
        tE = (np.arange(len(E)) + 0.5) * dt
        ie = downsample(tE, 600)
        res.plot("energy", t("Énergie discrète (par unité de masse linéique)", "Discrete energy (per unit linear density)"),
                 "t [s]", "E [m³/s²]", [{"name": "E", "x": tE[ie], "y": E[ie], "mode": "lines"}])
        keys = sorted(snaps)
        idx = downsample(x, 200)  # animation : ≤ 200 points par trace
        res.animation = {"kind": "lines", "dt": float((keys[1] - keys[0]) * dt) if len(keys) > 1 else dt,
                         "x_label": "x [m]", "y_label": "u [m]", "y_range": [-1.1 * A, 1.1 * A],
                         "frames": [{"t": k * dt, "traces": [
                             {"name": "u", "x": x[idx].tolist(), "y": snaps[k][idx].tolist()},
                             {"name": "d'Alembert", "x": x[idx].tolist(),
                              "y": (0.5 * (fe(x[idx] - c * k * dt) + fe(x[idx] + c * k * dt))).tolist()}]} for k in keys]}


# =========================================================================== chaleur
def _heat_exact(x: np.ndarray, tt: float, L: float, D: float, b: np.ndarray) -> np.ndarray:
    n = np.arange(1, len(b) + 1)
    return np.sin(np.outer(x, n) * math.pi / L) @ (b * np.exp(-D * (n * math.pi / L) ** 2 * tt))


def _heat_init(kind: str, x: np.ndarray, L: float, A: float) -> np.ndarray:
    if kind == "sine":
        return A * np.sin(math.pi * x / L)
    if kind == "gaussian":
        return A * np.exp(-((x - L / 2) ** 2) / (2 * (0.05 * L) ** 2))
    if kind == "step":
        return np.where(np.abs(x - L / 2) < 0.15 * L, A, 0.0)
    raise ParamError(kind)


def _fourier_coeffs(kind: str, L: float, A: float, nmodes: int = 400) -> np.ndarray:
    """b_n = (2/L)∫ u0 sin(nπx/L) dx, par quadrature fine (trapèzes, 20 001 points)."""
    xf = np.linspace(0, L, 20001)
    u0 = _heat_init(kind, xf, L, A)
    n = np.arange(1, nmodes + 1)
    S = np.sin(np.outer(n, xf) * math.pi / L)
    return 2 / L * np.trapezoid(S * u0, xf, axis=1)


def _heat_1d(u0: np.ndarray, r: float, nt: int, method: str, snaps_at: set[int]) -> tuple[np.ndarray, dict[int, np.ndarray]]:
    from scipy.linalg import solve_banded
    u = u0.copy()
    n = len(u) - 2  # inconnues intérieures
    snaps = {0: u.copy()} if 0 in snaps_at else {}
    if method == "cn":
        ab = np.zeros((3, n))
        ab[0, 1:] = -r / 2; ab[1, :] = 1 + r; ab[2, :-1] = -r / 2
    for k in range(1, nt + 1):
        if method == "ftcs":
            u[1:-1] = u[1:-1] + r * (u[2:] - 2 * u[1:-1] + u[:-2])
        else:
            rhs = u[1:-1] + 0.5 * r * (u[2:] - 2 * u[1:-1] + u[:-2])
            u[1:-1] = solve_banded((1, 1), ab, rhs)
        u[0] = u[-1] = 0.0
        if k in snaps_at:
            snaps[k] = u.copy()
    return u, snaps


@register
class HeatEquation(Simulation):
    id = "heat-equation"
    domain = "classical"
    title = t("Équation de la chaleur / diffusion", "Heat / diffusion equation")
    summary = t("Schémas FTCS et Crank–Nicolson en 1D comparés à la série de Fourier exacte ; diffusion 2D conservative.",
                "FTCS and Crank–Nicolson schemes in 1D compared with the exact Fourier series; conservative 2D diffusion.")
    equations = [
        r"\frac{\partial u}{\partial t} = D\,\nabla^2 u",
        r"u(x,t) = \sum_{n\ge1} b_n \sin\frac{n\pi x}{L}\,e^{-D(n\pi/L)^2 t},\quad b_n=\frac2L\int_0^L u_0\sin\frac{n\pi x}{L}dx",
        r"\text{FTCS : } u_i^{n+1}=u_i^n+r(u_{i+1}^n-2u_i^n+u_{i-1}^n),\ r=\frac{D\Delta t}{\Delta x^2}\le\tfrac12",
        r"\text{2D, Neumann : } \tfrac{d}{dt}\textstyle\int u\,dA = 0,\quad \sigma^2(t)=\sigma_0^2+2Dt",
    ]
    assumptions = [
        t("Milieu homogène, coefficient de diffusion D constant.", "Homogeneous medium, constant diffusion coefficient D."),
        t("1D : conditions de Dirichlet u = 0 aux bords. 2D : flux nul (Neumann).", "1D: Dirichlet u = 0 at both ends. 2D: zero flux (Neumann)."),
        t("Crank–Nicolson : inconditionnellement stable, ordre 2 en temps et en espace.", "Crank–Nicolson: unconditionally stable, second order in time and space."),
    ]
    explanation = t(
        "FTCS est explicite et ne converge que si $r\\le 1/2$ ; Crank–Nicolson est implicite (système tridiagonal) et "
        "stable pour tout $r$. La solution exacte 1D est la série de Fourier (400 modes). L'ordre de convergence est "
        "mesuré en raffinant la grille (Δt ∝ Δx pour CN, r fixé pour FTCS). En 2D, le schéma conservatif avec flux nul "
        "conserve exactement la quantité totale, et la variance d'une gaussienne croît comme $2Dt$ par direction tant "
        "qu'elle n'atteint pas les bords.",
        "FTCS is explicit and converges only if $r\\le1/2$; Crank–Nicolson is implicit (tridiagonal system) and stable "
        "for any $r$. The exact 1D solution is the Fourier series (400 modes). The convergence order is measured by grid "
        "refinement (Δt ∝ Δx for CN, fixed r for FTCS). In 2D the conservative zero-flux scheme conserves the total "
        "amount exactly, and a Gaussian's variance grows as $2Dt$ per direction until it reaches the walls.")
    params = [
        Param("dimension", t("Dimension", "Dimension"), "1d", kind="choice", choices=["1d", "2d"]),
        Param("method", t("Schéma (1D)", "Scheme (1D)"), "both", kind="choice", choices=["ftcs", "cn", "both"]),
        Param("init", t("Condition initiale (1D)", "Initial condition (1D)"), "gaussian", kind="choice", choices=["sine", "gaussian", "step"]),
        Param("L", t("Longueur L", "Length L"), 1.0, unit="m", min=1e-3, max=100.0),
        Param("D", t("Diffusivité D", "Diffusivity D"), 1e-2, unit="m²/s", min=1e-9, max=10.0, log=True),
        Param("amplitude", t("Amplitude", "Amplitude"), 1.0, unit="K", min=1e-6, max=1e4),
        Param("nx", t("Intervalles spatiaux", "Spatial intervals"), 100, kind="int", min=10, max=2000),
        Param("r", t("r = DΔt/Δx²", "r = DΔt/Δx²"), 0.4, min=0.01, max=5.0),
        Param("t_max", t("Durée", "Duration"), 2.0, unit="s", min=1e-6, max=1e6, log=True),
    ]
    references = ["J. Crank & P. Nicolson, Proc. Camb. Phil. Soc. 43, 50 (1947)",
                  "R. J. LeVeque, Finite Difference Methods for ODEs and PDEs (SIAM, 2007)"]
    tags = ["pde", "parabolic", "crank-nicolson"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        if p["dimension"] == "2d":
            return self._two_d(p, res)
        L, D, nx, r, A = p["L"], p["D"], p["nx"], p["r"], p["amplitude"]
        dx = L / nx
        dt = r * dx**2 / D
        nt = max(1, int(round(p["t_max"] / dt)))
        if nt > 200_000 or nt * nx > 2e7:
            raise ParamError("trop de pas de temps : augmenter r ou réduire t_max / nx")
        dt = p["t_max"] / nt
        r = D * dt / dx**2
        x = np.linspace(0, L, nx + 1)
        b = _fourier_coeffs(p["init"], L, A)
        u0 = _heat_init(p["init"], x, L, A)
        u0[0] = u0[-1] = 0.0
        exact = _heat_exact(x, p["t_max"], L, D, b)
        methods = ["ftcs", "cn"] if p["method"] == "both" else [p["method"]]
        fr = set(_frames(nt + 1, 60).tolist())
        out, snaps = {}, {}
        res.scalar("r", r, "", t("Nombre r = DΔt/Δx²", "Number r = DΔt/Δx²"))
        res.scalar("dt", dt, "s", t("Pas de temps", "Time step"))
        if r > 0.5 and "ftcs" in methods:
            res.note(t("r > 1/2 : FTCS est instable (oscillations croissantes).", "r > 1/2: FTCS is unstable (growing oscillations)."))
        scale = max(np.max(np.abs(u0)), 1e-300)
        for m in methods:
            with np.errstate(over="ignore", invalid="ignore"):
                out[m], snaps[m] = _heat_1d(u0, r, nt, m, fr)
            err = float(np.max(np.abs(out[m] - exact)))
            res.scalar(f"err_{m}", err, "K", t(f"Erreur max {m.upper()} vs Fourier", f"Max error {m.upper()} vs Fourier"))
            stable = m == "cn" or r <= 0.5
            if stable:
                tol = (2e-2 if p["init"] == "step" else 5e-3) * scale
                res.check(t(f"{m.upper()} vs série de Fourier exacte", f"{m.upper()} vs exact Fourier series"),
                          err, 0.0, tol=tol, mode="abs", unit="K", reference_label="Fourier (400 modes)")
        # ordre de convergence (sur CN, Δt ∝ Δx ; sur FTCS, r fixé)
        if p["init"] != "step" and nx <= 1000:
            m = "cn" if "cn" in methods else "ftcs"
            errs = []
            for nxx in (nx // 2, nx):
                dxx = L / nxx
                if m == "cn":
                    dtt = dt * (nxx / nx) ** -1  # Δt ∝ Δx
                else:
                    dtt = r * dxx**2 / D
                ntt = max(1, int(round(p["t_max"] / dtt)))
                rr = D * (p["t_max"] / ntt) / dxx**2
                xx = np.linspace(0, L, nxx + 1)
                u0x = _heat_init(p["init"], xx, L, A); u0x[0] = u0x[-1] = 0.0
                ux, _ = _heat_1d(u0x, rr, ntt, m, set())
                errs.append(float(np.max(np.abs(ux - _heat_exact(xx, p["t_max"], L, D, b)))))
            if errs[1] > 0 and (m == "cn" or r <= 0.5):
                order = math.log(errs[0] / errs[1], 2)
                res.scalar("order", order, "", t(f"Ordre de convergence observé ({m.upper()})", f"Observed convergence order ({m.upper()})"))
                res.error(t("Erreur de discrétisation (grille fine)", "Discretisation error (fine grid)"), errs[1],
                          t(f"Comparaison à la série exacte, ordre ≈ {order:.2f}", f"Comparison with exact series, order ≈ {order:.2f}"))
        idx = downsample(x, 800)
        tr = [{"name": m.upper(), "x": x[idx], "y": out[m][idx], "mode": "lines"} for m in methods]
        tr.append({"name": "Fourier (exact)", "x": x[idx], "y": exact[idx], "mode": "lines", "dash": "dash"})
        tr.append({"name": "u(x,0)", "x": x[idx], "y": u0[idx], "mode": "lines", "dash": "dot"})
        res.plot("profiles", t("Profil de température", "Temperature profile"), "x [m]", "u [K]", tr)
        keys = sorted(snaps[methods[0]])
        idx = downsample(x, 200)
        res.animation = {"kind": "lines", "dt": float((keys[1] - keys[0]) * dt) if len(keys) > 1 else dt,
                         "x_label": "x [m]", "y_label": "u [K]", "y_range": [float(min(0, u0.min())) * 1.1, float(u0.max()) * 1.1 + 1e-12],
                         "frames": [{"t": k * dt, "traces": [{"name": m.upper(), "x": x[idx].tolist(),
                                                              "y": np.nan_to_num(snaps[m][k][idx]).tolist()} for m in methods]
                                     + [{"name": "exact", "x": x[idx].tolist(), "y": _heat_exact(x[idx], k * dt, L, D, b).tolist()}]}
                                    for k in keys]}

    def _two_d(self, p: dict[str, Any], res: Result) -> None:
        L, D, A = p["L"], p["D"], p["amplitude"]
        n = min(p["nx"], 160)
        dx = L / n
        r = min(p["r"], 0.25)
        if p["r"] > 0.25:
            res.note(t("2D explicite : r limité à 1/4 (stabilité).", "2D explicit: r capped at 1/4 (stability)."))
        dt = r * dx**2 / D
        nt = max(1, int(round(p["t_max"] / dt)))
        if nt * n * n > 1.5e8:
            raise ParamError("problème 2D trop grand")
        dt = p["t_max"] / nt
        r = D * dt / dx**2
        xc = (np.arange(n) + 0.5) * dx
        X, Y = np.meshgrid(xc, xc, indexing="ij")
        s0 = 0.05 * L
        u = A * np.exp(-((X - L / 2) ** 2 + (Y - L / 2) ** 2) / (2 * s0**2))
        mass0 = float(u.sum() * dx * dx)
        fr = set(_frames(nt + 1, 60).tolist())
        frames = []
        var_num = []
        for k in range(nt + 1):
            if k in fr:
                frames.append({"t": k * dt, "z": u[::max(1, n // 80), ::max(1, n // 80)].tolist()})
            if k == nt:
                break
            pu = np.pad(u, 1, mode="edge")  # flux nul (Neumann)
            u = u + r * (pu[2:, 1:-1] + pu[:-2, 1:-1] + pu[1:-1, 2:] + pu[1:-1, :-2] - 4 * u)
        mass = float(u.sum() * dx * dx)
        w = u / u.sum()
        var_x = float(np.sum(w * (X - np.sum(w * X)) ** 2))
        var_ex = s0**2 + 2 * D * p["t_max"]
        res.check(t("Conservation de la masse (Neumann)", "Mass conservation (Neumann)"), mass, mass0, tol=1e-10, unit="K·m²")
        sigma_t = math.sqrt(var_ex)
        if 4 * sigma_t < L / 2:
            res.check(t("Variance σ² = σ₀² + 2Dt", "Variance σ² = σ₀² + 2Dt"), var_x, var_ex, tol=0.02 + (dx / sigma_t) ** 2,
                      unit="m²", reference_label="Gaussian spreading")
        else:
            res.note(t("La gaussienne atteint les bords : la loi σ² = σ₀² + 2Dt n'est plus applicable.",
                       "The Gaussian reaches the walls: σ² = σ₀² + 2Dt no longer applies."))
        del var_num
        res.scalar("variance", var_x, "m²", t("Variance mesurée (x)", "Measured variance (x)"))
        res.scalar("variance_exact", var_ex, "m²", t("Variance théorique", "Theoretical variance"))
        ss = max(1, n // 80)
        xs = xc[::ss].tolist()
        res.field_("final", "heatmap", t("Champ final u(x, y)", "Final field u(x, y)"),
                   {"x": xs, "y": xs, "z": u[::ss, ::ss].T.tolist(), "x_label": "x [m]", "y_label": "y [m]", "z_label": "u [K]"})
        res.animation = {"kind": "heatmap", "dt": frames[1]["t"] - frames[0]["t"] if len(frames) > 1 else dt,
                         "x": xs, "y": xs, "frames": [{"t": f["t"], "z": np.array(f["z"]).T.tolist()} for f in frames]}
        res.error(t("Écart relatif de variance", "Relative variance deviation"), abs(var_x - var_ex) / var_ex,
                  t("O(Δx²) + effets de bord", "O(Δx²) + boundary effects"))


# =========================================================================== diffraction
def fraunhofer_intensity(sin_t: np.ndarray, lam: float, a: float, d: float, N: int) -> np.ndarray:
    beta = math.pi * a * sin_t / lam
    env = np.sinc(beta / math.pi) ** 2
    if N == 1:
        return env
    gam = math.pi * d * sin_t / lam
    num = np.sin(N * gam)
    den = N * np.sin(gam)
    with np.errstate(invalid="ignore", divide="ignore"):
        arr = np.where(np.abs(den) < 1e-12, 1.0, (num / np.where(np.abs(den) < 1e-12, 1.0, den)) ** 2)
    return env * arr


@register
class InterferenceDiffraction(Simulation):
    id = "interference-diffraction"
    domain = "classical"
    title = t("Interférences et diffraction", "Interference and diffraction")
    summary = t("Fente simple, double fente, réseau, ouverture circulaire (Airy) : Fraunhofer analytique vs FFT numérique.",
                "Single slit, double slit, grating, circular aperture (Airy): analytic Fraunhofer vs numerical FFT.")
    equations = [
        r"I(\theta) = I_0\,\mathrm{sinc}^2\beta\left[\frac{\sin N\gamma}{N\sin\gamma}\right]^2,\ \beta=\frac{\pi a\sin\theta}{\lambda},\ \gamma=\frac{\pi d\sin\theta}{\lambda}",
        r"U(\sin\theta) \propto \int t(x)\,e^{-2i\pi x\sin\theta/\lambda}\,dx\quad\text{(Fraunhofer = transformée de Fourier)}",
        r"I(\theta) = I_0\left[\frac{2J_1(v)}{v}\right]^2,\ v=\frac{\pi D\sin\theta}{\lambda},\quad \sin\theta_1 = 1.2197\,\frac{\lambda}{D}",
    ]
    assumptions = [
        t("Champ lointain (Fraunhofer) : nombre de Fresnel a²/(λz) ≪ 1.", "Far field (Fraunhofer): Fresnel number a²/(λz) ≪ 1."),
        t("Onde plane monochromatique en incidence normale, approximation scalaire.", "Monochromatic plane wave at normal incidence, scalar approximation."),
        t("Ouvertures parfaitement transparentes dans un écran opaque.", "Perfectly transparent apertures in an opaque screen."),
    ]
    explanation = t(
        "Dans l'approximation de Fraunhofer, l'amplitude diffractée est la transformée de Fourier de la transmission de "
        "l'ouverture. La simulation calcule cette transformée numériquement (FFT d'une ouverture échantillonnée avec "
        "zéro-padding) et la compare à la formule analytique. Pour l'ouverture circulaire, le premier zéro de la tache "
        "d'Airy est comparé à $1{,}2197\\,\\lambda/D$ (premier zéro de $J_1$ : 3,8317).",
        "In the Fraunhofer approximation the diffracted amplitude is the Fourier transform of the aperture transmission. "
        "The simulation computes this transform numerically (FFT of a sampled, zero-padded aperture) and compares it "
        "with the analytic formula. For the circular aperture the first zero of the Airy pattern is compared with "
        "$1.2197\\,\\lambda/D$ (first zero of $J_1$: 3.8317).")
    params = [
        Param("aperture", t("Ouverture", "Aperture"), "double", kind="choice", choices=["single", "double", "grating", "circular"]),
        Param("wavelength", t("Longueur d'onde λ", "Wavelength λ"), 633.0, unit="nm", min=100.0, max=2000.0),
        Param("a", t("Largeur de fente a / diamètre D", "Slit width a / diameter D"), 20.0, unit="µm", min=1.0, max=1000.0),
        Param("d", t("Période d (double fente, réseau)", "Period d (double slit, grating)"), 100.0, unit="µm", min=1.0, max=5000.0),
        Param("N", t("Nombre de fentes (réseau)", "Number of slits (grating)"), 6, kind="int", min=2, max=50),
        Param("z", t("Distance à l'écran", "Screen distance"), 1.0, unit="m", min=0.01, max=100.0),
        Param("screen", t("Demi-largeur de l'écran", "Screen half-width"), 50.0, unit="mm", min=0.1, max=1000.0),
    ]
    references = ["M. Born & E. Wolf, Principles of Optics, 7th ed. (CUP, 1999), ch. 8",
                  "E. Hecht, Optics, 5th ed. (Pearson, 2017)", "J. W. Goodman, Introduction to Fourier Optics (2005)"]
    tags = ["optics", "fft", "fraunhofer"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        lam = p["wavelength"] * 1e-9
        a = p["a"] * 1e-6
        d = p["d"] * 1e-6
        z = p["z"]
        ap = p["aperture"]
        N = {"single": 1, "double": 2, "grating": p["N"], "circular": 1}[ap]
        if ap in ("double", "grating") and d <= a:
            raise ParamError("la période d doit être supérieure à la largeur a")
        size = a if N == 1 else (N - 1) * d + a
        fres = size**2 / (lam * z)
        res.scalar("fresnel", fres, "", t("Nombre de Fresnel", "Fresnel number"))
        if fres > 0.3:
            res.note(t("Nombre de Fresnel non négligeable : l'approximation de Fraunhofer n'est qu'approchée à cette distance.",
                       "Non-negligible Fresnel number: the Fraunhofer approximation is only approximate at this distance."))
        Y = p["screen"] * 1e-3
        y = np.linspace(-Y, Y, 1601)
        sin_t = y / np.sqrt(y**2 + z**2)
        if ap == "circular":
            return self._circular(p, lam, a, z, y, sin_t, res)
        I_an = fraunhofer_intensity(sin_t, lam, a, d, N)
        # FFT numérique : transmission t(x) échantillonnée
        npts_slit = 64
        dxs = a / npts_slit
        M = 2**18
        xg = (np.arange(M) - M // 2) * dxs
        tx = np.zeros(M)
        centers = (np.arange(N) - (N - 1) / 2) * d
        for c0 in centers:
            tx[np.abs(xg - c0) <= a / 2 * (1 - 1e-12)] = 1.0
        U = np.fft.fftshift(np.fft.fft(np.fft.ifftshift(tx)))
        fx = np.fft.fftshift(np.fft.fftfreq(M, dxs))  # = sinθ/λ
        I_num = np.abs(U) ** 2
        I_num /= I_num.max()
        I_fft = np.interp(sin_t / lam, fx, I_num)
        dev = float(np.max(np.abs(I_fft - I_an)))
        res.check(t("FFT numérique vs Fraunhofer analytique", "Numerical FFT vs analytic Fraunhofer"), dev, 0.0, tol=0.03, mode="abs",
                  reference_label="sinc²·(sin Nγ / N sin γ)²")
        res.error(t("Écart max d'intensité normalisée (échantillonnage)", "Max normalised intensity deviation (sampling)"), dev,
                  t("64 points par fente, 2¹⁸ points FFT", "64 points per slit, 2¹⁸ FFT points"))
        res.scalar("first_zero_env", lam / a * z * 1e3, "mm", t("1er zéro de l'enveloppe (λz/a)", "First envelope zero (λz/a)"))
        if N > 1:
            res.scalar("fringe", lam / d * z * 1e3, "mm", t("Interfrange λz/d", "Fringe spacing λz/d"))
        idx = downsample(y, 800)
        res.plot("intensity", t("Intensité sur l'écran", "Intensity on the screen"), "y [mm]", "I/I₀",
                 [{"name": "Fraunhofer (analytique)", "x": y[idx] * 1e3, "y": I_an[idx], "mode": "lines"},
                  {"name": "FFT (numérique)", "x": y[idx] * 1e3, "y": I_fft[idx], "mode": "lines", "dash": "dash"}]
                 + ([{"name": "enveloppe / envelope", "x": y[idx] * 1e3, "y": fraunhofer_intensity(sin_t[idx], lam, a, d, 1), "mode": "lines", "dash": "dot"}] if N > 1 else []))
        # vue 2D (fentes infinies selon y → bandes)
        ys = y[::20]
        res.field_("pattern", "heatmap", t("Figure sur l'écran (fentes longues)", "Screen pattern (long slits)"),
                   {"x": (ys * 1e3).tolist(), "y": [0.0, 1.0], "z": [I_an[::20].tolist()] * 2,
                    "x_label": "y [mm]", "y_label": "", "z_label": "I/I₀", "colorscale": "Inferno"})

    def _circular(self, p: dict[str, Any], lam: float, D: float, z: float, y: np.ndarray, sin_t: np.ndarray, res: Result) -> None:
        v = math.pi * D * sin_t / lam
        with np.errstate(invalid="ignore", divide="ignore"):
            I_an = np.where(np.abs(v) < 1e-9, 1.0, (2 * j1(v) / np.where(np.abs(v) < 1e-9, 1.0, v)) ** 2)
        M = 1024
        px = 40  # pixels sur le diamètre
        dxs = D / px
        g = (np.arange(M) - M // 2) * dxs
        XX, YY = np.meshgrid(g, g, indexing="ij")
        ap = (XX**2 + YY**2 <= (D / 2) ** 2).astype(float)
        U = fftshift(fft2(np.fft.ifftshift(ap)))
        I2 = np.abs(U) ** 2
        I2 /= I2.max()
        fx = np.fft.fftshift(np.fft.fftfreq(M, dxs))
        prof = I2[M // 2, :]
        # premier minimum local de la coupe pour fx > 0
        pos = np.where(fx > 0)[0]
        pr = prof[pos]
        mins = np.where((pr[1:-1] < pr[:-2]) & (pr[1:-1] <= pr[2:]))[0]
        s1_ref = 1.21967 * lam / D
        if len(mins):
            k = mins[0] + 1
            # raffinement parabolique
            y0, y1, y2 = pr[k - 1], pr[k], pr[k + 1]
            den = y0 - 2 * y1 + y2
            off = 0.5 * (y0 - y2) / den if den != 0 else 0.0
            df = fx[1] - fx[0]
            s1 = (fx[pos][k] + off * df) * lam
            res.check(t("Premier zéro d'Airy (FFT 2D) vs 1,2197 λ/D", "First Airy zero (2D FFT) vs 1.2197 λ/D"),
                      s1, s1_ref, tol=0.05, reference_label="j₁,₁/π = 1.2197")
        res.scalar("airy_radius", s1_ref * z * 1e3, "mm", t("Rayon de la tache d'Airy (1er zéro)", "Airy disk radius (first zero)"))
        res.scalar("rayleigh", math.degrees(s1_ref) * 3600, "arcsec", t("Critère de Rayleigh", "Rayleigh criterion"))
        # comparaison profil numérique vs analytique
        I_fft = np.interp(sin_t / lam, fx, prof)
        dev = float(np.max(np.abs(I_fft - I_an)))
        res.check(t("Profil FFT 2D vs Airy analytique", "2D FFT profile vs analytic Airy"), dev, 0.0, tol=0.05, mode="abs")
        res.error(t("Écart max (pixellisation du disque, 40 px)", "Max deviation (disk pixelation, 40 px)"), dev,
                  t("FFT 1024², 40 pixels par diamètre", "1024² FFT, 40 pixels per diameter"))
        idx = downsample(y, 800)
        res.plot("intensity", t("Profil radial (tache d'Airy)", "Radial profile (Airy pattern)"), "y [mm]", "I/I₀",
                 [{"name": "Airy (analytique)", "x": y[idx] * 1e3, "y": I_an[idx], "mode": "lines"},
                  {"name": "FFT 2D", "x": y[idx] * 1e3, "y": I_fft[idx], "mode": "lines", "dash": "dash"}])
        # carte 2D (log) sur l'écran
        ymax = float(y.max())
        nn = 161
        ys = np.linspace(-ymax, ymax, nn)
        RR = np.sqrt(ys[:, None] ** 2 + ys[None, :] ** 2)
        vv = math.pi * D * (RR / np.sqrt(RR**2 + z**2)) / lam
        with np.errstate(invalid="ignore", divide="ignore"):
            I2d = np.where(vv < 1e-9, 1.0, (2 * j1(vv) / np.where(vv < 1e-9, 1.0, vv)) ** 2)
        res.field_("pattern", "heatmap", t("Tache d'Airy (log₁₀ I)", "Airy pattern (log₁₀ I)"),
                   {"x": (ys * 1e3).tolist(), "y": (ys * 1e3).tolist(), "z": np.log10(I2d + 1e-6).tolist(),
                    "x_label": "x [mm]", "y_label": "y [mm]", "z_label": "log₁₀ I/I₀", "colorscale": "Inferno"})


# =========================================================================== électrostatique
def parse_charges(src: str) -> list[tuple[float, float, float, float]]:
    """Syntaxe : « q, x, y, z ; q, x, y, z ; … » (q en nC, positions en cm). Nombres seulement."""
    if len(src) > 500:
        raise ParamError("liste de charges trop longue")
    out = []
    for item in src.split(";"):
        item = item.strip()
        if not item:
            continue
        parts = [s.strip() for s in item.split(",")]
        if len(parts) != 4:
            raise ParamError(f"charge mal formée : '{item}' (attendu q, x, y, z)")
        try:
            vals = [float(v) for v in parts]
        except ValueError as exc:
            raise ParamError(f"nombre invalide dans '{item}'") from exc
        if not all(math.isfinite(v) for v in vals) or abs(vals[0]) > 1e6 or any(abs(v) > 1e3 for v in vals[1:]):
            raise ParamError(f"valeurs hors bornes dans '{item}'")
        out.append(tuple(vals))  # type: ignore[arg-type]
    if not out or len(out) > 20:
        raise ParamError("entre 1 et 20 charges")
    return out


def field_point_charges(P: np.ndarray, charges: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """E (V/m) et V (V) aux points P (m). charges : (n, 4) = q [C], x, y, z [m]."""
    E = np.zeros_like(P)
    V = np.zeros(P.shape[:-1])
    for q, *r0 in charges:
        d = P - np.array(r0)
        rn = np.linalg.norm(d, axis=-1)
        rn = np.maximum(rn, 1e-12)
        E += K_E * q * d / rn[..., None] ** 3
        V += K_E * q / rn
    return E, V


def fibonacci_sphere(n: int) -> np.ndarray:
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n)
    th = math.pi * (1 + 5**0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], axis=1)


@register
class Electrostatics(Simulation):
    id = "electrostatics"
    domain = "classical"
    title = t("Électrostatique : charges et condensateur", "Electrostatics: charges and capacitor")
    summary = t("Champ et potentiel de charges ponctuelles (loi de Coulomb, théorème de Gauss) ; équation de Laplace (SOR) pour un condensateur plan.",
                "Field and potential of point charges (Coulomb's law, Gauss's theorem); Laplace equation (SOR) for a parallel-plate capacitor.")
    equations = [
        r"\mathbf E(\mathbf r) = \frac{1}{4\pi\varepsilon_0}\sum_i q_i\frac{\mathbf r-\mathbf r_i}{|\mathbf r-\mathbf r_i|^3},\qquad V = \frac{1}{4\pi\varepsilon_0}\sum_i\frac{q_i}{|\mathbf r-\mathbf r_i|}",
        r"\oint_S \mathbf E\cdot d\mathbf S = \frac{Q_{\text{int}}}{\varepsilon_0}",
        r"\nabla^2V = 0,\quad V_{ij}\leftarrow(1-\omega)V_{ij}+\frac\omega4\left(V_{i+1,j}+V_{i-1,j}+V_{i,j+1}+V_{i,j-1}\right)",
    ]
    assumptions = [
        t("Vide (ε₀), charges ponctuelles immobiles.", "Vacuum (ε₀), static point charges."),
        t("Condensateur : problème 2D (plaques infiniment longues selon z), boîte mise à la masse.", "Capacitor: 2D problem (plates infinitely long along z), grounded box."),
        t("Unités : q en nC, positions en cm, champ en V/m.", "Units: q in nC, positions in cm, field in V/m."),
    ]
    explanation = t(
        "Le champ des charges ponctuelles est calculé par superposition. Le flux de $\\mathbf E$ à travers une sphère "
        "(quadrature de Fibonacci) est comparé à $Q_{\\text{int}}/\\varepsilon_0$ (théorème de Gauss). Pour le "
        "condensateur, l'équation de Laplace est résolue par sur-relaxation (SOR rouge-noir) ; au centre, le champ "
        "doit approcher $V/d$ (plaques infinies), les écarts provenant des effets de bord.",
        "The field of point charges is computed by superposition. The flux of $\\mathbf E$ through a sphere (Fibonacci "
        "quadrature) is compared with $Q_{\\text{enc}}/\\varepsilon_0$ (Gauss's theorem). For the capacitor, Laplace's "
        "equation is solved by red-black successive over-relaxation (SOR); at the centre the field should approach $V/d$ "
        "(infinite plates), deviations coming from fringing effects.")
    params = [
        Param("mode", t("Mode", "Mode"), "point_charges", kind="choice", choices=["point_charges", "capacitor"]),
        Param("preset", t("Distribution", "Distribution"), "dipole", kind="choice", choices=["dipole", "quadrupole", "single", "custom"]),
        Param("charges", t("Charges personnalisées « q,x,y,z; … » (nC, cm)", "Custom charges “q,x,y,z; …” (nC, cm)"), "1,-1,0,0; -1,1,0,0", kind="str"),
        Param("q", t("Charge q (presets)", "Charge q (presets)"), 1.0, unit="nC", min=-1000.0, max=1000.0),
        Param("sep", t("Séparation (presets)", "Separation (presets)"), 2.0, unit="cm", min=0.1, max=50.0),
        Param("voltage", t("Tension du condensateur", "Capacitor voltage"), 100.0, unit="V", min=0.1, max=1e5),
        Param("gap", t("Écartement des plaques d", "Plate gap d"), 2.0, unit="cm", min=0.2, max=20.0),
        Param("plate_length", t("Longueur des plaques", "Plate length"), 10.0, unit="cm", min=1.0, max=40.0),
        Param("grid", t("Points de grille (Laplace)", "Grid points (Laplace)"), 121, kind="int", min=41, max=301),
    ]
    references = ["J. D. Jackson, Classical Electrodynamics, 3rd ed. (Wiley, 1999)",
                  "D. J. Griffiths, Introduction to Electrodynamics, 4th ed. (CUP, 2017)",
                  "W. H. Press et al., Numerical Recipes, 3rd ed. (CUP, 2007), §20.5"]
    tags = ["coulomb", "gauss", "laplace", "sor"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        if p["mode"] == "capacitor":
            return self._capacitor(p, res)
        q, s = p["q"], p["sep"]
        pre = p["preset"]
        if pre == "dipole":
            ch = [(q, -s / 2, 0, 0), (-q, s / 2, 0, 0)]
        elif pre == "quadrupole":
            ch = [(q, -s / 2, -s / 2, 0), (-q, s / 2, -s / 2, 0), (q, s / 2, s / 2, 0), (-q, -s / 2, s / 2, 0)]
        elif pre == "single":
            ch = [(q, 0, 0, 0)]
        else:
            ch = parse_charges(p["charges"])
        C = np.array([[c[0] * 1e-9, c[1] * 1e-2, c[2] * 1e-2, c[3] * 1e-2] for c in ch])
        pos = C[:, 1:]
        R = max(float(np.max(np.abs(pos))) * 2.5, 0.02)
        # Gauss : sphère englobant toutes les charges, puis sphère autour de la 1re charge seulement
        nS = 20000
        u = fibonacci_sphere(nS)
        for label, center, radius in (
            (t("Gauss : sphère englobant tout", "Gauss: sphere enclosing all"), np.zeros(3), 1.5 * max(float(np.max(np.linalg.norm(pos, axis=1))), 0.005)),
            (t("Gauss : sphère autour de q₁", "Gauss: sphere around q₁"), pos[0], 0.3 * (float(np.min([np.linalg.norm(pos[0] - pp) for pp in pos[1:]])) if len(pos) > 1 else 0.01)),
        ):
            Pts = center + radius * u
            E, _ = field_point_charges(Pts, C)
            flux = float(np.sum(np.sum(E * u, axis=1)) * 4 * math.pi * radius**2 / nS)
            qin = float(np.sum(C[np.linalg.norm(pos - center, axis=1) < radius, 0]))
            ref = qin / EPS0
            scale = float(np.sum(np.abs(C[:, 0]))) / EPS0
            res.check(label, flux, ref, tol=1e-4 * scale, mode="abs", unit="V·m", reference_label="Q_int/ε₀")
        Qtot = float(C[:, 0].sum())
        res.scalar("Q_total", Qtot * 1e9, "nC", t("Charge totale", "Total charge"))
        pvec = (C[:, 0][:, None] * pos).sum(axis=0)
        res.scalar("dipole", float(np.linalg.norm(pvec)), "C·m", t("Moment dipolaire |p|", "Dipole moment |p|"))
        if pre == "dipole":
            # champ lointain sur l'axe : E ≈ 2kp/r³ (correction relative O((s/r)²))
            r_far = 50 * s * 1e-2
            Ex, _ = field_point_charges(np.array([[r_far, 0.0, 0.0]]), C)
            pz = float(np.linalg.norm(pvec))
            res.check(t("Champ lointain sur l'axe vs 2kp/r³", "On-axis far field vs 2kp/r³"), float(abs(Ex[0, 0])), 2 * K_E * pz / r_far**3,
                      tol=2e-3, reference_label="dipôle / dipole")
        # carte 2D du potentiel (plan z = 0)
        ng = 121
        g = np.linspace(-R, R, ng)
        XX, YY = np.meshgrid(g, g, indexing="xy")
        P2 = np.stack([XX, YY, np.zeros_like(XX)], axis=-1)
        E2, V2 = field_point_charges(P2, C)
        Vc = np.clip(V2, -np.percentile(np.abs(V2), 97), np.percentile(np.abs(V2), 97))
        res.field_("potential", "heatmap", t("Potentiel V(x, y, 0)", "Potential V(x, y, 0)"),
                   {"x": (g * 100).tolist(), "y": (g * 100).tolist(), "z": Vc.tolist(), "x_label": "x [cm]", "y_label": "y [cm]",
                    "z_label": "V [V]", "colorscale": "RdBu"})
        # champ 3D (grille 7³)
        g3 = np.linspace(-R, R, 7)
        G = np.stack(np.meshgrid(g3, g3, g3, indexing="ij"), axis=-1).reshape(-1, 3)
        dmin = np.min(np.linalg.norm(G[:, None, :] - pos[None], axis=-1), axis=1)
        G = G[dmin > 0.15 * R]
        E3, _ = field_point_charges(G, C)
        mag = np.linalg.norm(E3, axis=1)
        res.field_("field3d", "vectors3d", t("Champ électrique 3D", "3D electric field"),
                   {"origins": (G * 100).tolist(), "vectors": (E3 / np.maximum(mag[:, None], 1e-300)).tolist(), "magnitudes": mag.tolist(),
                    "charges": [{"pos": (c[1:] * 100).tolist(), "q": c[0] * 1e9} for c in C], "unit": "cm"})
        # potentiel sur l'axe x
        xs = np.linspace(-R, R, 801)
        _, Vx = field_point_charges(np.stack([xs, np.full_like(xs, 1e-4 * R), np.zeros_like(xs)], axis=1), C)
        lim = float(np.percentile(np.abs(Vx), 98))
        res.plot("axis", t("Potentiel le long de l'axe x", "Potential along the x axis"), "x [cm]", "V [V]",
                 [{"name": "V(x, 0, 0)", "x": xs * 100, "y": np.clip(Vx, -lim, lim), "mode": "lines"}])
        res.error(t("Erreur de quadrature du flux (Fibonacci, 20 000 points)", "Flux quadrature error (Fibonacci, 20 000 points)"),
                  abs(res.validation[0]["value"] - res.validation[0]["reference"]),
                  t("Écart au théorème de Gauss (V·m)", "Deviation from Gauss's theorem (V·m)"))

    def _capacitor(self, p: dict[str, Any], res: Result) -> None:
        n = p["grid"]
        V0 = p["voltage"]
        d = p["gap"] * 1e-2
        Lp = p["plate_length"] * 1e-2
        box = 2.0 * max(Lp, 4 * d)
        h = box / (n - 1)
        x = np.linspace(-box / 2, box / 2, n)
        X, Y = np.meshgrid(x, x, indexing="ij")
        top = (np.abs(Y - d / 2) < h / 2) & (np.abs(X) <= Lp / 2)
        bot = (np.abs(Y + d / 2) < h / 2) & (np.abs(X) <= Lp / 2)
        if not top.any() or not bot.any() or int(round(d / h)) < 4:
            raise ParamError("grille trop grossière pour l'écartement : augmenter grid ou d")
        fixed = top | bot
        fixed[0, :] = fixed[-1, :] = fixed[:, 0] = fixed[:, -1] = True
        V = np.zeros((n, n))
        V[top] = V0 / 2; V[bot] = -V0 / 2
        omega = 2 / (1 + math.sin(math.pi / n))
        ii, jj = np.indices((n, n))
        red = ((ii + jj) % 2 == 0) & ~fixed
        black = ((ii + jj) % 2 == 1) & ~fixed
        it = 0
        for it in range(1, 20001):
            for msk in (red, black):
                nb = np.zeros_like(V)
                nb[1:-1, 1:-1] = V[2:, 1:-1] + V[:-2, 1:-1] + V[1:-1, 2:] + V[1:-1, :-2]
                V[msk] = (1 - omega) * V[msk] + omega * 0.25 * nb[msk]
            if it % 50 == 0:
                lap = V[2:, 1:-1] + V[:-2, 1:-1] + V[1:-1, 2:] + V[1:-1, :-2] - 4 * V[1:-1, 1:-1]
                resid = float(np.max(np.abs(lap[~fixed[1:-1, 1:-1]])))
                if resid < 1e-9 * V0:
                    break
        Ey, Ex = np.gradient(-V, h, h)[1], np.gradient(-V, h, h)[0]
        c = n // 2
        E_center = float(abs(Ey[c, c]))
        E_an = V0 / d
        res.scalar("iterations", it, "", t("Itérations SOR", "SOR iterations"))
        res.scalar("residual", resid, "V", t("Résidu max de Laplace", "Max Laplace residual"))
        res.scalar("E_center", E_center, "V/m", t("Champ au centre", "Field at centre"))
        res.scalar("E_ideal", E_an, "V/m", t("Champ idéal V/d", "Ideal field V/d"))
        res.check(t("Convergence SOR (résidu)", "SOR convergence (residual)"), resid, 0.0, tol=1e-6 * V0, mode="abs", unit="V")
        tol = 0.03 + 2 * (d / Lp) ** 2 + 2 * h / d
        res.check(t("Champ central vs V/d (plaques infinies)", "Central field vs V/d (infinite plates)"), E_center, E_an, tol=tol,
                  unit="V/m", reference_label="V/d")
        # Gauss 2D : flux autour de la plaque supérieure → charge linéique ; comparer à ε₀E·L (approx. plaque infinie)
        # et vérifier que le flux à travers un contour vide est nul
        # contour rectangulaire à droite des plaques (aucune charge à l'intérieur)
        i0 = int(np.searchsorted(x, Lp / 2)) + 3
        i1 = n - 4
        j0, j1 = c - n // 8, c + n // 8
        inside_plate = i1 - i0 < 4 or fixed[i0:i1 + 1, j0:j1 + 1].any()
        if not inside_plate:
            flux = (np.sum(Ex[i1, j0:j1 + 1]) - np.sum(Ex[i0, j0:j1 + 1]) + np.sum(Ey[i0:i1 + 1, j1]) - np.sum(Ey[i0:i1 + 1, j0])) * h
            res.check(t("Gauss : flux nul à travers un contour sans charge", "Gauss: zero flux through a charge-free contour"),
                      float(abs(flux)), 0.0, tol=0.02 * E_an * (i1 - i0) * h, mode="abs", unit="V")
        res.error(t("Écart relatif au champ idéal (effets de bord + discrétisation)", "Relative deviation from ideal field (fringing + discretisation)"),
                  abs(E_center - E_an) / E_an, t("Comparaison à V/d", "Comparison to V/d"))
        ss = max(1, n // 100)
        res.field_("potential", "heatmap", t("Potentiel du condensateur", "Capacitor potential"),
                   {"x": (x[::ss] * 100).tolist(), "y": (x[::ss] * 100).tolist(), "z": V[::ss, ::ss].T.tolist(),
                    "x_label": "x [cm]", "y_label": "y [cm]", "z_label": "V [V]", "colorscale": "RdBu"})
        res.plot("centerline", t("Potentiel sur l'axe central", "Potential on the central axis"), "y [cm]", "V [V]",
                 [{"name": "V(0, y)", "x": x * 100, "y": V[c, :], "mode": "lines"},
                  {"name": "idéal / ideal", "x": x * 100, "y": np.clip(x / d * V0, -V0 / 2, V0 / 2) * (np.abs(x) <= d / 2) + 0 * x, "mode": "lines", "dash": "dash"}])


# =========================================================================== magnétostatique
def biot_savart(P: np.ndarray, wires: list[np.ndarray], I: float) -> np.ndarray:
    """Champ B (T) aux points P (m) pour des fils polygonaux fermés (segments, formule du milieu)."""
    B = np.zeros_like(P)
    for w in wires:
        dl = np.diff(w, axis=0)
        mid = 0.5 * (w[1:] + w[:-1])
        for k in range(0, len(dl), 256):
            r = P[:, None, :] - mid[None, k:k + 256, :]
            rn = np.linalg.norm(r, axis=-1)
            rn = np.maximum(rn, 1e-9)
            B += MU0 * I / (4 * math.pi) * np.sum(np.cross(dl[None, k:k + 256, :], r) / rn[..., None] ** 3, axis=1)
    return B


def loop_axis_field(z: np.ndarray, R: float, I: float, z0: float = 0.0) -> np.ndarray:
    return MU0 * I * R**2 / (2 * (R**2 + (z - z0) ** 2) ** 1.5)


@register
class Magnetostatics(Simulation):
    id = "magnetostatics"
    domain = "classical"
    title = t("Magnétostatique : spire et solénoïde (Biot–Savart)", "Magnetostatics: loop and solenoid (Biot–Savart)")
    summary = t("Intégration numérique de la loi de Biot–Savart, comparée au champ exact sur l'axe.",
                "Numerical integration of the Biot–Savart law, compared with the exact on-axis field.")
    equations = [
        r"\mathbf B(\mathbf r) = \frac{\mu_0 I}{4\pi}\oint\frac{d\mathbf l\times(\mathbf r-\mathbf r')}{|\mathbf r-\mathbf r'|^3}",
        r"B_z^{\text{spire}}(z) = \frac{\mu_0IR^2}{2(R^2+z^2)^{3/2}}",
        r"B_z^{\text{solénoïde}}(0) = \frac{\mu_0 nI}{2}\left(\cos\alpha_1+\cos\alpha_2\right)\xrightarrow{\ \ell\gg R\ }\mu_0nI",
    ]
    assumptions = [
        t("Fils filiformes, courant stationnaire, vide.", "Filamentary wires, steady current, vacuum."),
        t("Solénoïde modélisé par N spires circulaires coaxiales (pas d'hélicité).", "Solenoid modelled as N coaxial circular loops (no helicity)."),
        t("Discrétisation de chaque spire en segments (règle du point milieu).", "Each loop discretised into segments (midpoint rule)."),
    ]
    explanation = t(
        "Chaque spire est découpée en segments et la loi de Biot–Savart est sommée numériquement. Sur l'axe, le résultat "
        "est comparé à la formule exacte d'une spire (sommée sur les spires pour le solénoïde). L'erreur de "
        "discrétisation est estimée en doublant le nombre de segments. Au centre d'un solénoïde long, le champ tend vers "
        "$\\mu_0 n I$.",
        "Each loop is split into segments and the Biot–Savart law is summed numerically. On the axis the result is "
        "compared with the exact single-loop formula (summed over loops for the solenoid). Discretisation error is "
        "estimated by doubling the number of segments. At the centre of a long solenoid the field tends to $\\mu_0 n I$.")
    params = [
        Param("config", t("Configuration", "Configuration"), "loop", kind="choice", choices=["loop", "solenoid", "helmholtz"]),
        Param("R", t("Rayon R", "Radius R"), 5.0, unit="cm", min=0.1, max=100.0),
        Param("I", t("Courant I", "Current I"), 1.0, unit="A", min=-1000.0, max=1000.0),
        Param("turns", t("Nombre de spires (solénoïde)", "Number of turns (solenoid)"), 40, kind="int", min=2, max=400),
        Param("length", t("Longueur du solénoïde", "Solenoid length"), 30.0, unit="cm", min=0.5, max=500.0),
        Param("segments", t("Segments par spire", "Segments per loop"), 128, kind="int", min=8, max=2048),
    ]
    references = ["J. D. Jackson, Classical Electrodynamics, 3rd ed. (Wiley, 1999), ch. 5",
                  "D. J. Griffiths, Introduction to Electrodynamics, 4th ed. (CUP, 2017), ch. 5"]
    tags = ["biot-savart", "magnetic-field"]

    def _wires(self, p: dict[str, Any], nseg: int) -> tuple[list[np.ndarray], list[float]]:
        R = p["R"] * 1e-2
        phi = np.linspace(0, 2 * math.pi, nseg + 1)
        ring = lambda z0: np.stack([R * np.cos(phi), R * np.sin(phi), np.full_like(phi, z0)], axis=1)  # noqa: E731
        if p["config"] == "loop":
            zs = [0.0]
        elif p["config"] == "helmholtz":
            zs = [-R / 2, R / 2]
        else:
            Ls = p["length"] * 1e-2
            zs = list(np.linspace(-Ls / 2, Ls / 2, p["turns"]))
        return [ring(z0) for z0 in zs], zs

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        R, I = p["R"] * 1e-2, p["I"]
        nseg = p["segments"]
        wires, zs = self._wires(p, nseg)
        if len(wires) * nseg > 60000:
            raise ParamError("spires × segments > 60 000")
        span = max(3 * R, (max(zs) - min(zs)) * 1.5 + R)
        z = np.linspace(-span, span, 201)
        Pz = np.stack([np.zeros_like(z), np.zeros_like(z), z], axis=1)
        Bnum = biot_savart(Pz, wires, I)[:, 2]
        Bex = sum(loop_axis_field(z, R, I, z0) for z0 in zs)
        Bmax = float(np.max(np.abs(Bex)))
        dev = float(np.max(np.abs(Bnum - Bex))) / Bmax
        res.check(t("B sur l'axe : Biot–Savart numérique vs exact", "On-axis B: numerical Biot–Savart vs exact"), dev, 0.0,
                  tol=50.0 / nseg**2, mode="abs", reference_label="μ₀IR²/2(R²+z²)^{3/2}")
        wires2, _ = self._wires(p, 2 * nseg)
        Bnum2 = biot_savart(Pz, wires2, I)[:, 2]
        res.error(t("Erreur de discrétisation (segments ×2)", "Discretisation error (segments ×2)"),
                  float(np.max(np.abs(Bnum - Bnum2))) * 4 / 3 / Bmax, t("Richardson, règle du point milieu O(1/n²), relatif", "Richardson, midpoint rule O(1/n²), relative"))
        B0 = float(Bex[100])
        res.scalar("B_center", B0 * 1e6, "µT", t("B au centre", "B at centre"))
        if p["config"] == "solenoid":
            Ls = p["length"] * 1e-2
            sp = Ls / (p["turns"] - 1)          # pas entre spires
            nlin = 1 / sp                        # densité linéique de spires
            Leff = Ls + sp                       # chaque spire représente une tranche de largeur sp
            # formule continue (cos α) — approximation de spires discrètes
            Bcont = MU0 * nlin * I * (Leff / 2) / math.sqrt((Leff / 2) ** 2 + R**2)
            res.scalar("B_infinite", MU0 * nlin * I * 1e6, "µT", t("μ₀nI (solénoïde infini)", "μ₀nI (infinite solenoid)"))
            res.check(t("Centre : spires discrètes vs solénoïde continu fini", "Centre: discrete loops vs finite continuous solenoid"),
                      B0, Bcont, tol=1e-3 + 2 * math.exp(-2 * math.pi * R / sp), reference_label="μ₀nI cos α")
        idx = downsample(z, 800)
        res.plot("axis", t("Champ sur l'axe Bz(z)", "On-axis field Bz(z)"), "z [cm]", "Bz [µT]",
                 [{"name": "Biot–Savart", "x": z[idx] * 100, "y": Bnum[idx] * 1e6, "mode": "markers"},
                  {"name": "exact", "x": z[idx] * 100, "y": Bex[idx] * 1e6, "mode": "lines"}])
        # champ 3D dans le plan xz et vue 3D
        g = np.linspace(-span, span, 9)
        G = np.stack(np.meshgrid(g, np.array([0.0]), g, indexing="ij"), axis=-1).reshape(-1, 3)
        G = G[np.min([np.abs(np.hypot(G[:, 0], G[:, 1]) - R) + np.abs(G[:, 2] - z0) for z0 in zs], axis=0) > 0.15 * R]
        B3 = biot_savart(G, wires, I)
        mag = np.linalg.norm(B3, axis=1)
        sub = max(1, len(wires) // 12)
        res.field_("field3d", "vectors3d", t("Champ magnétique (plan xz)", "Magnetic field (xz plane)"),
                   {"origins": (G * 100).tolist(), "vectors": (B3 / np.maximum(mag[:, None], 1e-300)).tolist(),
                    "magnitudes": mag.tolist(), "wires": [(w[::max(1, nseg // 64)] * 100).tolist() for w in wires[::sub]], "unit": "cm"})
