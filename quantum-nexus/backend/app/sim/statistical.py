"""Physique statistique : modèle d'Ising 1D/2D (Metropolis, matrice de transfert, Onsager)."""
from __future__ import annotations

import math
from typing import Any, Callable, Iterator

import numpy as np
from scipy.special import ellipk

from app.core.i18n import t
from app.sim.base import Param, Result, Simulation, register

TC_ONSAGER = 2.0 / math.log(1.0 + math.sqrt(2.0))  # k_B T_c / J ≈ 2.269185


# --------------------------------------------------------------------------- outils exacts
def onsager_energy(T: float, J: float = 1.0) -> float:
    """Énergie par spin du réseau carré infini (h=0), Onsager 1944. Unités de J, k_B=1."""
    b = J / T
    k = 2.0 * math.sinh(2 * b) / math.cosh(2 * b) ** 2
    coef = 2.0 * math.tanh(2 * b) ** 2 - 1.0
    if abs(coef) < 1e-12:  # T = T_c : K(k→1) diverge mais son préfacteur s'annule
        return -J / math.tanh(2 * b)
    K = float(ellipk(k * k))
    return -J / math.tanh(2 * b) * (1.0 + 2.0 / math.pi * (2.0 * math.tanh(2 * b) ** 2 - 1.0) * K)


def onsager_magnetization(T: float, J: float = 1.0) -> float:
    """Aimantation spontanée par spin (Yang 1952) ; 0 au-dessus de T_c."""
    if T >= TC_ONSAGER * J:
        return 0.0
    return (1.0 - math.sinh(2 * J / T) ** -4) ** 0.125


def ising1d_exact(N: int, T: float, J: float, h: float) -> dict[str, float]:
    """Matrice de transfert, chaîne périodique de N spins. Énergie et aimantation par spin."""
    def logZ(beta: float, J_: float, h_: float) -> float:
        a = beta * J_
        c = math.exp(a) * math.cosh(beta * h_)
        d = math.sqrt(math.exp(2 * a) * math.sinh(beta * h_) ** 2 + math.exp(-2 * a))
        lp, lm = c + d, c - d
        # log(lp^N + lm^N) = N log lp + log(1 + r^N), r = lm/lp ∈ (-1, 1) (λ₋ < 0 si J < 0)
        return N * math.log(lp) + math.log1p((lm / lp) ** N)

    beta = 1.0 / T
    eps = 1e-6
    # ⟨E⟩ = -∂ lnZ/∂β ; ⟨M⟩ = (1/β) ∂ lnZ/∂h  (différences centrées)
    E = -(logZ(beta + eps, J, h) - logZ(beta - eps, J, h)) / (2 * eps)
    M = (logZ(beta, J, h + eps) - logZ(beta, J, h - eps)) / (2 * eps) / beta
    return {"e": E / N, "m": M / N}


def blocking_error(x: np.ndarray, nblocks: int = 20) -> float:
    """Erreur statistique par blocs (robuste aux corrélations temporelles)."""
    n = len(x) // nblocks
    if n < 1:
        return float("nan")
    b = x[: n * nblocks].reshape(nblocks, n).mean(axis=1)
    return float(b.std(ddof=1) / math.sqrt(nblocks))


# --------------------------------------------------------------------------- Metropolis 2D
class Ising2DLattice:
    """Réseau carré L×L, conditions périodiques, mise à jour en damier vectorisée."""

    def __init__(self, L: int, rng: np.random.Generator, init: str = "random") -> None:
        if L % 2:
            raise ValueError("L doit être pair (mise à jour en damier avec conditions périodiques)")
        self.L = L
        self.rng = rng
        if init == "up":
            self.s = np.ones((L, L), dtype=np.int8)
        else:
            self.s = rng.choice(np.array([-1, 1], dtype=np.int8), size=(L, L))
        ii, jj = np.indices((L, L))
        self.masks = [((ii + jj) % 2 == c) for c in (0, 1)]

    def neighbours(self) -> np.ndarray:
        s = self.s.astype(np.int32)
        return np.roll(s, 1, 0) + np.roll(s, -1, 0) + np.roll(s, 1, 1) + np.roll(s, -1, 1)

    def sweep(self, beta: float, J: float, h: float) -> int:
        accepted = 0
        for m in self.masks:
            nb = self.neighbours()
            dE = 2.0 * self.s * (J * nb + h)
            r = self.rng.random(self.s.shape)
            flip = m & ((dE <= 0) | (r < np.exp(-beta * np.clip(dE, 0, None))))
            self.s[flip] *= -1
            accepted += int(flip.sum())
        return accepted

    def energy(self, J: float, h: float) -> float:
        s = self.s.astype(np.int32)
        return float(-J * np.sum(s * (np.roll(s, 1, 0) + np.roll(s, 1, 1))) - h * s.sum())

    def magnetization(self) -> float:
        return float(self.s.sum())


