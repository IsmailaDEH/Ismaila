"""Dynamique quantique 1D : paquet d'ondes (Crank–Nicolson), oscillateur harmonique, effet tunnel.

Unités : énergies en eV, longueurs en nm, temps en fs, particule = électron.
Implémentation maison NumPy/SciPy (QuTiP n'est pas requis).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import splu

from app.core.i18n import t
from app.sim.base import Param, ParamError, Result, Simulation, downsample, register
from app.sim.quantum import EV, HB2M, HBAR

HBAR_EVFS = HBAR / EV * 1e15  # ħ en eV·fs ≈ 0.6582119569


# --------------------------------------------------------------------------- outils analytiques
def barrier_transmission(E: np.ndarray | float, V0: float, a: float) -> np.ndarray:
    """Transmission exacte d'une onde plane sur une barrière rectangulaire (hauteur V0, largeur a)."""
    E = np.atleast_1d(np.asarray(E, dtype=float))
    T = np.empty_like(E)
    for i, e in enumerate(E):
        if e <= 0:
            T[i] = 0.0
            continue
        if V0 == 0:
            T[i] = 1.0
        elif abs(e - V0) < 1e-12 * max(V0, 1):
            T[i] = 1.0 / (1.0 + V0 * a * a / (4 * HB2M))
        elif e < V0:
            kap = math.sqrt((V0 - e) / HB2M)
            s = math.sinh(kap * a)
            T[i] = 1.0 / (1.0 + V0**2 * s * s / (4 * e * (V0 - e)))
        else:
            kp = math.sqrt((e - V0) / HB2M)
            s = math.sin(kp * a)
            T[i] = 1.0 / (1.0 + V0**2 * s * s / (4 * e * (e - V0)))
    return T


def step_transmission(E: np.ndarray | float, V0: float) -> np.ndarray:
    E = np.atleast_1d(np.asarray(E, dtype=float))
    out = np.zeros_like(E)
    m = E > V0
    k = np.sqrt(np.clip(E[m], 0, None) / HB2M)
    kp = np.sqrt((E[m] - V0) / HB2M)
    out[m] = 4 * k * kp / (k + kp) ** 2
    return out


def transfer_matrix(E: float, edges: list[float], V: list[float]) -> tuple[float, float]:
    """Transmission/réflexion pour un potentiel constant par morceaux.

    ``V`` a len(edges)+1 valeurs : V[0] pour x<edges[0], …, V[-1] pour x>edges[-1].
    Renvoie (T, R) pour une onde incidente depuis la gauche (V[0] = V[-1] requis pour T=|t|²).
    """
    ks = []
    for v in V:
        k = np.sqrt(complex((E - v) / HB2M))
        if abs(k) < 1e-12:
            k = 1e-12 + 0j
        ks.append(k)

    def P(k: complex, x: float) -> np.ndarray:
        e1, e2 = np.exp(1j * k * x), np.exp(-1j * k * x)
        return np.array([[e1, e2], [1j * k * e1, -1j * k * e2]])

    c = np.array([1.0 + 0j, 0.0 + 0j])  # région de droite : onde transmise seule (amplitude 1)
    for j in range(len(edges) - 1, -1, -1):
        x = edges[j]
        c = np.linalg.solve(P(ks[j], x), P(ks[j + 1], x) @ c)
    A, B = c
    t_amp = 1.0 / A
    r_amp = B / A
    kin, kout = ks[0], ks[-1]
    T = float((kout.real / kin.real) * abs(t_amp) ** 2) if kout.imag == 0 or abs(kout.imag) < 1e-14 else 0.0
    R = float(abs(r_amp) ** 2)
    return T, R


def ho_eigenfunctions(x: np.ndarray, x0: float, nmax: int) -> np.ndarray:
    """ψ_n(x), n=0..nmax, par récurrence stable des fonctions de Hermite normalisées."""
    xi = x / x0
    psi = np.zeros((nmax + 1, len(x)))
    psi[0] = np.pi ** -0.25 / math.sqrt(x0) * np.exp(-xi**2 / 2)
    if nmax >= 1:
        psi[1] = math.sqrt(2.0) * xi * psi[0]
    for n in range(1, nmax):
        psi[n + 1] = math.sqrt(2.0 / (n + 1)) * xi * psi[n] - math.sqrt(n / (n + 1)) * psi[n - 1]
    return psi


def _r(a: np.ndarray, d: int = 5) -> list[float]:
    return np.round(np.asarray(a, dtype=float), d).tolist()


