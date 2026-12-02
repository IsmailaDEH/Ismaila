"""Physique classique : pendules, mécanique orbitale, problème à N corps."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp
from scipy.special import ellipk

from app.core.i18n import t
from app.sim.base import Param, ParamError, Result, Simulation, downsample, register

G_AU = 4.0 * math.pi**2  # AU³ / (M☉ · an²)


def _frames_idx(n: int, nmax: int = 150) -> np.ndarray:
    return np.unique(np.linspace(0, n - 1, min(n, nmax)).astype(int))


# =========================================================================== pendule simple
@register
class Pendulum(Simulation):
    id = "pendulum"
    domain = "classical"
    title = t("Pendule simple (non linéaire)", "Simple pendulum (nonlinear)")
    summary = t("Pendule pesant à grande amplitude : période exacte (intégrale elliptique), énergie, amortissement.",
                "Large-amplitude gravity pendulum: exact period (elliptic integral), energy, damping.")
    equations = [
        r"\ddot\theta = -\frac{g}{L}\sin\theta - \gamma\dot\theta",
        r"T = 4\sqrt{\frac{L}{g}}\,K\!\left(\sin^2\frac{\theta_0}{2}\right),\qquad T_0 = 2\pi\sqrt{L/g}",
        r"\frac{E}{m} = \tfrac12 L^2\dot\theta^2 + gL(1-\cos\theta)",
    ]
    assumptions = [
        t("Masse ponctuelle, tige rigide sans masse, pivot sans frottement.", "Point mass, massless rigid rod, frictionless pivot."),
        t("Amortissement visqueux linéaire γ (optionnel).", "Optional linear viscous damping γ."),
        t("Intégration DOP853 (Runge–Kutta d'ordre 8), tolérances 1e-11.", "DOP853 integration (8th-order Runge–Kutta), tolerances 1e-11."),
    ]
    explanation = t(
        "Pour de petites oscillations, $\\sin\\theta\\approx\\theta$ et la période vaut $T_0=2\\pi\\sqrt{L/g}$. "
        "À grande amplitude, la période croît : elle est donnée exactement par l'intégrale elliptique complète "
        "de première espèce $K(m)$. La simulation mesure la période par interpolation des passages à zéro et la "
        "compare à la formule exacte ; sans amortissement, l'énergie mécanique doit être conservée.",
        "For small oscillations $\\sin\\theta\\approx\\theta$ and the period is $T_0=2\\pi\\sqrt{L/g}$. At large "
        "amplitude the period grows; it is given exactly by the complete elliptic integral of the first kind "
        "$K(m)$. The simulation measures the period from interpolated zero crossings and compares it with the "
        "exact formula; without damping, mechanical energy must be conserved.")
    params = [
        Param("L", t("Longueur L", "Length L"), 1.0, unit="m", min=0.01, max=100.0, step=0.01),
        Param("g", t("Gravité g", "Gravity g"), 9.81, unit="m/s²", min=0.1, max=100.0, step=0.01),
        Param("theta0", t("Angle initial θ₀", "Initial angle θ₀"), 60.0, unit="°", min=-179.0, max=179.0, step=1.0),
        Param("omega0", t("Vitesse angulaire initiale", "Initial angular velocity"), 0.0, unit="rad/s", min=-50.0, max=50.0, step=0.1),
        Param("gamma", t("Amortissement γ", "Damping γ"), 0.0, unit="1/s", min=0.0, max=10.0, step=0.01),
        Param("t_max", t("Durée", "Duration"), 10.0, unit="s", min=0.1, max=200.0, step=0.1),
    ]
    references = ["L. D. Landau & E. M. Lifshitz, Mechanics, 3rd ed. (1976), §11",
                  "J. R. Taylor, Classical Mechanics (University Science Books, 2005)"]
    tags = ["ode", "nonlinear", "elliptic-integral"]

    @staticmethod
    def _solve(p: dict[str, Any], rtol: float, t_eval: np.ndarray) -> np.ndarray:
        g, L, gam = p["g"], p["L"], p["gamma"]

        def f(_t: float, y: np.ndarray) -> list[float]:
            return [y[1], -g / L * math.sin(y[0]) - gam * y[1]]

        sol = solve_ivp(f, (0, p["t_max"]), [math.radians(p["theta0"]), p["omega0"]], method="DOP853",
                        rtol=rtol, atol=rtol * 1e-2, t_eval=t_eval)
        return sol.y

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        g, L, gam = p["g"], p["L"], p["gamma"]
        n = 4000
        tt = np.linspace(0, p["t_max"], n)
        th, om = self._solve(p, 1e-11, tt)
        th2, _ = self._solve(p, 1e-8, tt)
        E = 0.5 * L**2 * om**2 + g * L * (1 - np.cos(th))
        T0 = 2 * math.pi * math.sqrt(L / g)
        res.scalar("T0", T0, "s", t("Période petites oscillations T₀", "Small-angle period T₀"))
        # amplitude à partir de l'énergie initiale
        cos_max = 1 - E[0] / (g * L)
        libration = cos_max > -1
        if libration:
            thmax = math.acos(max(-1.0, min(1.0, cos_max)))
            T_exact = 4 * math.sqrt(L / g) * float(ellipk(math.sin(thmax / 2) ** 2))
            res.scalar("amplitude", math.degrees(thmax), "°", t("Amplitude θ_max", "Amplitude θ_max"))
            res.scalar("T_exact", T_exact, "s", t("Période exacte T", "Exact period T"))
        else:
            res.note(t("Énergie suffisante pour faire des tours complets (rotation) : pas d'oscillation.",
                       "Energy is high enough for full revolutions (rotation): no oscillation."))
        # passages à zéro descendants (θ de + à −)
        s = np.sign(th)
        cr = np.where((s[:-1] > 0) & (s[1:] <= 0))[0]
        tc = tt[cr] - th[cr] * (tt[cr + 1] - tt[cr]) / (th[cr + 1] - th[cr])
        if len(tc) >= 2:
            T_num = float(np.mean(np.diff(tc)))
            res.scalar("T_num", T_num, "s", t("Période mesurée", "Measured period"),
                       uncertainty=float(np.std(np.diff(tc))) if len(tc) > 2 else None)
            if gam == 0 and libration:
                res.check(t("Période numérique vs intégrale elliptique", "Numerical period vs elliptic integral"),
                          T_num, T_exact, tol=1e-6, unit="s", reference_label="4√(L/g) K(sin²(θ₀/2))")
        else:
            res.note(t("Durée trop courte pour mesurer la période.", "Duration too short to measure the period."))
        if gam == 0:
            drift = float(np.max(np.abs(E - E[0])) / max(abs(E[0]), 1e-300))
            res.check(t("Conservation de l'énergie (dérive relative max)", "Energy conservation (max relative drift)"),
                      drift, 0.0, tol=1e-7, mode="abs")
        else:
            res.scalar("E_ratio", float(E[-1] / E[0]) if E[0] > 0 else 0.0, "", t("E(t_max)/E(0)", "E(t_max)/E(0)"))
        res.error(t("Écart max sur θ entre tolérances 1e-11 et 1e-8", "Max θ difference between tolerances 1e-11 and 1e-8"),
                  float(np.max(np.abs(th - th2))), t("Comparaison de tolérances (rad)", "Tolerance comparison (rad)"))
        th0 = math.radians(p["theta0"])
        w0 = math.sqrt(g / L)
        lin = np.exp(-gam * tt / 2) * th0 * np.cos(w0 * tt) if gam < 2 * w0 else th0 * np.exp(-gam * tt / 2)
        idx = downsample(tt, 800)
        res.plot("theta", t("Angle θ(t)", "Angle θ(t)"), "t [s]", "θ [rad]",
                 [{"name": "non linéaire / nonlinear", "x": tt[idx], "y": th[idx], "mode": "lines"},
                  {"name": "petits angles / small-angle", "x": tt[idx], "y": lin[idx], "mode": "lines", "dash": "dash"}])
        res.plot("phase", t("Portrait de phase", "Phase portrait"), "θ [rad]", "ω [rad/s]",
                 [{"name": "(θ, ω)", "x": th[idx], "y": om[idx], "mode": "lines"}])
        res.plot("energy", t("Énergie par unité de masse", "Energy per unit mass"), "t [s]", "E/m [J/kg]",
                 [{"name": "E/m", "x": tt[idx], "y": E[idx], "mode": "lines"}])
        # période vs amplitude
        amps = np.linspace(1, 175, 120)
        res.plot("period_vs_amp", t("Période en fonction de l'amplitude", "Period vs amplitude"), "θ_max [°]", "T/T₀",
                 [{"name": "exact", "x": amps, "y": [4 * float(ellipk(math.sin(math.radians(a) / 2) ** 2)) / (2 * math.pi) for a in amps], "mode": "lines"}])
        fi = _frames_idx(n)
        res.animation = {"kind": "particles2d", "dt": float(tt[fi[1]] - tt[fi[0]]) if len(fi) > 1 else 0.0,
                         "pivot": [0.0, 0.0], "unit": "m", "trail": False,
                         "bounds": [-1.1 * L, 1.1 * L, -1.1 * L, 1.1 * L],
                         "frames": [{"t": float(tt[i]), "points": [[L * math.sin(th[i]), -L * math.cos(th[i])]]} for i in fi]}


# =========================================================================== pendule double
def _dp_rhs(y: np.ndarray, m1: float, m2: float, L1: float, L2: float, g: float) -> np.ndarray:
    """Équations de Lagrange du pendule double. y[..., :] = (θ1, θ2, ω1, ω2), vectorisé."""
    t1, t2, w1, w2 = y[..., 0], y[..., 1], y[..., 2], y[..., 3]
    d = t1 - t2
    den = 2 * m1 + m2 - m2 * np.cos(2 * d)
    a1 = (-g * (2 * m1 + m2) * np.sin(t1) - m2 * g * np.sin(t1 - 2 * t2)
          - 2 * np.sin(d) * m2 * (w2**2 * L2 + w1**2 * L1 * np.cos(d))) / (L1 * den)
    a2 = (2 * np.sin(d) * (w1**2 * L1 * (m1 + m2) + g * (m1 + m2) * np.cos(t1) + w2**2 * L2 * m2 * np.cos(d))) / (L2 * den)
    return np.stack([w1, w2, a1, a2], axis=-1)


def _dp_energy(y: np.ndarray, m1: float, m2: float, L1: float, L2: float, g: float) -> np.ndarray:
    t1, t2, w1, w2 = y[..., 0], y[..., 1], y[..., 2], y[..., 3]
    T = 0.5 * m1 * L1**2 * w1**2 + 0.5 * m2 * (L1**2 * w1**2 + L2**2 * w2**2 + 2 * L1 * L2 * w1 * w2 * np.cos(t1 - t2))
    V = -(m1 + m2) * g * L1 * np.cos(t1) - m2 * g * L2 * np.cos(t2)
    return T + V


def _rk4_dp(y0: np.ndarray, dt: float, n: int, args: tuple) -> np.ndarray:
    out = np.empty((n + 1,) + y0.shape)
    out[0] = y = y0.copy()
    for k in range(n):
        k1 = _dp_rhs(y, *args)
        k2 = _dp_rhs(y + 0.5 * dt * k1, *args)
        k3 = _dp_rhs(y + 0.5 * dt * k2, *args)
        k4 = _dp_rhs(y + dt * k3, *args)
        y = y + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        out[k + 1] = y
    return out


@register
class DoublePendulum(Simulation):
    id = "double-pendulum"
    domain = "classical"
    title = t("Pendule double (chaos)", "Double pendulum (chaos)")
    summary = t("Système chaotique : sensibilité aux conditions initiales, exposant de Lyapunov, conservation de l'énergie.",
                "Chaotic system: sensitivity to initial conditions, Lyapunov exponent, energy conservation.")
    equations = [
        r"\mathcal L = \tfrac12(m_1+m_2)L_1^2\dot\theta_1^2 + \tfrac12 m_2L_2^2\dot\theta_2^2 + m_2L_1L_2\dot\theta_1\dot\theta_2\cos(\theta_1-\theta_2) + (m_1+m_2)gL_1\cos\theta_1 + m_2gL_2\cos\theta_2",
        r"\frac{d}{dt}\frac{\partial\mathcal L}{\partial\dot\theta_i} = \frac{\partial\mathcal L}{\partial\theta_i}",
        r"\lambda_{\max} = \lim_{t\to\infty}\frac1t\ln\frac{\|\delta(t)\|}{\|\delta_0\|}\quad\text{(Benettin)}",
    ]
    assumptions = [
        t("Masses ponctuelles, tiges rigides sans masse, pas de frottement.", "Point masses, massless rigid rods, no friction."),
        t("Intégrateur Runge–Kutta 4 à pas fixe Δt.", "Fixed-step 4th-order Runge–Kutta, step Δt."),
        t("λ estimé par renormalisation périodique d'une trajectoire voisine (δ₀ = 1e-8).", "λ estimated by periodic renormalisation of a nearby trajectory (δ₀ = 1e-8)."),
    ]
    explanation = t(
        "Le pendule double est déterministe mais chaotique pour des énergies suffisantes : deux trajectoires "
        "initialement séparées de $10^{-8}$ rad divergent exponentiellement, au taux $\\lambda_{\\max}$. La "
        "conservation de l'énergie mesure la qualité de l'intégration ; l'erreur sur la trajectoire est estimée "
        "en divisant le pas par deux sur le début du mouvement (avant amplification chaotique).",
        "The double pendulum is deterministic but chaotic at sufficient energy: two trajectories initially "
        "$10^{-8}$ rad apart diverge exponentially at rate $\\lambda_{\\max}$. Energy conservation measures the "
        "integration quality; trajectory error is estimated by halving the step over the early motion (before "
        "chaotic amplification).")
    params = [
        Param("m1", t("Masse m₁", "Mass m₁"), 1.0, unit="kg", min=0.01, max=100.0),
        Param("m2", t("Masse m₂", "Mass m₂"), 1.0, unit="kg", min=0.01, max=100.0),
        Param("L1", t("Longueur L₁", "Length L₁"), 1.0, unit="m", min=0.01, max=10.0),
        Param("L2", t("Longueur L₂", "Length L₂"), 1.0, unit="m", min=0.01, max=10.0),
        Param("g", t("Gravité g", "Gravity g"), 9.81, unit="m/s²", min=0.1, max=100.0),
        Param("theta1", t("θ₁ initial", "Initial θ₁"), 120.0, unit="°", min=-180.0, max=180.0),
        Param("theta2", t("θ₂ initial", "Initial θ₂"), -20.0, unit="°", min=-180.0, max=180.0),
        Param("t_max", t("Durée", "Duration"), 20.0, unit="s", min=0.5, max=100.0),
        Param("dt", t("Pas de temps", "Time step"), 0.002, unit="s", min=1e-4, max=0.02, log=True),
    ]
    references = ["G. Benettin, L. Galgani, A. Giorgilli, J.-M. Strelcyn, Meccanica 15, 9 (1980)",
                  "S. H. Strogatz, Nonlinear Dynamics and Chaos (Westview, 2015)"]
    tags = ["chaos", "lyapunov", "rk4"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        args = (p["m1"], p["m2"], p["L1"], p["L2"], p["g"])
        dt = p["dt"]
        n = int(round(p["t_max"] / dt))
        if n > 200_000:
            raise ParamError("t_max/dt > 200 000 pas : augmenter dt ou réduire t_max")
        y0 = np.array([math.radians(p["theta1"]), math.radians(p["theta2"]), 0.0, 0.0])
        d0 = 1e-8
        # Benettin : trajectoire de référence + trajectoire perturbée, renormalisée toutes les `ren` itérations
        ren = max(1, int(round(0.05 / dt)))
        Y = np.stack([y0, y0 + np.array([d0, 0, 0, 0])])
        traj = np.empty((n + 1, 2, 4))
        traj[0] = Y
        logs = []
        sep_free = np.empty(n + 1)  # séparation de deux trajectoires NON renormalisées
        Yf = Y.copy()
        sep_free[0] = d0
        k = 0
        while k < n:
            m = min(ren, n - k)
            both = _rk4_dp(np.concatenate([Y, Yf]), dt, m, args)  # 4 trajectoires en un seul appel vectorisé
            seg, segf = both[:, :2], both[:, 2:]
            traj[k + 1:k + m + 1] = seg[1:]
            sep_free[k + 1:k + m + 1] = np.linalg.norm(segf[1:, 1] - segf[1:, 0], axis=-1)
            Yf = segf[-1]
            Y = seg[-1].copy()
            dvec = Y[1] - Y[0]
            dist = float(np.linalg.norm(dvec))
            logs.append(math.log(dist / d0))
            Y[1] = Y[0] + dvec * (d0 / dist)
            k += m
        lam = float(np.sum(logs) / (n * dt))
        ref = traj[:, 0]
        tt = np.arange(n + 1) * dt
        E = _dp_energy(ref, *args)
        drift = float(np.max(np.abs(E - E[0])) / max(abs(E[0]), 1e-12))
        res.scalar("lyapunov", lam, "1/s", t("Exposant de Lyapunov λ_max", "Lyapunov exponent λ_max"))
        res.scalar("E0", float(E[0]), "J", t("Énergie initiale", "Initial energy"))
        res.scalar("energy_drift", drift, "", t("Dérive relative d'énergie", "Relative energy drift"))
        res.check(t("Conservation de l'énergie (RK4)", "Energy conservation (RK4)"), drift, 0.0,
                  tol=1e-4, mode="abs")
        # Erreur : pas divisé par deux sur 1 s
        n_short = min(n, int(round(1.0 / dt)))
        a = _rk4_dp(y0, dt, n_short, args)[-1]
        b = _rk4_dp(y0, dt / 2, 2 * n_short, args)[-1]
        res.error(t("Erreur de troncature sur θ après 1 s (Δt vs Δt/2)", "Truncation error on θ after 1 s (Δt vs Δt/2)"),
                  float(np.max(np.abs(a[:2] - b[:2])) * 16 / 15), t("Richardson, RK4 ordre 4", "Richardson, RK4 order 4"))
        idx = downsample(tt, 800)
        res.plot("angles", t("Angles θ₁, θ₂", "Angles θ₁, θ₂"), "t [s]", "θ [rad]",
                 [{"name": "θ₁", "x": tt[idx], "y": ref[idx, 0], "mode": "lines"},
                  {"name": "θ₂", "x": tt[idx], "y": ref[idx, 1], "mode": "lines"}])
        res.plot("separation", t("Divergence de deux trajectoires voisines", "Divergence of two nearby trajectories"),
                 "t [s]", "‖δ(t)‖", [{"name": "‖δ‖", "x": tt[idx], "y": np.maximum(sep_free[idx], 1e-300), "mode": "lines"},
                                    {"name": "δ₀ e^{λt}", "x": tt[idx], "y": d0 * np.exp(lam * tt[idx]), "mode": "lines", "dash": "dash"}],
                 log_y=True)
        res.plot("energy", t("Énergie totale", "Total energy"), "t [s]", "E [J]",
                 [{"name": "E", "x": tt[idx], "y": E[idx], "mode": "lines"}])
        L1, L2 = p["L1"], p["L2"]
        x1 = L1 * np.sin(ref[:, 0]); y1 = -L1 * np.cos(ref[:, 0])
        x2 = x1 + L2 * np.sin(ref[:, 1]); y2 = y1 - L2 * np.cos(ref[:, 1])
        res.plot("trajectory", t("Trajectoire de la masse 2", "Trajectory of mass 2"), "x [m]", "y [m]",
                 [{"name": "m₂", "x": x2[idx], "y": y2[idx], "mode": "lines"}])
        fi = _frames_idx(n + 1)
        R = 1.1 * (L1 + L2)
        res.animation = {"kind": "particles2d", "dt": float(tt[fi[1]] - tt[fi[0]]) if len(fi) > 1 else 0.0,
                         "pivot": [0.0, 0.0], "chain": True, "trail": True, "unit": "m", "bounds": [-R, R, -R, R],
                         "frames": [{"t": float(tt[i]), "points": [[x1[i], y1[i]], [x2[i], y2[i]]]} for i in fi]}


# =========================================================================== Kepler
def _kepler_acc(r: np.ndarray, mu: float) -> np.ndarray:
    return -mu * r / np.linalg.norm(r) ** 3


@register
class OrbitalMechanics(Simulation):
    id = "orbital-mechanics"
    domain = "classical"
    title = t("Mécanique orbitale (problème de Kepler)", "Orbital mechanics (Kepler problem)")
    summary = t("Orbite elliptique à deux corps : Verlet symplectique vs RK4, lois de Kepler, invariants.",
                "Two-body elliptical orbit: symplectic Verlet vs RK4, Kepler's laws, invariants.")
    equations = [
        r"\ddot{\mathbf r} = -\frac{\mu\,\mathbf r}{r^3},\qquad \mu = G(M+m)",
        r"T = 2\pi\sqrt{a^3/\mu}\quad\text{(3\textsuperscript{e} loi de Kepler)}",
        r"E = \tfrac12 v^2 - \frac{\mu}{r} = -\frac{\mu}{2a},\qquad \mathbf L = \mathbf r\times\mathbf v",
        r"\mathbf e = \frac{\mathbf v\times\mathbf L}{\mu} - \frac{\mathbf r}{r}\quad\text{(vecteur de Runge–Lenz)}",
    ]
    assumptions = [
        t("Problème réduit à un corps (masse réduite) ; pas de perturbations.", "Reduced one-body problem; no perturbations."),
        t("Unités : UA, années, masses solaires ; G = 4π² UA³ M☉⁻¹ an⁻².", "Units: AU, years, solar masses; G = 4π² AU³ M☉⁻¹ yr⁻²."),
        t("Pas de temps fixe ; départ au périhélie.", "Fixed time step; start at perihelion."),
    ]
    explanation = t(
        "L'intégrateur de Verlet (vitesse) est symplectique : l'énergie oscille sans dériver et le moment cinétique "
        "est conservé exactement (force centrale). RK4, plus précis à court terme, n'est pas symplectique : son "
        "énergie dérive lentement. La période mesurée (retour de l'angle polaire à 2π) est comparée à la troisième "
        "loi de Kepler, et l'excentricité au vecteur de Runge–Lenz.",
        "Velocity Verlet is symplectic: energy oscillates without drifting and angular momentum is conserved exactly "
        "(central force). RK4, more accurate in the short term, is not symplectic: its energy drifts slowly. The "
        "measured period (polar angle returning to 2π) is compared with Kepler's third law, and the eccentricity with "
        "the Runge–Lenz vector.")
    params = [
        Param("a", t("Demi-grand axe a", "Semi-major axis a"), 1.0, unit="AU", min=0.05, max=100.0),
        Param("e", t("Excentricité e", "Eccentricity e"), 0.5, unit="", min=0.0, max=0.95, step=0.01),
        Param("M", t("Masse centrale M (+m)", "Central mass M (+m)"), 1.0, unit="M☉", min=0.01, max=100.0),
        Param("n_orbits", t("Nombre d'orbites", "Number of orbits"), 5, kind="int", min=1, max=50),
        Param("steps_per_orbit", t("Pas par orbite", "Steps per orbit"), 1000, kind="int", min=50, max=20000),
    ]
    references = ["H. Goldstein, C. Poole, J. Safko, Classical Mechanics, 3rd ed. (2002), ch. 3",
                  "E. Hairer, C. Lubich, G. Wanner, Geometric Numerical Integration (Springer, 2006)"]
    tags = ["symplectic", "kepler", "verlet"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        a, e, mu = p["a"], p["e"], G_AU * p["M"]
        T = 2 * math.pi * math.sqrt(a**3 / mu)
        nsteps = p["n_orbits"] * p["steps_per_orbit"] + max(2, p["steps_per_orbit"] // 20)  # marge pour détecter le dernier retour
        if nsteps > 320_000:
            raise ParamError("n_orbits × steps_per_orbit > 300 000")
        dt = T / p["steps_per_orbit"]
        r0 = np.array([a * (1 - e), 0.0])
        v0 = np.array([0.0, math.sqrt(mu * (1 + e) / (a * (1 - e)))])
        rv, vv = np.empty((nsteps + 1, 2)), np.empty((nsteps + 1, 2))
        rr, vr = np.empty((nsteps + 1, 2)), np.empty((nsteps + 1, 2))
        rv[0], vv[0], rr[0], vr[0] = r0, v0, r0, v0
        r, v = r0.copy(), v0.copy()
        acc = _kepler_acc(r, mu)
        for k in range(nsteps):  # Verlet vitesse
            v_half = v + 0.5 * dt * acc
            r = r + dt * v_half
            acc = _kepler_acc(r, mu)
            v = v_half + 0.5 * dt * acc
            rv[k + 1], vv[k + 1] = r, v
        r, v = r0.copy(), v0.copy()
        for k in range(nsteps):  # RK4
            k1r, k1v = v, _kepler_acc(r, mu)
            k2r, k2v = v + 0.5 * dt * k1v, _kepler_acc(r + 0.5 * dt * k1r, mu)
            k3r, k3v = v + 0.5 * dt * k2v, _kepler_acc(r + 0.5 * dt * k2r, mu)
            k4r, k4v = v + dt * k3v, _kepler_acc(r + dt * k3r, mu)
            r = r + dt / 6 * (k1r + 2 * k2r + 2 * k3r + k4r)
            v = v + dt / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
            rr[k + 1], vr[k + 1] = r, v

        def inv(R: np.ndarray, V: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            E = 0.5 * np.sum(V**2, axis=1) - mu / np.linalg.norm(R, axis=1)
            Lz = R[:, 0] * V[:, 1] - R[:, 1] * V[:, 0]
            return E, Lz

        Ev, Lv = inv(rv, vv)
        Er, Lr = inv(rr, vr)
        E_ex = -mu / (2 * a)
        tt = np.arange(nsteps + 1) * dt
        # période : angle polaire déroulé
        ang = np.unwrap(np.arctan2(rv[:, 1], rv[:, 0]))
        crossings = []
        for kk in range(1, p["n_orbits"] + 1):
            j = np.searchsorted(ang, 2 * math.pi * kk)
            if 0 < j <= nsteps:
                crossings.append(tt[j - 1] + (2 * math.pi * kk - ang[j - 1]) * dt / (ang[j] - ang[j - 1]))
        T_num = float(crossings[-1] / len(crossings)) if crossings else float("nan")
        Lz_last = vv[-1]
        Lvec = rv[-1, 0] * Lz_last[1] - rv[-1, 1] * Lz_last[0]
        evec = np.array([Lz_last[1] * Lvec, -Lz_last[0] * Lvec]) / mu - rv[-1] / np.linalg.norm(rv[-1])
        e_num = float(np.linalg.norm(evec))
        res.scalar("T_kepler", T, "an / yr", t("Période de Kepler", "Kepler period"))
        res.scalar("T_num", T_num, "an / yr", t("Période mesurée (Verlet)", "Measured period (Verlet)"))
        res.scalar("e_num", e_num, "", t("Excentricité (Runge–Lenz, fin)", "Eccentricity (Runge–Lenz, end)"))
        dEv = float(np.max(np.abs(Ev - E_ex)) / abs(E_ex))
        dEr = float(np.max(np.abs(Er - E_ex)) / abs(E_ex))
        res.scalar("dE_verlet", dEv, "", t("Erreur relative max d'énergie (Verlet)", "Max relative energy error (Verlet)"))
        res.scalar("dE_rk4", dEr, "", t("Erreur relative max d'énergie (RK4)", "Max relative energy error (RK4)"))
        if e > 0.6 and p["steps_per_orbit"] < 5000:
            res.note(t("Forte excentricité : le pas fixe est trop grossier au périhélie ; augmenter le nombre de pas par orbite.",
                       "High eccentricity: the fixed step is too coarse at perihelion; increase steps per orbit."))
        res.check(t("Période vs 3e loi de Kepler", "Period vs Kepler's 3rd law"), T_num, T, tol=1e-3, unit="an",
                  reference_label="2π√(a³/μ)")
        res.check(t("Moment cinétique conservé (Verlet)", "Angular momentum conserved (Verlet)"),
                  float(np.max(np.abs(Lv - Lv[0])) / abs(Lv[0])), 0.0, tol=1e-10, mode="abs")
        res.check(t("Énergie bornée (Verlet, erreur relative)", "Bounded energy (Verlet, relative error)"),
                  dEv, 0.0, tol=1e-3, mode="abs")
        res.check(t("Excentricité vs valeur initiale", "Eccentricity vs initial value"), e_num, e, tol=1e-3, mode="abs")
        # erreur : Verlet est d'ordre 2 → l'erreur d'énergie fournit l'échelle
        res.error(t("Erreur relative d'énergie Verlet (oscillation bornée)", "Verlet relative energy error (bounded oscillation)"),
                  dEv, t("max |E−E_exact|/|E_exact|", "max |E−E_exact|/|E_exact|"))
        idx = downsample(tt, 800)
        th = np.linspace(0, 2 * math.pi, 400)
        rex = a * (1 - e**2) / (1 + e * np.cos(th))
        res.plot("orbit", t("Orbite", "Orbit"), "x [AU]", "y [AU]",
                 [{"name": "Verlet", "x": rv[idx, 0], "y": rv[idx, 1], "mode": "lines"},
                  {"name": "RK4", "x": rr[idx, 0], "y": rr[idx, 1], "mode": "lines", "dash": "dot"},
                  {"name": "ellipse exacte / exact", "x": rex * np.cos(th), "y": rex * np.sin(th), "mode": "lines", "dash": "dash"},
                  {"name": "M", "x": [0.0], "y": [0.0], "mode": "markers"}], extra={"equal_axes": True})
        res.plot("energy_error", t("Erreur relative d'énergie", "Relative energy error"), "t [an / yr]", "|ΔE/E|",
                 [{"name": "Verlet", "x": tt[idx], "y": np.maximum(np.abs(Ev[idx] - E_ex) / abs(E_ex), 1e-17), "mode": "lines"},
                  {"name": "RK4", "x": tt[idx], "y": np.maximum(np.abs(Er[idx] - E_ex) / abs(E_ex), 1e-17), "mode": "lines"}], log_y=True)
        fi = _frames_idx(nsteps + 1)
        R = a * (1 + e) * 1.1
        res.animation = {"kind": "particles2d", "dt": float(tt[fi[1]] - tt[fi[0]]), "trail": True, "unit": "AU",
                         "bounds": [-R, R, -R, R], "fixed": [[0.0, 0.0]],
                         "frames": [{"t": float(tt[i]), "points": [[rv[i, 0], rv[i, 1]]]} for i in fi]}


# =========================================================================== N corps
FIG8_X1 = (0.97000436, -0.24308753)
FIG8_V3 = (-0.93240737, -0.86473146)
FIG8_T = 6.32591398


def _nbody_acc(x: np.ndarray, m: np.ndarray, G: float, eps: float) -> np.ndarray:
    d = x[None, :, :] - x[:, None, :]           # d[i,j] = x_j - x_i
    r2 = np.sum(d**2, axis=-1) + eps**2
    np.fill_diagonal(r2, 1.0)
    inv3 = r2 ** -1.5
    np.fill_diagonal(inv3, 0.0)
    return G * np.einsum("ij,ijk->ik", inv3 * m[None, :], d)


def _nbody_energy(x: np.ndarray, v: np.ndarray, m: np.ndarray, G: float, eps: float) -> float:
    K = 0.5 * np.sum(m * np.sum(v**2, axis=1))
    d = x[None, :, :] - x[:, None, :]
    r = np.sqrt(np.sum(d**2, axis=-1) + eps**2)
    iu = np.triu_indices(len(m), 1)
    U = -G * np.sum(m[iu[0]] * m[iu[1]] / r[iu])
    return float(K + U)


@register
class NBody(Simulation):
    id = "n-body"
    domain = "classical"
    title = t("Problème à N corps (gravitation)", "N-body problem (gravity)")
    summary = t("Intégrateur leapfrog : orbite en huit à trois corps, système Soleil–Terre–Jupiter, amas aléatoire.",
                "Leapfrog integrator: three-body figure-eight, Sun–Earth–Jupiter system, random cluster.")
    equations = [
        r"\ddot{\mathbf r}_i = G\sum_{j\ne i} m_j\frac{\mathbf r_j-\mathbf r_i}{\left(|\mathbf r_j-\mathbf r_i|^2+\varepsilon^2\right)^{3/2}}",
        r"E = \sum_i\tfrac12 m_iv_i^2 - G\sum_{i<j}\frac{m_im_j}{\sqrt{r_{ij}^2+\varepsilon^2}},\quad \mathbf P=\sum_i m_i\mathbf v_i,\quad \mathbf L=\sum_i m_i\mathbf r_i\times\mathbf v_i",
    ]
    assumptions = [
        t("Gravitation newtonienne, masses ponctuelles, adoucissement ε (évite les singularités).", "Newtonian gravity, point masses, softening ε (avoids singularities)."),
        t("Leapfrog kick–drift–kick (symplectique, ordre 2), pas fixe.", "Kick–drift–kick leapfrog (symplectic, 2nd order), fixed step."),
        t("Huit : unités G = m = 1 (Chenciner & Montgomery 2000). Soleil–Terre–Jupiter : orbites circulaires coplanaires approchées.", "Figure-eight: units G = m = 1 (Chenciner & Montgomery 2000). Sun–Earth–Jupiter: approximate circular coplanar orbits."),
    ]
    explanation = t(
        "Chaque pas calcule les N(N−1)/2 interactions de paires. Le leapfrog conserve exactement l'impulsion totale "
        "et le moment cinétique (forces de paires centrales et opposées) et maintient l'énergie bornée. L'orbite en "
        "huit est une solution périodique exacte du problème à trois corps : après une période T ≈ 6,3259, les corps "
        "reviennent à leurs positions initiales.",
        "Each step evaluates the N(N−1)/2 pair interactions. Leapfrog conserves total momentum and angular momentum "
        "exactly (central, opposite pair forces) and keeps energy bounded. The figure-eight is an exact periodic "
        "solution of the three-body problem: after one period T ≈ 6.3259 the bodies return to their initial positions.")
    params = [
        Param("preset", t("Configuration", "Configuration"), "figure-eight", kind="choice",
              choices=["figure-eight", "sun-earth-jupiter", "random-cluster"]),
        Param("N", t("Nombre de corps (amas)", "Number of bodies (cluster)"), 20, kind="int", min=2, max=50),
        Param("t_max", t("Durée (unités du preset)", "Duration (preset units)"), 6.32591398, min=0.01, max=1000.0),
        Param("steps", t("Nombre de pas", "Number of steps"), 4000, kind="int", min=100, max=100000),
        Param("softening", t("Adoucissement ε", "Softening ε"), 0.0, min=0.0, max=1.0, step=0.001),
    ]
    references = ["A. Chenciner & R. Montgomery, Ann. Math. 152, 881 (2000)", "C. Moore, Phys. Rev. Lett. 70, 3675 (1993)",
                  "S. J. Aarseth, Gravitational N-Body Simulations (CUP, 2003)"]
    stochastic = True
    tags = ["leapfrog", "gravity", "symplectic"]

    def _init(self, p: dict[str, Any], rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, str, list[str]]:
        if p["preset"] == "figure-eight":
            x1 = np.array([*FIG8_X1, 0.0]); v3 = np.array([*FIG8_V3, 0.0])
            x = np.array([x1, -x1, np.zeros(3)])
            v = np.array([-v3 / 2, -v3 / 2, v3])
            return x, v, np.ones(3), 1.0, "G=1", ["1", "2", "3"]
        if p["preset"] == "sun-earth-jupiter":
            # masses en M☉ : Terre 3.003e-6, Jupiter 9.546e-4 ; a = 1 et 5.20 UA (orbites circulaires approchées)
            m = np.array([1.0, 3.003e-6, 9.546e-4])
            x = np.array([[0, 0, 0], [1.0, 0, 0], [0, 5.20, 0]], dtype=float)
            v = np.array([[0, 0, 0], [0, 2 * math.pi, 0], [-2 * math.pi / math.sqrt(5.20), 0, 0]], dtype=float)
            names = ["Soleil/Sun", "Terre/Earth", "Jupiter"]
            G = G_AU
        else:
            N = p["N"]
            m = np.full(N, 1.0 / N)
            x = rng.normal(size=(N, 3))
            x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
            x *= rng.random((N, 1)) ** (1 / 3)
            v = rng.normal(scale=0.3, size=(N, 3))
            G = 1.0
            names = [str(i + 1) for i in range(N)]
        # repère du centre de masse
        x -= np.sum(m[:, None] * x, axis=0) / m.sum()
        v -= np.sum(m[:, None] * v, axis=0) / m.sum()
        return x, v, m, G, "AU, yr, M☉" if p["preset"] == "sun-earth-jupiter" else "N-body units (G=1)", names

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        x, v, m, G, units, names = self._init(p, rng)
        if p["preset"] != "random-cluster":
            x0 = x.copy()
        eps = p["softening"]
        if p["preset"] == "random-cluster" and eps == 0:
            eps = 0.05
            res.note(t("ε = 0,05 imposé pour l'amas aléatoire (rencontres proches).", "ε = 0.05 enforced for the random cluster (close encounters)."))
        n = p["steps"]
        if len(m) ** 2 * n > 3e7:
            raise ParamError("N² × steps trop grand (> 3e7)")
        dt = p["t_max"] / n
        X = np.empty((n + 1,) + x.shape)
        X[0] = x
        E0 = _nbody_energy(x, v, m, G, eps)
        P0 = np.sum(m[:, None] * v, axis=0)
        L0 = np.sum(m[:, None] * np.cross(x, v), axis=0)
        Es = np.empty(n + 1); Es[0] = E0
        a = _nbody_acc(x, m, G, eps)
        for k in range(n):
            v = v + 0.5 * dt * a
            x = x + dt * v
            a = _nbody_acc(x, m, G, eps)
            v = v + 0.5 * dt * a
            X[k + 1] = x
            if k % 10 == 9 or k == n - 1:
                Es[k + 1] = _nbody_energy(x, v, m, G, eps)
            else:
                Es[k + 1] = np.nan
        P1 = np.sum(m[:, None] * v, axis=0)
        L1 = np.sum(m[:, None] * np.cross(x, v), axis=0)
        mask = np.isfinite(Es)
        dE = float(np.max(np.abs(Es[mask] - E0)) / abs(E0))
        pscale = float(np.sum(m * np.linalg.norm(v, axis=1))) or 1.0
        lscale = float(np.sum(m * np.linalg.norm(np.cross(x, v), axis=1))) or 1.0
        res.scalar("E0", E0, units, t("Énergie totale initiale", "Initial total energy"))
        res.scalar("dE", dE, "", t("Dérive relative max de l'énergie", "Max relative energy drift"))
        res.check(t("Conservation de l'impulsion totale", "Total momentum conservation"),
                  float(np.linalg.norm(P1 - P0)) / pscale, 0.0, tol=1e-10, mode="abs")
        res.check(t("Conservation du moment cinétique", "Angular momentum conservation"),
                  float(np.linalg.norm(L1 - L0)) / lscale, 0.0, tol=1e-9, mode="abs")
        tolE = 1e-2 if p["preset"] == "random-cluster" else 1e-4
        res.check(t("Énergie bornée (dérive relative)", "Bounded energy (relative drift)"), dE, 0.0, tol=tolE, mode="abs")
        if p["preset"] == "figure-eight" and abs(p["t_max"] - FIG8_T) < 1e-6:
            ret = float(np.max(np.linalg.norm(X[-1] - x0, axis=1)))
            res.check(t("Retour aux positions initiales après une période", "Return to initial positions after one period"),
                      ret, 0.0, tol=max(1e-3, 200.0 / n**2), mode="abs", reference_label="T = 6.32591398")
        res.error(t("Dérive d'énergie (indicateur d'erreur du leapfrog, O(Δt²))", "Energy drift (leapfrog error indicator, O(Δt²))"),
                  dE, t("max |ΔE/E₀|", "max |ΔE/E₀|"))
        tt = np.arange(n + 1) * dt
        idx = downsample(tt, 600)
        res.plot("xy", t("Trajectoires (plan xy)", "Trajectories (xy plane)"), "x", "y",
                 [{"name": names[i], "x": X[idx, i, 0], "y": X[idx, i, 1], "mode": "lines"} for i in range(min(len(m), 20))],
                 extra={"equal_axes": True})
        res.plot("energy", t("Erreur relative d'énergie", "Relative energy error"), "t", "|ΔE/E₀|",
                 [{"name": "leapfrog", "x": tt[mask], "y": np.maximum(np.abs(Es[mask] - E0) / abs(E0), 1e-17), "mode": "lines"}],
                 log_y=True)
        res.field_("trajectories", "trajectories3d", t("Trajectoires 3D", "3D trajectories"),
                   {"paths": [X[idx, i, :].tolist() for i in range(len(m))], "names": names, "unit": units})
        fi = _frames_idx(n + 1)
        R = float(np.max(np.abs(X[:, :, :2]))) * 1.05
        res.animation = {"kind": "particles2d", "dt": float(tt[fi[1]] - tt[fi[0]]), "trail": True, "unit": units,
                         "bounds": [-R, R, -R, R], "names": names,
                         "frames": [{"t": float(tt[i]), "points": X[i, :, :2].tolist()} for i in fi]}