def run_metropolis_2d(L: int, T: float, J: float, h: float, n_equil: int, n_meas: int,
                      rng: np.random.Generator, init: str = "random") -> dict[str, Any]:
    lat = Ising2DLattice(L, rng, init)
    beta = 1.0 / T
    N = L * L
    for _ in range(n_equil):
        lat.sweep(beta, J, h)
    E = np.empty(n_meas)
    M = np.empty(n_meas)
    acc = 0
    for k in range(n_meas):
        acc += lat.sweep(beta, J, h)
        E[k] = lat.energy(J, h)
        M[k] = lat.magnetization()
    e, m_abs = E / N, np.abs(M) / N
    C = beta**2 * (np.mean(E**2) - np.mean(E) ** 2) / N
    chi = beta * (np.mean(M**2) - np.mean(np.abs(M)) ** 2) / N
    return {
        "lattice": lat, "E": E, "M": M,
        "e": float(e.mean()), "e_err": blocking_error(e),
        "m": float(m_abs.mean()), "m_err": blocking_error(m_abs),
        "C": float(C), "chi": float(chi),
        "acceptance": acc / (n_meas * N),
        "binder": float(1 - np.mean(M**4) / (3 * np.mean(M**2) ** 2)) if np.mean(M**2) > 0 else 0.0,
    }


def jackknife_C(E: np.ndarray, beta: float, N: int, nb: int = 20) -> float:
    n = len(E) // nb
    if n < 2:
        return float("nan")
    E = E[: n * nb]
    vals = []
    for b in range(nb):
        sub = np.delete(E, slice(b * n, (b + 1) * n))
        vals.append(beta**2 * sub.var() / N)
    vals = np.array(vals)
    return float(math.sqrt((nb - 1) * np.mean((vals - vals.mean()) ** 2)))


