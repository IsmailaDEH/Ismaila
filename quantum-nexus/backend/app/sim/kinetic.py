"""Processus stochastiques : Monte-Carlo cinétique (BKL/Gillespie) et marches aléatoires."""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from app.core.i18n import t
from app.sim.base import Param, ParamError, Result, Simulation, register

KB_EV = 8.617333262e-5  # eV/K (CODATA 2018)


def _fit_through_origin(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.sum(x * y) / np.sum(x * x))


@register
class KineticMonteCarlo(Simulation):
    id = "kinetic-monte-carlo"
    domain = "statistical"
    title = t("Monte-Carlo cinétique (BKL / Gillespie)", "Kinetic Monte Carlo (BKL / Gillespie)")
    summary = t("Diffusion d'adatomes sur réseau carré avec taux d'Arrhenius, et réaction stochastique A ⇌ B (algorithme de Gillespie).",
                "Adatom diffusion on a square lattice with Arrhenius rates, and stochastic reaction A ⇌ B (Gillespie algorithm).")
    equations = [
        r"\Gamma = \nu_0\,e^{-E_a/k_BT}\ \text{(par direction)},\qquad \Delta t = -\frac{\ln u}{\sum_i r_i},\ u\sim\mathcal U(0,1]",
        r"\langle r^2(t)\rangle = 4Dt,\qquad D = a^2\Gamma\quad\text{(réseau carré, 2D)}",
        r"A \underset{k_2}{\overset{k_1}{\rightleftharpoons}} B:\ p_A(t) = \frac{k_2}{k_1+k_2} + \frac{k_1}{k_1+k_2}e^{-(k_1+k_2)t},\quad \mathrm{Var}\,n_A = Np_A(1-p_A)",
    ]
    assumptions = [
        t("Adatomes indépendants (pas d'interaction ni de nucléation) sur un réseau carré infini.", "Independent adatoms (no interaction or nucleation) on an infinite square lattice."),
        t("Taux de saut thermiquement activés (loi d'Arrhenius), préfacteur ν₀ constant.", "Thermally activated hop rates (Arrhenius law), constant prefactor ν₀."),
        t("Réaction : molécules indépendantes, cinétique du premier ordre, système bien mélangé.", "Reaction: independent molecules, first-order kinetics, well-mixed system."),
    ]
    explanation = t(
        "L'algorithme BKL (Bortz–Kalos–Lebowitz), équivalent à celui de Gillespie, choisit l'événement suivant avec une "
        "probabilité proportionnelle à son taux et avance le temps d'un intervalle exponentiel : il n'y a aucun rejet et "
        "le temps simulé est physique. Pour la diffusion, le coefficient mesuré à partir du déplacement quadratique moyen "
        "est comparé à $D=a^2\\Gamma$ ; pour la réaction, la moyenne et la variance sont comparées à la loi binomiale exacte.",
        "The BKL (Bortz–Kalos–Lebowitz) algorithm, equivalent to Gillespie's, picks the next event with probability "
        "proportional to its rate and advances time by an exponential interval: there is no rejection and simulated time "
        "is physical. For diffusion the coefficient measured from the mean-squared displacement is compared with "
        "$D=a^2\\Gamma$; for the reaction, mean and variance are compared with the exact binomial law.")
    params = [
        Param("mode", t("Modèle", "Model"), "adatom-diffusion", kind="choice", choices=["adatom-diffusion", "gillespie-reaction"]),
        Param("Ea", t("Énergie d'activation Eₐ", "Activation energy Eₐ"), 0.5, unit="eV", min=0.0, max=5.0, step=0.01),
        Param("T", t("Température", "Temperature"), 300.0, unit="K", min=1.0, max=5000.0),
        Param("nu0", t("Préfacteur ν₀", "Prefactor ν₀"), 1e13, unit="Hz", min=1e6, max=1e16, log=True),
        Param("a", t("Paramètre de maille a", "Lattice spacing a"), 2.5, unit="Å", min=0.5, max=10.0),
        Param("walkers", t("Nombre d'adatomes", "Number of adatoms"), 1000, kind="int", min=10, max=20000),
        Param("hops", t("Sauts par adatome", "Hops per adatom"), 500, kind="int", min=10, max=5000),
        Param("k1", t("Taux k₁ (A→B)", "Rate k₁ (A→B)"), 1.0, unit="1/s", min=1e-6, max=1e6, log=True),
        Param("k2", t("Taux k₂ (B→A)", "Rate k₂ (B→A)"), 0.5, unit="1/s", min=1e-6, max=1e6, log=True),
        Param("N", t("Nombre de molécules", "Number of molecules"), 100, kind="int", min=1, max=10000),
        Param("runs", t("Réalisations", "Realisations"), 300, kind="int", min=2, max=5000),
        Param("t_max", t("Durée (réaction, en 1/(k₁+k₂))", "Duration (reaction, in 1/(k₁+k₂))"), 4.0, min=0.01, max=100.0),
    ]
    references = ["A. B. Bortz, M. H. Kalos, J. L. Lebowitz, J. Comput. Phys. 17, 10 (1975)",
                  "D. T. Gillespie, J. Phys. Chem. 81, 2340 (1977)",
                  "A. P. J. Jansen, An Introduction to Kinetic Monte Carlo Simulations of Surface Reactions (Springer, 2012)"]
    stochastic = True
    tags = ["kmc", "gillespie", "arrhenius", "diffusion"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        if p["mode"] == "adatom-diffusion":
            self._adatoms(p, rng, res)
        else:
            self._gillespie(p, rng, res)

    def _adatoms(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        W, H = p["walkers"], p["hops"]
        if W * H > 5_000_000:
            raise ParamError("adatomes × sauts > 5e6")
        G = p["nu0"] * math.exp(-p["Ea"] / (KB_EV * p["T"]))
        if G <= 0 or not math.isfinite(G) or G < 1e-300:
            raise ParamError("taux de saut nul (Eₐ/k_BT trop grand)")
        a = p["a"] * 1e-10
        D_th = a * a * G
        dirs = rng.integers(0, 4, size=(W, H), dtype=np.int8)
        dx = np.where(dirs == 0, 1, np.where(dirs == 1, -1, 0)).astype(np.int32)
        dy = np.where(dirs == 2, 1, np.where(dirs == 3, -1, 0)).astype(np.int32)
        X = np.cumsum(dx, axis=1); Y = np.cumsum(dy, axis=1)
        times = np.cumsum(rng.exponential(1.0 / (4 * G), size=(W, H)), axis=1)
        t_end = 0.9 * float(times[:, -1].min())
        ts = np.linspace(0, t_end, 41)[1:]
        r2 = np.zeros((W, len(ts)))
        for w in range(W):
            k = np.searchsorted(times[w], ts, side="right") - 1  # dernier saut effectué avant t
            xs = np.where(k >= 0, X[w, np.maximum(k, 0)], 0)
            ys = np.where(k >= 0, Y[w, np.maximum(k, 0)], 0)
            r2[w] = (xs * xs + ys * ys) * a * a
        msd = r2.mean(axis=0)
        msd_err = r2.std(axis=0, ddof=1) / math.sqrt(W)
        D_fit = _fit_through_origin(ts, msd) / 4
        D_err = float(msd_err[-1] / (4 * ts[-1]))
        res.scalar("Gamma", G, "1/s", t("Taux de saut Γ (par direction)", "Hop rate Γ (per direction)"))
        res.scalar("D_theory", D_th, "m²/s", t("D théorique = a²Γ", "Theoretical D = a²Γ"))
        res.scalar("D_kmc", D_fit, "m²/s", t("D mesuré (KMC)", "Measured D (KMC)"), uncertainty=D_err)
        res.scalar("t_sim", t_end, "s", t("Temps physique simulé", "Simulated physical time"))
        res.check(t("D mesuré vs a²Γ", "Measured D vs a²Γ"), D_fit, D_th, tol=4 * D_err, mode="abs", unit="m²/s", reference_label="a²Γ")
        res.error(t("Erreur statistique sur D (1σ)", "Statistical error on D (1σ)"), D_err, t("σ(r²)/√N à t final", "σ(r²)/√N at final time"))
        res.plot("msd", t("Déplacement quadratique moyen", "Mean-squared displacement"), "t [s]", "⟨r²⟩ [Å²]",
                 [{"name": "KMC", "x": ts, "y": msd * 1e20, "error_y": msd_err * 1e20, "mode": "markers"},
                  {"name": "4Dt (théorie / theory)", "x": ts, "y": 4 * D_th * ts * 1e20, "mode": "lines", "dash": "dash"}])
        Ts = np.linspace(max(50.0, 0.3 * p["T"]), 2 * p["T"], 100)
        res.plot("arrhenius", t("Loi d'Arrhenius D(T)", "Arrhenius law D(T)"), "1000/T [1/K]", "D [m²/s]",
                 [{"name": "a²ν₀ e^{−Eₐ/k_BT}", "x": 1000 / Ts, "y": a * a * p["nu0"] * np.exp(-p["Ea"] / (KB_EV * Ts)), "mode": "lines"},
                  {"name": "KMC", "x": [1000 / p["T"]], "y": [D_fit], "error_y": [D_err], "mode": "markers"}], log_y=True)
        nshow = min(W, 6)
        res.plot("paths", t("Trajectoires de quelques adatomes", "Trajectories of a few adatoms"), "x [a]", "y [a]",
                 [{"name": f"#{i + 1}", "x": X[i, :: max(1, H // 400)], "y": Y[i, :: max(1, H // 400)], "mode": "lines"} for i in range(nshow)],
                 extra={"equal_axes": True})
        xf = X[:, -1]; yf = Y[:, -1]
        L = int(max(np.abs(xf).max(), np.abs(yf).max())) + 1
        if L <= 200:
            Hh, _, _ = np.histogram2d(xf, yf, bins=2 * L + 1, range=[[-L - 0.5, L + 0.5], [-L - 0.5, L + 0.5]])
            ax = list(range(-L, L + 1))
            res.field_("positions", "heatmap", t("Distribution des positions finales", "Distribution of final positions"),
                       {"x": ax, "y": ax, "z": Hh.T.tolist(), "x_label": "x [a]", "y_label": "y [a]", "z_label": "N"})

    def _gillespie(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        k1, k2, N, R = p["k1"], p["k2"], p["N"], p["runs"]
        ks = k1 + k2
        tmax = p["t_max"] / ks
        exp_events = N * max(k1, k2) * tmax * 1.5 + 50
        if exp_events * R > 3e7:
            raise ParamError("trop d'événements (N × k × t_max × runs) : réduire les paramètres")
        nA = np.full(R, N, dtype=np.int64)
        tcur = np.zeros(R)
        ts = np.linspace(0, tmax, 101)
        rec = np.zeros((R, len(ts)), dtype=np.int64)
        rec[:, 0] = N
        nxt = np.ones(R, dtype=np.int64)  # prochain indice de ts à remplir
        nevents = 0
        active = np.ones(R, dtype=bool)
        while active.any():
            a1 = k1 * nA; a2 = k2 * (N - nA)
            a0 = a1 + a2
            dt = rng.exponential(1.0, R) / np.where(a0 > 0, a0, 1.0)
            tnew = tcur + dt
            # enregistrer l'état courant pour tous les instants ts ∈ [tcur, tnew)
            for r in np.where(active)[0]:
                while nxt[r] < len(ts) and ts[nxt[r]] < tnew[r]:
                    rec[r, nxt[r]] = nA[r]
                    nxt[r] += 1
            u = rng.random(R) * a0
            step = np.where(u < a1, -1, 1)
            nA = np.where(active & (a0 > 0), nA + step, nA)
            tcur = np.where(active, tnew, tcur)
            active = nxt < len(ts)
            nevents += int(active.sum())
        pA = k2 / ks + k1 / ks * np.exp(-ks * ts)
        mean = rec.mean(axis=0)
        var = rec.var(axis=0, ddof=1)
        mean_th = N * pA
        var_th = N * pA * (1 - pA)
        j = len(ts) - 1
        res.scalar("events", nevents, "", t("Événements simulés", "Simulated events"))
        res.scalar("nA_eq", N * k2 / ks, "", t("⟨n_A⟩ à l'équilibre (théorie)", "Equilibrium ⟨n_A⟩ (theory)"))
        res.check(t("Moyenne ⟨n_A⟩(t_max) vs équation cinétique", "Mean ⟨n_A⟩(t_max) vs rate equation"), float(mean[j]), float(mean_th[j]),
                  tol=5 * math.sqrt(var_th[j] / R) + 1e-9, mode="abs", reference_label="N p_A(t)")
        if var_th[j] > 0:
            res.check(t("Variance de n_A vs binomiale", "Variance of n_A vs binomial"), float(var[j]), float(var_th[j]),
                      tol=5 * math.sqrt(2 / (R - 1)) + 1 / N, reference_label="N p(1−p)")
        res.error(t("Erreur statistique sur ⟨n_A⟩ (1σ)", "Statistical error on ⟨n_A⟩ (1σ)"), float(math.sqrt(var_th[j] / R)),
                  t("σ/√R", "σ/√R"))
        res.plot("mean", t("Population moyenne de A", "Mean population of A"), "t [s]", "n_A",
                 [{"name": "Gillespie ⟨n_A⟩", "x": ts, "y": mean, "error_y": np.sqrt(var / R), "mode": "markers"},
                  {"name": "équation cinétique / rate equation", "x": ts, "y": mean_th, "mode": "lines", "dash": "dash"}]
                 + [{"name": f"#{r + 1}", "x": ts, "y": rec[r], "mode": "lines"} for r in range(min(R, 3))])
        res.plot("variance", t("Variance de n_A", "Variance of n_A"), "t [s]", "Var n_A",
                 [{"name": "Gillespie", "x": ts, "y": var, "mode": "markers"},
                  {"name": "N p(1−p)", "x": ts, "y": var_th, "mode": "lines", "dash": "dash"}])


@register
class RandomWalkDiffusion(Simulation):
    id = "random-walk-diffusion"
    domain = "statistical"
    title = t("Marche aléatoire et diffusion", "Random walk and diffusion")
    summary = t("Ensemble de marcheurs sur réseau en 1, 2 ou 3D : loi ⟨r²⟩ = 2dDt, théorème central limite, fluctuations.",
                "Ensemble of lattice walkers in 1, 2 or 3D: ⟨r²⟩ = 2dDt law, central limit theorem, fluctuations.")
    equations = [
        r"\langle r^2(t)\rangle = 2dDt,\qquad D = \frac{a^2}{2d\,\tau}",
        r"P(x,t) \xrightarrow{n\to\infty} \frac{1}{\sqrt{4\pi Dt}}\,e^{-x^2/4Dt}",
        r"\text{kurtosis en excès de } x_n = \frac{d-3}{n},\qquad \frac{\sigma(r^2)}{\langle r^2\rangle}\to\sqrt{2/d}",
    ]
    assumptions = [
        t("Marche sur réseau hypercubique : à chaque pas τ, un axe et un sens tirés uniformément.", "Hypercubic lattice walk: at each step τ, an axis and a direction drawn uniformly."),
        t("Marcheurs indépendants, milieu infini homogène.", "Independent walkers, infinite homogeneous medium."),
    ]
    explanation = t(
        "La marche aléatoire est le modèle microscopique de la diffusion. Le déplacement quadratique moyen croît "
        "linéairement avec le temps et la distribution des positions tend vers une gaussienne (théorème central limite) ; "
        "la kurtosis en excès mesurée est comparée à sa valeur exacte $(d-3)/n$. Les fluctuations de $r^2$ d'un marcheur "
        "à l'autre restent d'ordre 1 : seule la moyenne d'ensemble est bien définie.",
        "The random walk is the microscopic model of diffusion. The mean-squared displacement grows linearly in time and "
        "the position distribution tends to a Gaussian (central limit theorem); the measured excess kurtosis is compared "
        "with its exact value $(d-3)/n$. Walker-to-walker fluctuations of $r^2$ stay of order one: only the ensemble "
        "average is sharp.")
    params = [
        Param("dimension", t("Dimension d", "Dimension d"), 2, kind="int", min=1, max=3),
        Param("walkers", t("Nombre de marcheurs", "Number of walkers"), 4000, kind="int", min=10, max=20000),
        Param("steps", t("Nombre de pas", "Number of steps"), 500, kind="int", min=10, max=5000),
        Param("a", t("Longueur de pas a", "Step length a"), 1.0, unit="µm", min=1e-3, max=1e3),
        Param("tau", t("Durée d'un pas τ", "Step duration τ"), 1.0, unit="ms", min=1e-3, max=1e3),
    ]
    references = ["A. Einstein, Ann. Phys. 17, 549 (1905)", "H. C. Berg, Random Walks in Biology (Princeton, 1993)",
                  "W. Feller, An Introduction to Probability Theory and Its Applications, vol. 1 (Wiley, 1968)"]
    stochastic = True
    tags = ["random-walk", "diffusion", "clt"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        d, W, n = p["dimension"], p["walkers"], p["steps"]
        if W * n > 1e7:
            raise ParamError("marcheurs × pas > 1e7")
        a, tau = p["a"], p["tau"] * 1e-3
        axis = rng.integers(0, d, size=(W, n), dtype=np.int8)
        sign = rng.integers(0, 2, size=(W, n), dtype=np.int8) * 2 - 1
        pos = np.zeros((W, n, d), dtype=np.int32)
        for k in range(d):
            pos[:, :, k] = np.cumsum(np.where(axis == k, sign, 0), axis=1)
        r2 = np.sum(pos.astype(np.float64) ** 2, axis=2) * a * a  # (W, n)
        msd = r2.mean(axis=0)
        msd_err = r2.std(axis=0, ddof=1) / math.sqrt(W)
        tt = (np.arange(n) + 1) * tau
        D_th = a * a / (2 * d * tau)
        D_fit = _fit_through_origin(tt, msd) / (2 * d)
        D_err = float(msd_err[-1] / (2 * d * tt[-1]))
        res.scalar("D_theory", D_th, "µm²/s", t("D théorique a²/2dτ", "Theoretical D a²/2dτ"))
        res.scalar("D_fit", D_fit, "µm²/s", t("D mesuré (ajustement)", "Measured D (fit)"), uncertainty=D_err)
        res.check(t("⟨r²⟩ = 2dDt : D ajusté vs théorie", "⟨r²⟩ = 2dDt: fitted D vs theory"), D_fit, D_th, tol=4 * D_err, mode="abs",
                  unit="µm²/s", reference_label="a²/2dτ")
        x = pos[:, -1, 0].astype(np.float64) * a
        var_x = float(x.var())
        res.check(t("⟨x²⟩ = n a²/d", "⟨x²⟩ = n a²/d"), var_x, n * a * a / d, tol=5 * math.sqrt(2 / W))
        kurt = float(np.mean((x - x.mean()) ** 4) / x.var() ** 2 - 3)
        kurt_th = (d - 3) / n
        res.scalar("kurtosis", kurt, "", t("Kurtosis en excès mesurée", "Measured excess kurtosis"))
        res.check(t("Kurtosis en excès vs (d−3)/n (convergence gaussienne)", "Excess kurtosis vs (d−3)/n (Gaussian convergence)"), kurt, kurt_th,
                  tol=5 * math.sqrt(24 / W), mode="abs", reference_label="(d−3)/n")
        rel = float(r2[:, -1].std() / r2[:, -1].mean())
        res.scalar("rel_fluct_r2", rel, "", t("σ(r²)/⟨r²⟩ (entre marcheurs)", "σ(r²)/⟨r²⟩ (between walkers)"))
        res.check(t("Fluctuations σ(r²)/⟨r²⟩ → √(2/d)", "Fluctuations σ(r²)/⟨r²⟩ → √(2/d)"), rel, math.sqrt(2 / d),
                  tol=0.05 + 10 / math.sqrt(W) + 2 / n)
        res.error(t("Erreur statistique sur D (1σ)", "Statistical error on D (1σ)"), D_err, t("σ(r²)/√W au dernier pas", "σ(r²)/√W at last step"))
        idx = np.unique(np.linspace(0, n - 1, min(n, 400)).astype(int))
        res.plot("msd", t("Déplacement quadratique moyen", "Mean-squared displacement"), "t [s]", "⟨r²⟩ [µm²]",
                 [{"name": "simulation", "x": tt[idx], "y": msd[idx], "mode": "lines"},
                  {"name": "2dDt", "x": tt[idx], "y": 2 * d * D_th * tt[idx], "mode": "lines", "dash": "dash"}])
        hb = int(max(np.abs(x).max() / a, 1))
        edges = (np.arange(-hb - 1, hb + 2, 2) + 0.0) * a  # pas de 2 (parité de la marche 1D)
        if d > 1:
            edges = (np.arange(-hb - 0.5, hb + 1.5, 1.0)) * a
        hist, e = np.histogram(x, bins=edges, density=True)
        xc = 0.5 * (e[1:] + e[:-1])
        g = np.exp(-xc**2 / (2 * var_x)) / math.sqrt(2 * math.pi * var_x)
        res.plot("hist", t("Distribution de x à t final", "Distribution of x at final time"), "x [µm]", "P(x)",
                 [{"name": "simulation", "x": xc, "y": hist, "type": "bar"},
                  {"name": "gaussienne / Gaussian", "x": xc, "y": g, "mode": "lines"}])
        sub = max(1, n // 400)
        if d == 1:
            res.plot("paths", t("Trajectoires", "Trajectories"), "t [s]", "x [µm]",
                     [{"name": f"#{i + 1}", "x": tt[::sub], "y": pos[i, ::sub, 0] * a, "mode": "lines"} for i in range(min(W, 6))])
        else:
            res.plot("paths", t("Trajectoires (plan xy)", "Trajectories (xy plane)"), "x [µm]", "y [µm]",
                     [{"name": f"#{i + 1}", "x": pos[i, ::sub, 0] * a, "y": pos[i, ::sub, 1] * a, "mode": "lines"} for i in range(min(W, 6))],
                     extra={"equal_axes": True})
        if d == 3:
            res.field_("paths3d", "trajectories3d", t("Trajectoires 3D", "3D trajectories"),
                       {"paths": [(pos[i, ::sub, :] * a).tolist() for i in range(min(W, 5))], "names": [f"#{i + 1}" for i in range(min(W, 5))], "unit": "µm"})