# --------------------------------------------------------------------------- 1. paquet d'ondes
@register
class TDSEWavepacket(Simulation):
    id = "tdse-wavepacket"
    domain = "quantum"
    title = t("Paquet d'ondes : Schrödinger dépendant du temps", "Wave packet: time-dependent Schrödinger")
    summary = t("Évolution d'un paquet gaussien (Crank–Nicolson) : barrière, marche, particule libre, oscillateur.",
                "Gaussian wave-packet evolution (Crank–Nicolson): barrier, step, free particle, oscillator.")
    equations = [
        r"i\hbar\,\partial_t\psi = -\frac{\hbar^2}{2m_e}\partial_x^2\psi + V(x)\psi",
        r"\left(1+\tfrac{i\Delta t}{2\hbar}H\right)\psi^{n+1} = \left(1-\tfrac{i\Delta t}{2\hbar}H\right)\psi^{n}",
        r"\psi(x,0) = (2\pi\sigma^2)^{-1/4}\,e^{-(x-x_0)^2/4\sigma^2 + ik_0x},\quad E_0=\frac{\hbar^2k_0^2}{2m_e}",
        r"\sigma(t) = \sigma\sqrt{1+\left(\frac{\hbar t}{2m_e\sigma^2}\right)^2}",
        r"T(E<V_0) = \left[1+\frac{V_0^2\sinh^2(\kappa a)}{4E(V_0-E)}\right]^{-1},\ \kappa=\sqrt{2m_e(V_0-E)}/\hbar",
    ]
    assumptions = [
        t("Électron non relativiste, 1D, sans spin ; domaine [−L/2, L/2] à murs infinis.",
          "Non-relativistic spinless electron in 1D; domain [−L/2, L/2] with hard walls."),
        t("Crank–Nicolson : unitaire (norme conservée exactement), erreur O(Δt²) sur la phase, O(Δx²) en espace.",
          "Crank–Nicolson: unitary (norm exactly conserved), O(Δt²) phase error, O(Δx²) in space."),
        t("La durée est choisie pour que le paquet interagisse avec le potentiel sans atteindre les bords.",
          "The duration is chosen so the packet interacts with the potential without reaching the walls."),
    ]
    explanation = t(
        "Le paquet gaussien est propagé avec le schéma de Crank–Nicolson, qui est l'approximant de Cayley "
        "de $e^{-iH\\Delta t/\\hbar}$ : il est unitaire, donc la norme et l'énergie (discrètes) sont conservées. "
        "Sur une barrière, la probabilité transmise mesurée à la fin est comparée au coefficient $T(E)$ "
        "d'une onde plane **moyenné sur la distribution en $k$ du paquet** ($\\sigma_k = 1/2\\sigma$) : un paquet "
        "n'est pas une onde plane, et $T(E_0)$ seul peut différer notablement quand $T$ varie vite avec $E$. "
        "Les deux valeurs sont affichées.",
        "The Gaussian packet is propagated with the Crank–Nicolson scheme, the Cayley approximant of "
        "$e^{-iH\\Delta t/\\hbar}$: it is unitary, so the (discrete) norm and energy are conserved. "
        "On a barrier, the transmitted probability measured at the end is compared with the plane-wave "
        "$T(E)$ **averaged over the packet's $k$ distribution** ($\\sigma_k = 1/2\\sigma$): a packet is not a "
        "plane wave, and $T(E_0)$ alone may differ noticeably when $T$ varies quickly with $E$. Both are shown.")
    params = [
        Param("potential", t("Potentiel", "Potential"), "barrier", kind="choice", choices=["barrier", "step", "free", "harmonic"]),
        Param("E0", t("Énergie moyenne E₀", "Mean energy E₀"), 0.4, unit="eV", min=0.005, max=20.0, step=0.005),
        Param("V0", t("Hauteur V₀", "Height V₀"), 0.5, unit="eV", min=0.0, max=20.0, step=0.01),
        Param("a", t("Largeur de barrière a", "Barrier width a"), 1.0, unit="nm", min=0.05, max=20.0, step=0.05),
        Param("sigma", t("Largeur du paquet σ", "Packet width σ"), 5.0, unit="nm", min=0.5, max=30.0, step=0.1),
        Param("hbar_omega", t("ħω (oscillateur)", "ħω (oscillator)"), 0.05, unit="eV", min=0.001, max=2.0, step=0.001),
        Param("L", t("Taille du domaine L", "Domain size L"), 200.0, unit="nm", min=20.0, max=1000.0, step=1.0),
        Param("N", t("Points de grille", "Grid points"), 4000, kind="int", min=200, max=12000),
        Param("dt", t("Pas de temps Δt", "Time step Δt"), 0.1, unit="fs", min=0.001, max=5.0, step=0.001),
        Param("n_frames", t("Images d'animation", "Animation frames"), 60, kind="int", min=10, max=150),
    ]
    references = ["D. J. Griffiths, Introduction to Quantum Mechanics, 3rd ed. (CUP, 2018)",
                  "A. Goldberg, H. M. Schey, J. L. Schwartz, Am. J. Phys. 35, 177 (1967)",
                  "W. H. Press et al., Numerical Recipes, 3rd ed., §20.2 (CUP, 2007)"]
    tags = ["crank-nicolson", "tunnelling", "wave-packet"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        kind, E0, V0, a, sig, L, N, dt = (p["potential"], p["E0"], p["V0"], p["a"], p["sigma"],
                                          p["L"], p["N"], p["dt"])
        x = np.linspace(-L / 2, L / 2, N + 2)[1:-1]
        dx = x[1] - x[0]
        k0 = math.sqrt(E0 / HB2M)
        if k0 * dx > 0.5:
            raise ParamError(f"grille trop grossière : k₀Δx = {k0*dx:.2f} > 0.5 ; augmenter N ou réduire E₀")
        if sig > 0.15 * L:
            raise ParamError("σ trop grand devant L (σ ≤ 0.15 L)")
        if kind == "barrier":
            V = np.where(np.abs(x) <= a / 2, V0, 0.0)
        elif kind == "step":
            V = np.where(x >= 0, V0, 0.0)
        elif kind == "harmonic":
            V = p["hbar_omega"] ** 2 * x**2 / (4 * HB2M)
        else:
            V = np.zeros_like(x)
        if kind == "harmonic":
            # état cohérent : gaussienne de largeur fondamentale σ₀ = √(ħ/2mω), déplacée de 2σ (param. σ)
            sig = math.sqrt(HB2M / p["hbar_omega"])
            x0 = -min(0.2 * L, 2 * p["sigma"])
        else:
            x0 = -0.2 * L
        k_init = k0 if kind != "harmonic" else 0.0
        if kind == "harmonic":
            # nombre d'onde maximal atteint : m ω |x₀| / ħ, plus l'étalement 2σ_k
            k0 = abs(x0) * p["hbar_omega"] / (2 * HB2M) + 1.0 / sig
            if k0 * dx > 0.5:
                raise ParamError(f"grille trop grossière pour l'oscillateur : k_maxΔx = {k0*dx:.2f} > 0.5 ; augmenter N")
        psi = (2 * np.pi * sig**2) ** -0.25 * np.exp(-(x - x0) ** 2 / (4 * sig**2) + 1j * k_init * x)
        psi /= math.sqrt(float(np.sum(np.abs(psi) ** 2) * dx))
        v = 2 * HB2M * k0 / HBAR_EVFS  # vitesse de groupe nm/fs
        # erreur de fréquence de Crank–Nicolson : ω_eff/ω − 1 ≈ −(EΔt/2ħ)² → on borne EΔt/2ħ ≤ 0.03
        E_est = float(np.sum(np.abs(psi) ** 2 * V) * dx) + (E0 if kind != "harmonic" else p["hbar_omega"] / 2)
        dt = min(dt, 0.06 * HBAR_EVFS / max(E_est, 1e-6))
        res.scalar("dt_used", dt, "fs", t("Pas de temps utilisé", "Time step used"))
        if kind == "harmonic":
            omega = p["hbar_omega"] / HBAR_EVFS
            t_end = 2 * math.pi / omega  # une période
        else:
            t_end = 0.4 * L / v
        n_steps = int(math.ceil(t_end / dt))
        if n_steps > 20000:
            raise ParamError(f"trop de pas de temps ({n_steps}) ; augmenter Δt ou E₀")
        c = HB2M / dx**2
        H = diags([-c * np.ones(N - 1), 2 * c + V, -c * np.ones(N - 1)], [-1, 0, 1], format="csc")
        A = (diags([np.ones(N)], [0], format="csc") + 0.5j * dt / HBAR_EVFS * H).tocsc()
        B = (diags([np.ones(N)], [0], format="csc") - 0.5j * dt / HBAR_EVFS * H).tocsc()
        lu = splu(A)

        def energy(ph: np.ndarray) -> float:
            return float(np.real(np.vdot(ph, H @ ph)) * dx)

        E_init = energy(psi)
        n_frames = p["n_frames"]
        frame_steps = set(np.linspace(0, n_steps, n_frames).astype(int).tolist())
        idx = downsample(x, 400)
        frames, times, norms, energies, xs_mean, widths = [], [], [], [], [], []
        dens0max = float(np.max(np.abs(psi) ** 2))
        Vmax = float(np.max(V)) if np.max(V) > 0 else 1.0
        Vscaled = V[idx] / Vmax * dens0max * 1.1 if kind != "free" else np.zeros(len(idx))
        for step in range(n_steps + 1):
            if step in frame_steps:
                rho = np.abs(psi) ** 2
                tt = step * dt
                nrm = float(rho.sum() * dx)
                xm = float(np.sum(x * rho) * dx / nrm)
                w = math.sqrt(max(float(np.sum((x - xm) ** 2 * rho) * dx / nrm), 0.0))
                times.append(tt); norms.append(nrm); energies.append(energy(psi)); xs_mean.append(xm); widths.append(w)
                frames.append({"t": round(tt, 4), "traces": [
                    {"name": "|ψ|²", "x": _r(x[idx], 4), "y": _r(rho[idx])},
                    {"name": "Re ψ", "x": _r(x[idx], 4), "y": _r(np.real(psi[idx]) * math.sqrt(dens0max))},
                    {"name": "V (échelle / scaled)", "x": _r(x[idx], 4), "y": _r(Vscaled)},
                ]})
            if step < n_steps:
                psi = lu.solve(B @ psi)
        res.animation = {"kind": "lines", "dt": float(t_end / max(n_frames - 1, 1)), "time_unit": "fs",
                         "x_label": "x [nm]", "y_label": "|ψ|² [1/nm]", "frames": frames}
        norm_err = max(abs(nv - norms[0]) for nv in norms)
        E_err = max(abs(e - E_init) for e in energies) / abs(E_init)
        res.check(t("Conservation de la norme", "Norm conservation"), norms[-1], norms[0], tol=1e-8, mode="abs",
                  reference_label="CN unitaire / unitary CN")
        res.check(t("Conservation de l'énergie", "Energy conservation"), energies[-1], E_init, tol=1e-6, mode="rel",
                  unit="eV", reference_label="⟨H⟩(0)")
        res.error(t("Dérive max de la norme", "Max norm drift"), norm_err, t("max |N(t)−N(0)|", "max |N(t)−N(0)|"))
        res.error(t("Erreur de phase par pas (ωΔt)³/12", "Phase error per step (ωΔt)³/12"),
                  (E0 / HBAR_EVFS * dt) ** 3 / 12, t("Développement de l'approximant de Cayley", "Cayley-approximant expansion"))
        res.scalar("E_mean", E_init, "eV", t("Énergie moyenne ⟨H⟩", "Mean energy ⟨H⟩"))
        res.scalar("v_group", v, "nm/fs", t("Vitesse de groupe ħk₀/m", "Group velocity ħk₀/m"))
        res.scalar("t_end", t_end, "fs", t("Durée simulée", "Simulated time"))
        res.plot("norm_energy", t("Norme et énergie", "Norm and energy"), "t [fs]", "valeur relative / relative value",
                 [{"name": "N(t)", "x": times, "y": norms, "mode": "lines"},
                  {"name": "⟨H⟩(t)/⟨H⟩(0)", "x": times, "y": [e / E_init for e in energies], "mode": "lines"}])
        res.plot("position", t("Position moyenne et largeur", "Mean position and width"), "t [fs]", "[nm]",
                 [{"name": "⟨x⟩", "x": times, "y": xs_mean, "mode": "lines"},
                  {"name": "Δx", "x": times, "y": widths, "mode": "lines"}])
        # dispersion numérique du laplacien discret : v_num/v = sin(k₀Δx)/(k₀Δx) ≈ 1 − (k₀Δx)²/6
        disp = (k0 * dx) ** 2 / 6
        res.error(t("Dispersion numérique relative (k₀Δx)²/6", "Relative numerical dispersion (k₀Δx)²/6"), disp,
                  t("Relation de dispersion du laplacien à 3 points", "Dispersion relation of the 3-point Laplacian"))
        if kind == "harmonic":
            xcl = x0 * np.cos(p["hbar_omega"] / HBAR_EVFS * np.array(times))
            dev = float(np.max(np.abs(np.array(xs_mean) - xcl)))
            # erreur de fréquence CN relative (EΔt/2ħ)², cumulée sur une période
            cn = 2 * math.pi * (E_init * dt / (2 * HBAR_EVFS)) ** 2
            res.check(t("Ehrenfest : ⟨x⟩(t) = x₀cos ωt", "Ehrenfest: ⟨x⟩(t) = x₀cos ωt"), dev, 0.0,
                      tol=abs(x0) * (0.005 + math.pi * disp + 1.5 * cn), mode="abs", unit="nm",
                      reference_label="x₀ cos ωt")
            res.check(t("Largeur constante (état cohérent)", "Constant width (coherent state)"), max(widths), sig,
                      tol=0.01 + math.pi * disp + 1.5 * cn, mode="rel", unit="nm", reference_label="√(ħ/2mω)")
            res.plot("ehrenfest", t("Théorème d'Ehrenfest", "Ehrenfest theorem"), "t [fs]", "⟨x⟩ [nm]",
                     [{"name": "simulation", "x": times, "y": xs_mean, "mode": "markers"},
                      {"name": "x₀ cos ωt", "x": times, "y": xcl.tolist(), "mode": "lines", "dash": "dash"}])
        if kind == "free":
            sig_th = [sig * math.sqrt(1 + (HB2M * tt / (HBAR_EVFS * sig**2)) ** 2) for tt in times]
            res.plot("width", t("Étalement du paquet libre", "Free packet spreading"), "t [fs]", "Δx [nm]",
                     [{"name": "simulation", "x": times, "y": widths, "mode": "markers"},
                      {"name": "σ(t) exact", "x": times, "y": sig_th, "mode": "lines", "dash": "dash"}])
            res.check(t("Largeur finale vs σ(t) analytique", "Final width vs analytic σ(t)"), widths[-1], sig_th[-1],
                      tol=2 * disp + 2e-3, mode="rel", unit="nm", reference_label="σ√(1+(ħt/2mσ²)²)")
            res.check(t("Vitesse de groupe", "Group velocity"), (xs_mean[-1] - xs_mean[0]) / t_end, v, tol=2 * disp + 1e-3,
                      unit="nm/fs", reference_label="ħk₀/m")
        if kind in ("barrier", "step"):
            rho = np.abs(psi) ** 2
            x_cut = a / 2 if kind == "barrier" else 0.0
            T_num = float(np.sum(rho[x > x_cut]) * dx)
            sk = 1 / (2 * sig)
            ks = np.linspace(max(k0 - 6 * sk, 1e-6), k0 + 6 * sk, 1201)
            wk = np.exp(-((ks - k0) ** 2) / (2 * sk**2))
            Eks = HB2M * ks**2
            Tk = barrier_transmission(Eks, V0, a) if kind == "barrier" else step_transmission(Eks, V0)
            T_avg = float(np.trapezoid(wk * Tk, ks) / np.trapezoid(wk, ks))
            T_plane = float((barrier_transmission(E0, V0, a) if kind == "barrier" else step_transmission(E0, V0))[0])
            res.scalar("T_sim", T_num, "", t("Transmission simulée", "Simulated transmission"))
            res.scalar("T_avg", T_avg, "", t("T moyenné sur le paquet (analytique)", "Packet-averaged T (analytic)"))
            res.scalar("T_plane", T_plane, "", t("T(E₀) onde plane", "Plane-wave T(E₀)"))
            res.check(t("Transmission vs T(E) moyenné sur k", "Transmission vs k-averaged T(E)"), T_num, T_avg,
                      tol=max(0.01, 0.03 * T_avg), mode="abs", reference_label="∫|φ(k)|² T(E_k) dk")
            if abs(T_plane - T_avg) > 0.02:
                res.note(t(f"T(E₀) onde plane = {T_plane:.3f} diffère de la moyenne sur le paquet ({T_avg:.3f}) : "
                           "augmenter σ réduit l'étalement en k.",
                           f"Plane-wave T(E₀) = {T_plane:.3f} differs from the packet average ({T_avg:.3f}): "
                           "increasing σ reduces the k spread."))
            Eg = np.linspace(0.002, max(3 * V0, 2 * E0, 0.05), 400)
            Tg = barrier_transmission(Eg, V0, a) if kind == "barrier" else step_transmission(Eg, V0)
            res.plot("T_of_E", t("Coefficient de transmission T(E) (onde plane)", "Transmission coefficient T(E) (plane wave)"),
                     "E [eV]", "T", [{"name": "T(E) exact", "x": Eg.tolist(), "y": Tg.tolist(), "mode": "lines"},
                                     {"name": "simulation", "x": [E0], "y": [T_num], "mode": "markers"}])
        res.plot("final", t("Densité finale", "Final density"), "x [nm]", "|ψ|² [1/nm]",
                 [{"name": "|ψ(x,t_f)|²", "x": x[idx].tolist(), "y": (np.abs(psi[idx]) ** 2).tolist(), "mode": "lines"}])


# --------------------------------------------------------------------------- 2. oscillateur harmonique
@register
class HarmonicOscillator(Simulation):
    id = "harmonic-oscillator"
    domain = "quantum"
    title = t("Oscillateur harmonique quantique", "Quantum harmonic oscillator")
    summary = t("États propres de Hermite et évolution d'un état cohérent (mouvement quasi classique).",
                "Hermite eigenstates and coherent-state evolution (quasi-classical motion).")
    equations = [
        r"H = \frac{p^2}{2m_e} + \frac12 m_e\omega^2x^2,\qquad E_n = \hbar\omega\left(n+\tfrac12\right)",
        r"\psi_n(x) = \frac{1}{\sqrt{2^n n!}}\frac{1}{\pi^{1/4}\sqrt{x_0}}H_n\!\left(\frac{x}{x_0}\right)e^{-x^2/2x_0^2},\quad x_0=\sqrt{\hbar/m_e\omega}",
        r"|\alpha\rangle = e^{-|\alpha|^2/2}\sum_n \frac{\alpha^n}{\sqrt{n!}}|n\rangle,\quad P(n)=e^{-|\alpha|^2}\frac{|\alpha|^{2n}}{n!}",
        r"\langle x\rangle(t) = \sqrt2\,x_0|\alpha|\cos(\omega t-\arg\alpha),\qquad \Delta x\,\Delta p = \hbar/2",
    ]
    assumptions = [
        t("Électron dans un potentiel parabolique parfait, 1D.", "Electron in a perfect parabolic potential, 1D."),
        t("État cohérent développé sur les n_max premiers états de Fock (troncature contrôlée).",
          "Coherent state expanded on the first n_max Fock states (controlled truncation)."),
        t("Fonctions propres évaluées par la récurrence stable de Hermite ; dérivées par différences finies.",
          "Eigenfunctions via the stable Hermite recurrence; derivatives by finite differences."),
    ]
    explanation = t(
        "Un état cohérent $|\\alpha\\rangle$ est un paquet gaussien qui oscille sans se déformer : sa position moyenne suit "
        "exactement la trajectoire classique et il sature l'inégalité de Heisenberg. Le calcul superpose les états "
        "propres avec les phases $e^{-iE_nt/\\hbar}$, puis mesure $\\langle x\\rangle$, $\\Delta x$, $\\Delta p$ et "
        "$\\langle H\\rangle$ sur la grille et les compare aux résultats analytiques.",
        "A coherent state $|\\alpha\\rangle$ is a Gaussian packet that oscillates without deforming: its mean position "
        "follows the classical trajectory exactly and it saturates Heisenberg's inequality. The computation superposes "
        "eigenstates with phases $e^{-iE_nt/\\hbar}$, then measures $\\langle x\\rangle$, $\\Delta x$, $\\Delta p$ and "
        "$\\langle H\\rangle$ on the grid and compares them with analytic results.")
    params = [
        Param("hbar_omega", t("Énergie ħω", "Energy ħω"), 0.1, unit="eV", min=0.001, max=5.0, step=0.001),
        Param("alpha", t("|α| (amplitude cohérente)", "|α| (coherent amplitude)"), 2.0, min=0.0, max=6.0, step=0.05),
        Param("phase", t("arg α", "arg α"), 0.0, unit="rad", min=-math.pi, max=math.pi, step=0.01),
        Param("n_show", t("États propres affichés", "Eigenstates shown"), 5, kind="int", min=1, max=20),
        Param("n_max", t("Troncature de Fock", "Fock truncation"), 80, kind="int", min=10, max=150),
        Param("n_frames", t("Images d'animation", "Animation frames"), 60, kind="int", min=10, max=150),
    ]
    references = ["R. J. Glauber, Phys. Rev. 131, 2766 (1963)",
                  "C. Cohen-Tannoudji, B. Diu, F. Laloë, Mécanique quantique, ch. V (Hermann, 1973)"]
    tags = ["coherent-state", "hermite"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        hw, amp, ph, nmax = p["hbar_omega"], p["alpha"], p["phase"], p["n_max"]
        if amp**2 + 8 * amp + 10 > nmax:
            raise ParamError("n_max trop petit pour |α| (n_max ≥ |α|² + 8|α| + 10)")
        x0 = math.sqrt(2 * HB2M / hw)  # nm
        omega = hw / HBAR_EVFS          # rad/fs
        xmax = x0 * (math.sqrt(2) * amp + 6 + math.sqrt(2 * p["n_show"] + 1))
        x = np.linspace(-xmax, xmax, 2001)
        dx = x[1] - x[0]
        psi_n = ho_eigenfunctions(x, x0, nmax)
        S = psi_n[: p["n_show"] + 1] @ psi_n[: p["n_show"] + 1].T * dx
        ortho = float(np.max(np.abs(S - np.eye(S.shape[0]))))
        res.check(t("Orthonormalité des ψₙ", "Orthonormality of ψₙ"), ortho, 0.0, tol=1e-8, mode="abs")
        alpha = amp * np.exp(1j * ph)
        n = np.arange(nmax + 1)
        from scipy.special import gammaln
        logc = -amp**2 / 2 + n * (math.log(amp) if amp > 0 else 0.0) - 0.5 * gammaln(n + 1)
        c = np.exp(logc) * np.exp(1j * ph * n) if amp > 0 else (n == 0).astype(complex)
        trunc = 1 - float(np.sum(np.abs(c) ** 2))
        res.error(t("Poids hors troncature de Fock", "Weight beyond Fock truncation"), abs(trunc),
                  t("1 − Σ|cₙ|²", "1 − Σ|cₙ|²"))
        T_per = 2 * math.pi / omega
        ts = np.linspace(0, 1.5 * T_per, p["n_frames"])
        xm, dxs, dps, Es = [], [], [], []
        frames = []
        idx = downsample(x, 400)
        V = 0.5 * hw * (x / x0) ** 2  # eV
        for tt in ts:
            psi = (c * np.exp(-1j * (n + 0.5) * omega * tt)) @ psi_n
            rho = np.abs(psi) ** 2
            mx = float(np.sum(x * rho) * dx)
            sx = math.sqrt(max(float(np.sum((x - mx) ** 2 * rho) * dx), 0.0))
            dpsi = np.gradient(psi, dx)
            d2 = np.gradient(dpsi, dx)
            mp = float(np.real(-1j * np.sum(np.conj(psi) * dpsi) * dx))   # ⟨p⟩/ħ en 1/nm
            p2 = float(np.real(np.sum(np.abs(dpsi) ** 2) * dx))          # ⟨p²⟩/ħ²
            sp = math.sqrt(max(p2 - mp**2, 0.0))
            En = float(np.real(np.sum(np.conj(psi) * (-HB2M * d2 + V * psi)) * dx))
            xm.append(mx); dxs.append(sx); dps.append(sp); Es.append(En)
            frames.append({"t": round(float(tt), 4), "traces": [
                {"name": "|ψ|²", "x": _r(x[idx], 4), "y": _r(rho[idx])},
                {"name": "Re ψ", "x": _r(x[idx], 4), "y": _r(np.real(psi[idx]))},
            ]})
        res.animation = {"kind": "lines", "dt": float(ts[1] - ts[0]), "time_unit": "fs", "x_label": "x [nm]",
                         "y_label": "|ψ|² [1/nm]", "frames": frames}
        x_cl = math.sqrt(2) * x0 * amp * np.cos(omega * ts - ph)
        dev = float(np.max(np.abs(np.array(xm) - x_cl)))
        res.check(t("⟨x⟩(t) vs trajectoire classique", "⟨x⟩(t) vs classical trajectory"), dev, 0.0,
                  tol=1e-3 * x0 + 1e-9, mode="abs", unit="nm", reference_label="√2 x₀|α|cos(ωt−φ)")
        heis = float(np.mean(np.array(dxs) * np.array(dps)))  # en unités de ħ
        res.check(t("Δx·Δp / ħ (état cohérent)", "Δx·Δp / ħ (coherent state)"), heis, 0.5, tol=2e-3, mode="rel",
                  reference_label="ħ/2")
        E_th = hw * (amp**2 + 0.5)
        res.check(t("⟨H⟩ = ħω(|α|²+½)", "⟨H⟩ = ħω(|α|²+½)"), float(np.mean(Es)), E_th, tol=2e-3, mode="rel",
                  unit="eV", reference_label="ħω(|α|²+½)")
        res.scalar("x0", x0, "nm", t("Longueur caractéristique x₀", "Characteristic length x₀"))
        res.scalar("period", T_per, "fs", t("Période 2π/ω", "Period 2π/ω"))
        res.scalar("E_mean", E_th, "eV", t("Énergie moyenne", "Mean energy"))
        res.scalar("n_mean", amp**2, "", t("⟨n⟩ = |α|²", "⟨n⟩ = |α|²"))
        res.plot("x_t", t("Position moyenne", "Mean position"), "t [fs]", "⟨x⟩ [nm]",
                 [{"name": "quantique / quantum", "x": ts.tolist(), "y": xm, "mode": "markers"},
                  {"name": "classique / classical", "x": ts.tolist(), "y": x_cl.tolist(), "mode": "lines", "dash": "dash"}])
        res.plot("uncertainty", t("Relation d'incertitude", "Uncertainty relation"), "t [fs]", "Δx·Δp / ħ",
                 [{"name": "Δx·Δp/ħ", "x": ts.tolist(), "y": (np.array(dxs) * np.array(dps)).tolist(), "mode": "lines"},
                  {"name": "1/2", "x": [0, float(ts[-1])], "y": [0.5, 0.5], "mode": "lines", "dash": "dash"}])
        nshow = n[: max(int(amp**2 + 5 * amp + 6), 10)]
        Pn = np.abs(c[: len(nshow)]) ** 2
        res.plot("poisson", t("Distribution du nombre de quanta", "Number distribution"), "n", "P(n)",
                 [{"name": "|cₙ|²", "x": nshow.tolist(), "y": Pn.tolist(), "type": "bar"}])
        traces = [{"name": "V(x)", "x": x[idx].tolist(), "y": np.clip(V[idx], None, hw * (p["n_show"] + 2)).tolist(),
                   "mode": "lines", "color": "#94a3b8"}]
        for k in range(p["n_show"] + 1):
            traces.append({"name": f"ψ{k}", "x": x[idx].tolist(),
                           "y": (hw * (k + 0.5) + 0.4 * hw * psi_n[k, idx] * math.sqrt(x0)).tolist(), "mode": "lines"})
        res.plot("eigenstates", t("États propres (décalés de Eₙ)", "Eigenstates (offset by Eₙ)"), "x [nm]", "E [eV]", traces)
        res.field_("psi", "wave1d", t("États propres", "Eigenstates"),
                   {"x": x[idx].tolist(), "V": np.clip(V[idx], None, hw * (p["n_show"] + 2)).tolist(),
                    "E": [hw * (k + 0.5) for k in range(p["n_show"] + 1)],
                    "psi": psi_n[: p["n_show"] + 1, idx].tolist()})
        del alpha


# --------------------------------------------------------------------------- 3. effet tunnel
@register
class Tunneling(Simulation):
    id = "tunneling"
    domain = "quantum"
    title = t("Effet tunnel : barrières simple et double", "Tunnelling: single and double barriers")
    summary = t("Transmission T(E) par matrices de transfert ; résonances de la double barrière.",
                "Transmission T(E) via transfer matrices; double-barrier resonances.")
    equations = [
        r"\psi_j(x) = A_je^{ik_jx}+B_je^{-ik_jx},\quad k_j=\sqrt{2m_e(E-V_j)}/\hbar",
        r"\begin{pmatrix}A_{j}\\B_{j}\end{pmatrix} = P_j(x_j)^{-1}P_{j+1}(x_j)\begin{pmatrix}A_{j+1}\\B_{j+1}\end{pmatrix},\ P_j(x)=\begin{pmatrix}e^{ik_jx}&e^{-ik_jx}\\ik_je^{ik_jx}&-ik_je^{-ik_jx}\end{pmatrix}",
        r"T = |t|^2,\quad R=|r|^2,\quad T+R=1",
    ]
    assumptions = [
        t("Potentiel constant par morceaux, électron non relativiste, ondes planes stationnaires.",
          "Piecewise-constant potential, non-relativistic electron, stationary plane waves."),
        t("Masse effective = masse de l'électron libre (pas de modèle de bande).", "Effective mass = free electron mass (no band model)."),
    ]
    explanation = t(
        "La continuité de $\\psi$ et $\\psi'$ à chaque interface relie les amplitudes des régions voisines. "
        "Pour une double barrière, les états quasi liés du puits central produisent des pics de transmission "
        "(effet tunnel résonant) qui atteignent $T=1$ pour une structure symétrique. Le calcul est vérifié par "
        "la conservation du courant ($T+R=1$) et, pour une barrière simple, par la formule fermée.",
        "Continuity of $\\psi$ and $\\psi'$ at each interface links amplitudes of neighbouring regions. For a double "
        "barrier, quasi-bound states of the central well produce transmission peaks (resonant tunnelling) reaching "
        "$T=1$ for a symmetric structure. The computation is checked by current conservation ($T+R=1$) and, for a "
        "single barrier, by the closed-form formula.")
    params = [
        Param("structure", t("Structure", "Structure"), "double", kind="choice", choices=["single", "double"]),
        Param("V0", t("Hauteur V₀", "Height V₀"), 0.3, unit="eV", min=0.01, max=10.0, step=0.01),
        Param("a", t("Largeur de barrière a", "Barrier width a"), 1.0, unit="nm", min=0.05, max=10.0, step=0.05),
        Param("b", t("Largeur du puits b (double)", "Well width b (double)"), 5.0, unit="nm", min=0.2, max=50.0, step=0.1),
        Param("E_max", t("Énergie max", "Max energy"), 0.6, unit="eV", min=0.01, max=20.0, step=0.01),
        Param("n_E", t("Points en énergie", "Energy points"), 2000, kind="int", min=50, max=20000),
    ]
    references = ["R. Tsu, L. Esaki, Appl. Phys. Lett. 22, 562 (1973)",
                  "D. J. Griffiths, Introduction to Quantum Mechanics, 3rd ed., §2.6 (CUP, 2018)"]
    tags = ["transfer-matrix", "resonant-tunnelling"]

    @staticmethod
    def geometry(p: dict[str, Any]) -> tuple[list[float], list[float]]:
        a, b, V0 = p["a"], p["b"], p["V0"]
        if p["structure"] == "single":
            return [-a / 2, a / 2], [0.0, V0, 0.0]
        h = b / 2
        return [-h - a, -h, h, h + a], [0.0, V0, 0.0, V0, 0.0]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        edges, V = self.geometry(p)
        E = np.linspace(p["E_max"] / p["n_E"], p["E_max"], p["n_E"])
        TR = np.array([transfer_matrix(float(e), edges, V) for e in E])
        T, R = TR[:, 0], TR[:, 1]
        cons = float(np.max(np.abs(T + R - 1)))
        # conditionnement limité près de E ≈ V₀ (k → 0) : tolérance 1e-7
        res.check(t("Conservation du courant max|T+R−1|", "Current conservation max|T+R−1|"), cons, 0.0, tol=1e-7, mode="abs")
        if p["structure"] == "single":
            Tex = barrier_transmission(E, p["V0"], p["a"])
            dev = float(np.max(np.abs(T - Tex)))
            res.check(t("Matrice de transfert vs formule fermée", "Transfer matrix vs closed form"), dev, 0.0, tol=1e-9, mode="abs")
            traces = [{"name": "T(E) transfert", "x": E.tolist(), "y": T.tolist(), "mode": "lines"},
                      {"name": "T(E) formule", "x": E.tolist(), "y": Tex.tolist(), "mode": "lines", "dash": "dash"}]
        else:
            traces = [{"name": "T(E)", "x": E.tolist(), "y": T.tolist(), "mode": "lines"}]
            # recherche des résonances (maxima locaux) puis raffinement
            from scipy.optimize import minimize_scalar
            # maxima locaux de log T (les résonances étroites n'apparaissent que par leurs ailes lorentziennes)
            pk = [i for i in range(1, len(T) - 1) if T[i] > T[i - 1] and T[i] >= T[i + 1]]
            rows = []
            for i in pk:
                lo, hi = E[i - 1], E[i + 1]
                r = minimize_scalar(lambda e: -math.log(max(transfer_matrix(e, edges, V)[0], 1e-300)),
                                    bounds=(lo, hi), method="bounded", options={"xatol": 1e-13})
                Tpk = transfer_matrix(float(r.x), edges, V)[0]
                if Tpk > 0.5:
                    rows.append([len(rows) + 1, float(r.x), float(Tpk)])
                if len(rows) >= 8:
                    break
            if rows:
                res.table("resonances", t("Résonances", "Resonances"), ["#", "E_res [eV]", "T_max"], rows)
                below = [rw for rw in rows if rw[1] < p["V0"]]
                if below:
                    res.scalar("E_res1", below[0][1], "eV", t("Première résonance", "First resonance"))
                    res.check(t("T = 1 à la résonance (structure symétrique)", "T = 1 at resonance (symmetric structure)"),
                              below[0][2], 1.0, tol=1e-4, mode="abs")
                    E_inf = math.pi**2 * HB2M / p["b"] ** 2
                    res.scalar("E_inf_well", E_inf, "eV", t("Niveau du puits infini π²ħ²/2mb² (repère)", "Infinite-well level π²ħ²/2mb² (guide)"))
        res.plot("T_of_E", t("Transmission T(E)", "Transmission T(E)"), "E [eV]", "T", traces)
        res.plot("T_log", t("Transmission (échelle log)", "Transmission (log scale)"), "E [eV]", "T",
                 [{"name": "T(E)", "x": E.tolist(), "y": np.clip(T, 1e-300, None).tolist(), "mode": "lines"}], log_y=True)
        L0 = edges[0] - 3
        xs, vs = [L0], [V[0]]
        for j, e in enumerate(edges):
            xs += [e, e]
            vs += [V[j], V[j + 1]]
        xs.append(edges[-1] + 3)
        vs.append(V[-1])
        res.plot("profile", t("Profil de potentiel", "Potential profile"), "x [nm]", "V [eV]",
                 [{"name": "V(x)", "x": xs, "y": vs, "mode": "lines"}])
        Ts = float(transfer_matrix(p["E_max"] / 2, edges, V)[0])
        res.scalar("T_half", Ts, "", t("T(E_max/2)", "T(E_max/2)"))
        res.error(t("Résolution en énergie", "Energy resolution"), float(E[1] - E[0]), t("Pas de la grille en E", "E grid step"))