@register
class Ising2D(Simulation):
    id = "ising-2d"
    domain = "statistical"
    title = t("Modèle d'Ising 2D (Metropolis)", "2D Ising model (Metropolis)")
    summary = t("Réseau carré ferromagnétique : transition de phase, aimantation, capacité thermique, susceptibilité.",
                "Ferromagnetic square lattice: phase transition, magnetization, heat capacity, susceptibility.")
    equations = [
        r"H = -J\sum_{\langle i,j\rangle} s_i s_j - h\sum_i s_i,\quad s_i=\pm1",
        r"P_{\mathrm{acc}}(s\to s') = \min\left(1, e^{-\beta\,\Delta E}\right),\quad \Delta E = 2 s_i\left(J\sum_{j\in\partial i}s_j + h\right)",
        r"C = \frac{\beta^2}{N}\left(\langle E^2\rangle-\langle E\rangle^2\right),\qquad \chi = \frac{\beta}{N}\left(\langle M^2\rangle-\langle |M|\rangle^2\right)",
        r"k_B T_c/J = \frac{2}{\ln(1+\sqrt2)} \approx 2.2692 \quad\text{(Onsager)}",
    ]
    assumptions = [
        t("Réseau carré L×L, conditions aux limites périodiques.", "L×L square lattice, periodic boundary conditions."),
        t("Unités réduites : k_B = 1, énergies en unités de J, températures en J/k_B.", "Reduced units: k_B = 1, energies in units of J, temperature in J/k_B."),
        t("Mise à jour Metropolis en damier (deux sous-réseaux indépendants).", "Checkerboard Metropolis update (two independent sub-lattices)."),
        t("Effets de taille finie : la transition est arrondie et décalée pour L fini.", "Finite-size effects: the transition is rounded and shifted for finite L."),
    ]
    explanation = t(
        "Le modèle d'Ising est le prototype de transition de phase du second ordre. En dessous de "
        "$T_c$, les spins s'ordonnent spontanément ($|m|>0$) ; au-dessus, l'agitation thermique "
        "détruit l'ordre. La capacité thermique $C$ et la susceptibilité $\\chi$ présentent un pic "
        "près de $T_c$, qui diverge dans la limite thermodynamique. Les barres d'erreur sont "
        "estimées par la méthode des blocs (corrélations temporelles de la chaîne de Markov). "
        "Les courbes pointillées sont les résultats exacts d'Onsager (réseau infini, $h=0$).",
        "The Ising model is the prototype of a second-order phase transition. Below $T_c$ spins "
        "order spontaneously ($|m|>0$); above it thermal agitation destroys order. Heat capacity $C$ "
        "and susceptibility $\\chi$ peak near $T_c$ and diverge in the thermodynamic limit. Error bars "
        "use blocking analysis (Markov-chain autocorrelations). Dashed curves are Onsager's exact "
        "results (infinite lattice, $h=0$).")
    params = [
        Param("mode", t("Mode", "Mode"), "single", kind="choice", choices=["single", "scan"],
              help=t("single : une température ; scan : balayage en température.", "single: one temperature; scan: temperature sweep.")),
        Param("L", t("Taille du réseau L", "Lattice size L"), 32, kind="int", min=4, max=128, step=4),
        Param("T", t("Température", "Temperature"), 2.0, unit="J/k_B", min=0.1, max=10.0, step=0.01),
        Param("J", t("Couplage J", "Coupling J"), 1.0, unit="J", min=-2.0, max=2.0, step=0.1),
        Param("h", t("Champ h", "Field h"), 0.0, unit="J", min=-2.0, max=2.0, step=0.01),
        Param("n_equil", t("Balayages de thermalisation", "Equilibration sweeps"), 500, kind="int", min=0, max=20000),
        Param("n_meas", t("Balayages de mesure", "Measurement sweeps"), 2000, kind="int", min=20, max=50000),
        Param("T_min", t("T min (scan)", "T min (scan)"), 1.5, unit="J/k_B", min=0.1, max=10.0),
        Param("T_max", t("T max (scan)", "T max (scan)"), 3.5, unit="J/k_B", min=0.1, max=10.0),
        Param("n_T", t("Nombre de températures (scan)", "Number of temperatures (scan)"), 16, kind="int", min=2, max=60),
    ]
    references = ["L. Onsager, Phys. Rev. 65, 117 (1944)", "C. N. Yang, Phys. Rev. 85, 808 (1952)",
                  "M. E. J. Newman & G. T. Barkema, Monte Carlo Methods in Statistical Physics (OUP, 1999)"]
    stochastic = True
    streamable = True
    tags = ["monte-carlo", "metropolis", "phase-transition"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        L, J, h = p["L"], p["J"], p["h"]
        if p["mode"] == "single":
            self._single(p, rng, res)
        else:
            if p["T_max"] <= p["T_min"]:
                from app.sim.base import ParamError
                raise ParamError("T_max doit être > T_min")
            # budget : limiter le coût total
            Ts = np.linspace(p["T_min"], p["T_max"], p["n_T"])
            rows, data = [], {k: [] for k in ("e", "e_err", "m", "m_err", "C", "chi", "binder")}
            lat_state = None
            for T in Ts[::-1]:  # du chaud vers le froid (recuit), en réutilisant la configuration
                r = run_metropolis_2d(L, float(T), J, h, p["n_equil"], p["n_meas"], rng)
                for k in data:
                    data[k].append(r[k])
                lat_state = r["lattice"]
            for k in data:
                data[k] = data[k][::-1]
            Ts_l = Ts.tolist()
            ref_T = np.linspace(max(p["T_min"], 0.5), p["T_max"], 200)
            show_exact = abs(h) < 1e-12 and J > 0
            def ex(f):  # noqa: ANN001
                return [{"name": "Onsager (L→∞)", "x": ref_T.tolist(), "y": [f(x, J) for x in ref_T], "mode": "lines", "dash": "dash"}] if show_exact else []
            res.plot("energy", t("Énergie par spin", "Energy per spin"), "T [J/k_B]", "e [J]",
                     [{"name": f"MC L={L}", "x": Ts_l, "y": data["e"], "error_y": data["e_err"], "mode": "markers+lines"}] + ex(onsager_energy))
            res.plot("magnetization", t("Aimantation |m|", "Magnetization |m|"), "T [J/k_B]", "|m|",
                     [{"name": f"MC L={L}", "x": Ts_l, "y": data["m"], "error_y": data["m_err"], "mode": "markers+lines"}] + ex(onsager_magnetization))
            res.plot("heat_capacity", t("Capacité thermique par spin", "Heat capacity per spin"), "T [J/k_B]", "C [k_B]",
                     [{"name": f"MC L={L}", "x": Ts_l, "y": data["C"], "mode": "markers+lines"}])
            res.plot("susceptibility", t("Susceptibilité", "Susceptibility"), "T [J/k_B]", "χ [1/J]",
                     [{"name": f"MC L={L}", "x": Ts_l, "y": data["chi"], "mode": "markers+lines"}])
            res.plot("binder", t("Cumulant de Binder", "Binder cumulant"), "T [J/k_B]", "U_4",
                     [{"name": f"MC L={L}", "x": Ts_l, "y": data["binder"], "mode": "markers+lines"}])
            iC = int(np.argmax(data["C"]))
            Tpk = float(Ts[iC])
            res.scalar("T_peak_C", Tpk, "J/k_B", t("T au maximum de C", "T at max of C"),
                       uncertainty=float(Ts[1] - Ts[0]) if len(Ts) > 1 else None)
            res.scalar("Tc_exact", TC_ONSAGER * J if J > 0 else float("nan"), "J/k_B", t("T_c exact (Onsager)", "Exact T_c (Onsager)"))
            if show_exact and p["T_min"] < TC_ONSAGER * J < p["T_max"]:
                dT = float(Ts[1] - Ts[0])
                # Le pic de C pour L fini est décalé de O(1/L) ; tolérance = pas de grille + 1.5/L·T_c
                res.check(t("Pic de C vs T_c d'Onsager", "C peak vs Onsager T_c"), Tpk, TC_ONSAGER * J,
                          tol=dT + 1.5 * TC_ONSAGER / L, mode="abs", unit="J/k_B", reference_label="Onsager")
            res.table("scan", t("Résultats du balayage", "Scan results"),
                      ["T", "e", "σ_e", "|m|", "σ_m", "C", "χ", "U4"],
                      [[Ts_l[i], data["e"][i], data["e_err"][i], data["m"][i], data["m_err"][i],
                        data["C"][i], data["chi"][i], data["binder"][i]] for i in range(len(Ts))])
            if lat_state is not None:
                res.field_("spins", "spins2d", t("Configuration finale (T min)", "Final configuration (T min)"),
                           {"L": L, "spins": lat_state.s.tolist()})

    def _single(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        L, T, J, h = p["L"], p["T"], p["J"], p["h"]
        r = run_metropolis_2d(L, T, J, h, p["n_equil"], p["n_meas"], rng)
        N = L * L
        res.scalar("e", r["e"], "J", t("Énergie par spin ⟨e⟩", "Energy per spin ⟨e⟩"), r["e_err"])
        res.scalar("m", r["m"], "", t("Aimantation ⟨|m|⟩", "Magnetization ⟨|m|⟩"), r["m_err"])
        res.scalar("C", r["C"], "k_B", t("Capacité thermique par spin", "Heat capacity per spin"),
                   jackknife_C(r["E"], 1 / T, N))
        res.scalar("chi", r["chi"], "1/J", t("Susceptibilité par spin", "Susceptibility per spin"))
        res.scalar("acceptance", r["acceptance"], "", t("Taux d'acceptation", "Acceptance rate"))
        res.scalar("binder", r["binder"], "", t("Cumulant de Binder U₄", "Binder cumulant U₄"))
        sweeps = np.arange(p["n_meas"])
        idx = np.unique(np.linspace(0, len(sweeps) - 1, min(len(sweeps), 800)).astype(int))
        res.plot("timeseries_m", t("Série temporelle de l'aimantation", "Magnetization time series"),
                 "balayage MC / MC sweep", "m", [{"name": "m(t)", "x": sweeps[idx].tolist(), "y": (r["M"][idx] / N).tolist(), "mode": "lines"}])
        res.plot("timeseries_e", t("Série temporelle de l'énergie", "Energy time series"),
                 "balayage MC / MC sweep", "e [J]", [{"name": "e(t)", "x": sweeps[idx].tolist(), "y": (r["E"][idx] / N).tolist(), "mode": "lines"}])
        hist, edges = np.histogram(r["M"] / N, bins=41, range=(-1, 1))
        res.plot("hist_m", t("Distribution de m", "Distribution of m"), "m", "P(m)",
                 [{"name": "P(m)", "x": (0.5 * (edges[1:] + edges[:-1])).tolist(), "y": (hist / hist.sum()).tolist(), "type": "bar"}])
        res.field_("spins", "spins2d", t("Configuration de spins", "Spin configuration"), {"L": L, "spins": r["lattice"].s.tolist()})
        res.error(t("Erreur statistique sur e (blocs)", "Statistical error on e (blocking)"), r["e_err"],
                  t("Méthode des blocs, 20 blocs", "Blocking method, 20 blocks"))
        if abs(h) < 1e-12 and J > 0:
            e_ex = onsager_energy(T, J)
            res.scalar("e_onsager", e_ex, "J", t("e exacte (Onsager, L→∞)", "Exact e (Onsager, L→∞)"))
            if abs(T - TC_ONSAGER * J) > 0.25 * J and L >= 16:
                # loin de T_c, l'effet de taille finie sur e est exponentiellement petit
                res.check(t("Énergie vs Onsager", "Energy vs Onsager"), r["e"], e_ex,
                          tol=max(4 * r["e_err"], 0.01 * abs(e_ex)), mode="abs", unit="J", reference_label="Onsager 1944")
            else:
                res.note(t("Près de T_c (ou L<16), les effets de taille finie empêchent une comparaison stricte à Onsager.",
                           "Near T_c (or L<16), finite-size effects prevent a strict comparison with Onsager."))

    def stream(self, p: dict[str, Any], rng: np.random.Generator,
               control: Callable[[], dict[str, Any]]) -> Iterator[dict[str, Any]]:
        L = p["L"]
        lat = Ising2DLattice(L, rng)
        T, J, h = p["T"], p["J"], p["h"]
        sweep = 0
        N = L * L
        while True:
            upd = control()
            if upd.get("stop"):
                return
            if "T" in upd:
                T = float(np.clip(float(upd["T"]), 0.1, 10.0))
            if "h" in upd:
                h = float(np.clip(float(upd["h"]), -2.0, 2.0))
            if upd.get("reset"):
                lat = Ising2DLattice(L, rng)
                sweep = 0
            for _ in range(2):
                lat.sweep(1.0 / T, J, h)
                sweep += 1
            yield {"sweep": sweep, "T": T, "h": h, "e": lat.energy(J, h) / N,
                   "m": lat.magnetization() / N, "L": L,
                   "spins": "".join("1" if v > 0 else "0" for v in lat.s.ravel())}


@register
class Ising1D(Simulation):
    id = "ising-1d"
    domain = "statistical"
    title = t("Modèle d'Ising 1D (Metropolis + solution exacte)", "1D Ising model (Metropolis + exact solution)")
    summary = t("Chaîne de spins : Monte-Carlo comparé à la matrice de transfert exacte ; pas de transition à T>0.",
                "Spin chain: Monte Carlo compared with the exact transfer matrix; no transition at T>0.")
    equations = [
        r"H = -J\sum_{i=1}^{N} s_i s_{i+1} - h\sum_i s_i",
        r"Z = \lambda_+^N + \lambda_-^N,\quad \lambda_\pm = e^{\beta J}\cosh\beta h \pm \sqrt{e^{2\beta J}\sinh^2\beta h + e^{-2\beta J}}",
        r"\langle e\rangle_{N\to\infty,h=0} = -J\tanh(\beta J)",
    ]
    assumptions = [t("Chaîne périodique de N spins, k_B=1.", "Periodic chain of N spins, k_B=1."),
                   t("Metropolis à spin unique, balayage séquentiel aléatoire.", "Single-spin Metropolis, random sequential sweep.")]
    explanation = t("En 1D, il n'y a pas d'ordre à longue portée à température non nulle (argument de Peierls/Landau). "
                    "La simulation Monte-Carlo est validée contre la solution exacte par matrice de transfert, à N fini.",
                    "In 1D there is no long-range order at non-zero temperature (Landau/Peierls argument). "
                    "Monte Carlo is validated against the exact finite-N transfer-matrix solution.")
    params = [
        Param("N", t("Nombre de spins", "Number of spins"), 100, kind="int", min=4, max=2000),
        Param("T", t("Température", "Temperature"), 1.0, unit="J/k_B", min=0.1, max=10.0, step=0.01),
        Param("J", t("Couplage J", "Coupling J"), 1.0, unit="J", min=-2.0, max=2.0),
        Param("h", t("Champ h", "Field h"), 0.0, unit="J", min=-2.0, max=2.0, step=0.01),
        Param("n_equil", t("Balayages de thermalisation", "Equilibration sweeps"), 500, kind="int", min=0, max=20000),
        Param("n_meas", t("Balayages de mesure", "Measurement sweeps"), 5000, kind="int", min=50, max=100000),
    ]
    references = ["E. Ising, Z. Phys. 31, 253 (1925)", "R. J. Baxter, Exactly Solved Models in Statistical Mechanics (1982)"]
    stochastic = True
    tags = ["monte-carlo", "transfer-matrix"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        N, T, J, h = p["N"], p["T"], p["J"], p["h"]
        beta = 1.0 / T
        s = rng.choice(np.array([-1, 1]), size=N)
        # Pré-tirages : vectorisation partielle par balayage
        nsw = p["n_equil"] + p["n_meas"]
        E_series, M_series = np.empty(p["n_meas"]), np.empty(p["n_meas"])
        E = -J * np.sum(s * np.roll(s, 1)) - h * s.sum()
        # Metropolis à spin unique : boucle Python sur des tableaux pré-tirés (N·n ≤ 2e5 typique)
        budget = N * nsw
        if budget > 3_000_000:
            from app.sim.base import ParamError
            raise ParamError("N × (n_equil+n_meas) > 3e6 : réduire la taille ou le nombre de balayages")
        sites = rng.integers(0, N, size=budget)
        rnd = rng.random(budget)
        k = 0
        for sw in range(nsw):
            for _ in range(N):
                i = sites[k]
                si = s[i]
                dE = 2 * si * (J * (s[i - 1] + s[(i + 1) % N]) + h)
                if dE <= 0 or rnd[k] < math.exp(-beta * dE):
                    s[i] = -si
                    E += dE
                k += 1
            if sw >= p["n_equil"]:
                j = sw - p["n_equil"]
                E_series[j] = E
                M_series[j] = s.sum()
        e_mc, m_mc = E_series / N, M_series / N
        ex = ising1d_exact(N, T, J, h)
        e_err = blocking_error(e_mc)
        res.scalar("e", float(e_mc.mean()), "J", t("Énergie par spin (MC)", "Energy per spin (MC)"), e_err)
        res.scalar("e_exact", ex["e"], "J", t("Énergie par spin (exacte)", "Energy per spin (exact)"))
        res.scalar("m", float(m_mc.mean()), "", t("Aimantation par spin (MC)", "Magnetization per spin (MC)"), blocking_error(m_mc))
        res.scalar("m_exact", ex["m"], "", t("Aimantation par spin (exacte)", "Magnetization per spin (exact)"))
        res.check(t("Énergie MC vs matrice de transfert", "MC energy vs transfer matrix"), float(e_mc.mean()), ex["e"],
                  tol=max(5 * e_err, 1e-3), mode="abs", unit="J", reference_label="Transfer matrix")
        # Courbe exacte e(T) et m(h)
        Ts = np.linspace(0.2, 5, 120)
        res.plot("e_vs_T", t("Énergie exacte e(T) et point MC", "Exact e(T) and MC point"), "T [J/k_B]", "e [J]",
                 [{"name": "exact", "x": Ts.tolist(), "y": [ising1d_exact(N, x, J, h)["e"] for x in Ts], "mode": "lines"},
                  {"name": "MC", "x": [T], "y": [float(e_mc.mean())], "error_y": [e_err], "mode": "markers"}])
        idx = np.unique(np.linspace(0, len(e_mc) - 1, min(len(e_mc), 800)).astype(int))
        res.plot("timeseries", t("Série temporelle", "Time series"), "balayage / sweep", "valeur / value",
                 [{"name": "e", "x": idx.tolist(), "y": e_mc[idx].tolist(), "mode": "lines"},
                  {"name": "m", "x": idx.tolist(), "y": m_mc[idx].tolist(), "mode": "lines"}])
        res.field_("chain", "spins2d", t("Chaîne finale", "Final chain"), {"L": N, "rows": 1, "spins": [s.tolist()]})
        res.error(t("Erreur statistique (blocs)", "Statistical error (blocking)"), e_err, t("20 blocs", "20 blocks"))
