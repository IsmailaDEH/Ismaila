"""Information quantique : qubit (sphère de Bloch), états de Bell, décohérence de Lindblad, circuits.

Implémentation maison (vecteur d'état et matrice densité en NumPy). QuTiP et Qiskit ne sont pas
requis : les opérations utilisées (portes à 1–3 qubits, superopérateur de Lindblad 4×4) sont
suffisamment petites pour être codées et testées directement contre des résultats analytiques.

Conventions : |0⟩ = pôle nord de la sphère de Bloch (⟨σz⟩ = +1) ; dans un registre, le qubit 0
est le bit de poids fort (étiquette « q0 q1 … »).
"""
from __future__ import annotations

import math
import re
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import expm, sqrtm

from app.core.i18n import t
from app.sim.base import Param, ParamError, Result, Simulation, downsample, register

I2 = np.eye(2, dtype=complex)
SX = np.array([[0, 1], [1, 0]], dtype=complex)
SY = np.array([[0, -1j], [1j, 0]], dtype=complex)
SZ = np.array([[1, 0], [0, -1]], dtype=complex)
PAULI = [SX, SY, SZ]


def bloch_vector(rho: np.ndarray) -> list[float]:
    return [float(np.real(np.trace(rho @ s))) for s in PAULI]


# =========================================================================== 4. qubit de Bloch
@register
class QubitBloch(Simulation):
    id = "qubit-bloch"
    domain = "quantum"
    title = t("Qubit et sphère de Bloch : oscillations de Rabi", "Qubit and Bloch sphere: Rabi oscillations")
    summary = t("Précession d'un qubit piloté (Ω, Δ) intégrée numériquement et comparée à la formule de Rabi.",
                "Driven-qubit precession (Ω, Δ) integrated numerically and compared with Rabi's formula.")
    equations = [
        r"H = \frac{\hbar}{2}\left(\Delta\,\sigma_z + \Omega\,\sigma_x\right)",
        r"i\hbar\,\frac{d}{dt}|\psi\rangle = H|\psi\rangle,\qquad \vec r = \left(\langle\sigma_x\rangle,\langle\sigma_y\rangle,\langle\sigma_z\rangle\right)",
        r"P_{1}(t) = \frac{\Omega^2}{\Omega^2+\Delta^2}\sin^2\!\left(\frac{\sqrt{\Omega^2+\Delta^2}}{2}\,t\right)\quad(|\psi(0)\rangle=|0\rangle)",
    ]
    assumptions = [
        t("Qubit isolé (pas de décohérence), référentiel tournant, approximation de l'onde tournante.",
          "Isolated qubit (no decoherence), rotating frame, rotating-wave approximation."),
        t("Fréquences données en MHz (Ω/2π, Δ/2π), temps en µs.", "Frequencies in MHz (Ω/2π, Δ/2π), time in µs."),
    ]
    explanation = t(
        "L'équation de Schrödinger est intégrée par Runge–Kutta d'ordre 5(4) à tolérance serrée, puis la population "
        "de $|1\\rangle$ est comparée à la formule de Rabi. Le vecteur de Bloch d'un état pur reste sur la sphère "
        "unité ($|\\vec r|=1$) et précesse autour de l'axe $(\\Omega, 0, \\Delta)$.",
        "The Schrödinger equation is integrated with a tight-tolerance Runge–Kutta 5(4); the $|1\\rangle$ population "
        "is compared with Rabi's formula. A pure state's Bloch vector stays on the unit sphere ($|\\vec r|=1$) and "
        "precesses around the axis $(\\Omega, 0, \\Delta)$.")
    params = [
        Param("omega_mhz", t("Fréquence de Rabi Ω/2π", "Rabi frequency Ω/2π"), 1.0, unit="MHz", min=0.0, max=100.0, step=0.01),
        Param("delta_mhz", t("Désaccord Δ/2π", "Detuning Δ/2π"), 0.5, unit="MHz", min=-100.0, max=100.0, step=0.01),
        Param("theta0", t("θ initial", "Initial θ"), 0.0, unit="rad", min=0.0, max=math.pi, step=0.01),
        Param("phi0", t("φ initial", "Initial φ"), 0.0, unit="rad", min=-math.pi, max=math.pi, step=0.01),
        Param("t_max", t("Durée", "Duration"), 2.0, unit="µs", min=0.01, max=100.0, step=0.01),
        Param("n_t", t("Points en temps", "Time points"), 400, kind="int", min=20, max=4000),
    ]
    references = ["I. I. Rabi, Phys. Rev. 51, 652 (1937)",
                  "M. A. Nielsen, I. L. Chuang, Quantum Computation and Quantum Information (CUP, 2000)"]
    tags = ["bloch-sphere", "rabi"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        Om, De = 2 * math.pi * p["omega_mhz"], 2 * math.pi * p["delta_mhz"]  # rad/µs
        H = 0.5 * (De * SZ + Om * SX)
        th, ph = p["theta0"], p["phi0"]
        psi0 = np.array([math.cos(th / 2), np.exp(1j * ph) * math.sin(th / 2)], dtype=complex)
        ts = np.linspace(0, p["t_max"], p["n_t"])

        def rhs(_t: float, y: np.ndarray) -> np.ndarray:
            return -1j * (H @ y)

        sol = solve_ivp(rhs, (0, ts[-1]), psi0, t_eval=ts, rtol=1e-10, atol=1e-12, method="DOP853")
        psi = sol.y.T  # (n_t, 2)
        r = np.array([[float(np.real(np.conj(v) @ s @ v)) for s in PAULI] for v in psi])
        P1 = np.abs(psi[:, 1]) ** 2
        # solution exacte U(t) = exp(-iHt)
        exact = np.array([expm(-1j * H * tt) @ psi0 for tt in ts])
        dev = float(np.max(np.abs(np.abs(exact[:, 1]) ** 2 - P1)))
        res.check(t("P₁(t) numérique vs exp(−iHt)", "Numerical P₁(t) vs exp(−iHt)"), dev, 0.0, tol=1e-7, mode="abs")
        norm_dev = float(np.max(np.abs(np.linalg.norm(r, axis=1) - 1)))
        res.check(t("|r| = 1 (état pur)", "|r| = 1 (pure state)"), norm_dev, 0.0, tol=1e-7, mode="abs")
        Om_eff = math.hypot(Om, De)
        if th == 0.0:
            rabi = (Om**2 / Om_eff**2 if Om_eff > 0 else 0.0) * np.sin(Om_eff * ts / 2) ** 2
            res.check(t("Formule de Rabi", "Rabi formula"), float(np.max(np.abs(rabi - P1))), 0.0, tol=1e-7, mode="abs",
                      reference_label="Ω²/Ω'² sin²(Ω't/2)")
            res.plot("rabi", t("Population de |1⟩", "Population of |1⟩"), "t [µs]", "P₁",
                     [{"name": "numérique / numerical", "x": ts.tolist(), "y": P1.tolist(), "mode": "lines"},
                      {"name": "Rabi", "x": ts.tolist(), "y": rabi.tolist(), "mode": "lines", "dash": "dash"}])
        else:
            res.plot("rabi", t("Population de |1⟩", "Population of |1⟩"), "t [µs]", "P₁",
                     [{"name": "P₁(t)", "x": ts.tolist(), "y": P1.tolist(), "mode": "lines"}])
        res.plot("bloch_components", t("Composantes du vecteur de Bloch", "Bloch vector components"), "t [µs]", "⟨σ⟩",
                 [{"name": n, "x": ts.tolist(), "y": r[:, i].tolist(), "mode": "lines"} for i, n in enumerate(["⟨σx⟩", "⟨σy⟩", "⟨σz⟩"])])
        res.scalar("rabi_eff", Om_eff / (2 * math.pi), "MHz", t("Fréquence de Rabi généralisée Ω'/2π", "Generalised Rabi frequency Ω'/2π"))
        res.scalar("P1_max", Om**2 / Om_eff**2 if Om_eff > 0 else 0.0, "", t("Contraste max Ω²/Ω'²", "Max contrast Ω²/Ω'²"))
        res.scalar("period", 2 * math.pi / Om_eff if Om_eff > 0 else float("inf"), "µs", t("Période de Rabi", "Rabi period"))
        res.error(t("Erreur max d'intégration RK", "Max RK integration error"), dev, t("vs exponentielle matricielle", "vs matrix exponential"))
        idx = downsample(ts, 300)
        res.field_("bloch", "bloch", t("Sphère de Bloch", "Bloch sphere"),
                   {"vectors": [r[-1].tolist()], "labels": ["ψ(t_max)"], "trajectory": r[idx].tolist(),
                    "axis": [Om / Om_eff, 0.0, De / Om_eff] if Om_eff > 0 else [0, 0, 1]})


# =========================================================================== 5. états de Bell
BELL = {
    "phi_plus": np.array([1, 0, 0, 1]) / math.sqrt(2),
    "phi_minus": np.array([1, 0, 0, -1]) / math.sqrt(2),
    "psi_plus": np.array([0, 1, 1, 0]) / math.sqrt(2),
    "psi_minus": np.array([0, 1, -1, 0]) / math.sqrt(2),
}


def partial_trace(rho: np.ndarray, keep: int) -> np.ndarray:
    r = rho.reshape(2, 2, 2, 2)
    return np.einsum("ijkj->ik", r) if keep == 0 else np.einsum("jijk->ik", r)


def von_neumann(rho: np.ndarray) -> float:
    w = np.linalg.eigvalsh(rho)
    w = w[w > 1e-14]
    return float(-np.sum(w * np.log2(w)))


def concurrence(rho: np.ndarray) -> float:
    """Concurrence de Wootters (PRL 80, 2245, 1998)."""
    yy = np.kron(SY, SY)
    rt = yy @ rho.conj() @ yy
    ev = np.sqrt(np.clip(np.sort(np.real(np.linalg.eigvals(rho @ rt)))[::-1], 0, None))
    return float(max(0.0, ev[0] - ev[1] - ev[2] - ev[3]))


def negativity(rho: np.ndarray) -> float:
    pt = rho.reshape(2, 2, 2, 2).transpose(0, 3, 2, 1).reshape(4, 4)
    w = np.linalg.eigvalsh(pt)
    return float(np.sum(np.abs(w[w < 0])))


def chsh_max(rho: np.ndarray) -> float:
    """Valeur CHSH maximale (Horodecki et al., Phys. Lett. A 200, 340, 1995)."""
    Tm = np.array([[np.real(np.trace(rho @ np.kron(a, b))) for b in PAULI] for a in PAULI])
    w = np.sort(np.linalg.eigvalsh(Tm.T @ Tm))[::-1]
    return float(2 * math.sqrt(max(w[0] + w[1], 0.0)))


def observable(theta: float) -> np.ndarray:
    """Observable de spin dans le plan x–z : cosθ σz + sinθ σx."""
    return math.cos(theta) * SZ + math.sin(theta) * SX


@register
class BellStates(Simulation):
    id = "bell-states"
    domain = "quantum"
    title = t("Intrication : états de Bell et matrice densité", "Entanglement: Bell states and density matrix")
    summary = t("Matrice densité à deux qubits, entropie d'intrication, concurrence, inégalité CHSH, bruit et mesures simulées.",
                "Two-qubit density matrix, entanglement entropy, concurrence, CHSH inequality, noise and simulated measurements.")
    equations = [
        r"|\Phi^\pm\rangle = \tfrac{1}{\sqrt2}(|00\rangle\pm|11\rangle),\quad |\Psi^\pm\rangle = \tfrac{1}{\sqrt2}(|01\rangle\pm|10\rangle)",
        r"S(\rho_A) = -\mathrm{Tr}\,\rho_A\log_2\rho_A,\qquad \rho_A = \mathrm{Tr}_B\,\rho",
        r"C(\rho) = \max(0,\lambda_1-\lambda_2-\lambda_3-\lambda_4),\ \lambda_i^2 = \mathrm{eig}\!\left[\rho(\sigma_y\otimes\sigma_y)\rho^*(\sigma_y\otimes\sigma_y)\right]",
        r"S_{\mathrm{CHSH}}^{\max} = 2\sqrt{m_1+m_2}\le 2\sqrt2,\quad m_i = \mathrm{eig}(T^{\mathsf T}T),\ T_{ij}=\mathrm{Tr}\,\rho\,\sigma_i\otimes\sigma_j",
        r"\rho_{\text{dépol.}} = (1-p)\rho + p\,\tfrac{I}{4}",
    ]
    assumptions = [
        t("Deux qubits idéaux ; le bruit est un canal dépolarisant global ou un déphasage local sur chaque qubit.",
          "Two ideal qubits; noise is a global depolarising channel or local dephasing on each qubit."),
        t("Mesures projectives idéales ; les tirages utilisent une graine reproductible.", "Ideal projective measurements; sampling uses a reproducible seed."),
        t("L'entropie de ρ_A ne mesure l'intrication que pour un état global pur.", "The entropy of ρ_A measures entanglement only for a pure global state."),
    ]
    explanation = t(
        "Pour un état de Bell, chaque qubit pris isolément est maximalement mélangé ($S(\\rho_A)=1$ bit) alors que l'état "
        "global est pur : c'est la signature de l'intrication. La concurrence de Wootters et la négativité restent valides "
        "pour les états mixtes. La valeur CHSH maximale $2\\sqrt2$ (borne de Tsirelson) viole la borne locale 2. "
        "Le bloc « mesures simulées » tire $N$ issues avec les réglages CHSH standard et compare $S$ estimé (± erreur "
        "statistique) à sa valeur exacte.",
        "For a Bell state, each qubit alone is maximally mixed ($S(\\rho_A)=1$ bit) while the global state is pure: the "
        "signature of entanglement. Wootters' concurrence and negativity remain valid for mixed states. The maximal CHSH "
        "value $2\\sqrt2$ (Tsirelson bound) violates the local bound 2. The \"simulated measurements\" block draws $N$ "
        "outcomes with the standard CHSH settings and compares the estimated $S$ (± statistical error) with its exact value.")
    params = [
        Param("state", t("État", "State"), "phi_plus", kind="choice",
              choices=["phi_plus", "phi_minus", "psi_plus", "psi_minus", "parametric"]),
        Param("theta", t("θ (paramétrique)", "θ (parametric)"), math.pi / 4, unit="rad", min=0.0, max=math.pi, step=0.01,
              help=t("|ψ⟩ = cos θ|00⟩ + e^{iφ} sin θ|11⟩", "|ψ⟩ = cos θ|00⟩ + e^{iφ} sin θ|11⟩")),
        Param("phi", t("φ (paramétrique)", "φ (parametric)"), 0.0, unit="rad", min=-math.pi, max=math.pi, step=0.01),
        Param("noise", t("Bruit", "Noise"), "none", kind="choice", choices=["none", "depolarizing", "dephasing"]),
        Param("p", t("Probabilité de bruit p", "Noise probability p"), 0.0, min=0.0, max=1.0, step=0.01),
        Param("shots", t("Nombre de mesures par réglage", "Shots per setting"), 4000, kind="int", min=10, max=1_000_000),
    ]
    references = ["J. S. Bell, Physics 1, 195 (1964)",
                  "J. F. Clauser, M. A. Horne, A. Shimony, R. A. Holt, Phys. Rev. Lett. 23, 880 (1969)",
                  "W. K. Wootters, Phys. Rev. Lett. 80, 2245 (1998)",
                  "R. Horodecki, P. Horodecki, M. Horodecki, Phys. Lett. A 200, 340 (1995)",
                  "B. S. Cirel'son, Lett. Math. Phys. 4, 93 (1980)"]
    stochastic = True
    tags = ["entanglement", "density-matrix", "chsh"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        if p["state"] == "parametric":
            psi = np.array([math.cos(p["theta"]), 0, 0, np.exp(1j * p["phi"]) * math.sin(p["theta"])], dtype=complex)
        else:
            psi = BELL[p["state"]].astype(complex)
        rho_pure = np.outer(psi, psi.conj())
        q = p["p"] if p["noise"] != "none" else 0.0
        if p["noise"] == "depolarizing":
            rho = (1 - q) * rho_pure + q * np.eye(4) / 4
        elif p["noise"] == "dephasing":
            rho = rho_pure
            for k in (0, 1):
                Zk = np.kron(SZ, I2) if k == 0 else np.kron(I2, SZ)
                rho = (1 - q / 2) * rho + (q / 2) * Zk @ rho @ Zk
        else:
            rho = rho_pure
        rhoA, rhoB = partial_trace(rho, 0), partial_trace(rho, 1)
        S_A = von_neumann(rhoA)
        C = concurrence(rho)
        N_ = negativity(rho)
        purity = float(np.real(np.trace(rho @ rho)))
        S_chsh = chsh_max(rho)
        res.scalar("purity", purity, "", t("Pureté Tr ρ²", "Purity Tr ρ²"))
        res.scalar("entropy_A", S_A, "bit", t("Entropie de ρ_A", "Entropy of ρ_A"))
        res.scalar("concurrence", C, "", t("Concurrence", "Concurrence"))
        res.scalar("negativity", N_, "", t("Négativité", "Negativity"))
        res.scalar("chsh_max", S_chsh, "", t("S_CHSH maximal", "Max S_CHSH"))
        res.scalar("tsirelson", 2 * math.sqrt(2), "", t("Borne de Tsirelson 2√2", "Tsirelson bound 2√2"))
        res.check(t("Tr ρ = 1", "Tr ρ = 1"), float(np.real(np.trace(rho))), 1.0, tol=1e-12, mode="abs")
        res.check(t("ρ ≥ 0 (valeur propre min)", "ρ ≥ 0 (min eigenvalue)"), min(float(np.min(np.linalg.eigvalsh(rho))), 0.0), 0.0,
                  tol=1e-12, mode="abs")
        # Valeurs analytiques
        if p["state"] == "parametric":
            th = p["theta"]
            C_ref = abs(math.sin(2 * th))
            c2, s2 = math.cos(th) ** 2, math.sin(th) ** 2
            S_ref = -sum(v * math.log2(v) for v in (c2, s2) if v > 1e-15)
            chsh_ref = 2 * math.sqrt(1 + math.sin(2 * th) ** 2)  # Gisin (1991)
        else:
            C_ref, S_ref, chsh_ref = 1.0, 1.0, 2 * math.sqrt(2)
        if q == 0:
            res.check(t("Concurrence vs analytique", "Concurrence vs analytic"), C, C_ref, tol=1e-9, mode="abs",
                      reference_label="|sin 2θ|" if p["state"] == "parametric" else "1 (Bell)")
            res.check(t("Entropie d'intrication vs analytique", "Entanglement entropy vs analytic"), S_A, S_ref, tol=1e-9, mode="abs",
                      unit="bit")
            res.check(t("S_CHSH max vs analytique", "Max S_CHSH vs analytic"), S_chsh, chsh_ref, tol=1e-9, mode="abs",
                      reference_label="2√(1+sin²2θ)")
        elif p["noise"] == "depolarizing" and p["state"] != "parametric":
            w = 1 - q
            res.check(t("Concurrence d'un état de Werner max(0,(3w−1)/2)", "Werner-state concurrence max(0,(3w−1)/2)"),
                      C, max(0.0, (3 * w - 1) / 2), tol=1e-9, mode="abs")
            res.check(t("S_CHSH = 2√2 (1−p)", "S_CHSH = 2√2 (1−p)"), S_chsh, 2 * math.sqrt(2) * w, tol=1e-9, mode="abs")
        # Mesures simulées avec réglages CHSH standard (optimaux pour |Φ+⟩)
        a_set, b_set = [0.0, math.pi / 2], [math.pi / 4, -math.pi / 4]
        shots = p["shots"]
        Es, Eerrs, Eex = [], [], []
        rows = []
        for i, ta in enumerate(a_set):
            for j, tb in enumerate(b_set):
                O = np.kron(observable(ta), observable(tb))
                ex = float(np.real(np.trace(rho @ O)))
                # probabilités des 4 issues (±,±) dans la base propre
                wa, va = np.linalg.eigh(observable(ta))
                wb, vb = np.linalg.eigh(observable(tb))
                probs, signs = [], []
                for ia in range(2):
                    for ib in range(2):
                        v = np.kron(va[:, ia], vb[:, ib])
                        probs.append(max(float(np.real(v.conj() @ rho @ v)), 0.0))
                        signs.append(wa[ia] * wb[ib])
                probs = np.array(probs) / sum(probs)
                counts = rng.multinomial(shots, probs)
                Ehat = float(np.dot(counts, signs) / shots)
                err = math.sqrt(max(1 - Ehat**2, 1e-12) / shots)
                Es.append(Ehat); Eerrs.append(err); Eex.append(ex)
                rows.append([f"a{i}", f"b{j}", ex, Ehat, err] + counts.tolist())
        S_hat = Es[0] - Es[1] + Es[2] + Es[3]
        S_ex = Eex[0] - Eex[1] + Eex[2] + Eex[3]
        S_err = math.sqrt(sum(e**2 for e in Eerrs))
        res.scalar("S_sampled", S_hat, "", t("S estimé (mesures simulées)", "Estimated S (simulated measurements)"), S_err)
        res.check(t("S échantillonné vs exact (5σ)", "Sampled S vs exact (5σ)"), S_hat, S_ex, tol=5 * S_err + 1e-12, mode="abs",
                  reference_label="Tr(ρ·B_CHSH)")
        res.error(t("Erreur statistique sur S", "Statistical error on S"), S_err, t("Binomiale, √((1−E²)/N) par corrélateur", "Binomial, √((1−E²)/N) per correlator"))
        res.table("chsh", t("Corrélateurs CHSH (a: 0, π/2 ; b: ±π/4)", "CHSH correlators (a: 0, π/2; b: ±π/4)"),
                  ["A", "B", "E exact", "E estimé", "σ", "n(++)", "n(+−)", "n(−+)", "n(−−)"], rows)
        labels = ["|00⟩", "|01⟩", "|10⟩", "|11⟩"]
        res.field_("rho", "density_matrix", t("Matrice densité ρ", "Density matrix ρ"),
                   {"re": np.real(rho).tolist(), "im": np.imag(rho).tolist(), "labels": labels})
        res.plot("populations", t("Populations dans la base de calcul", "Computational-basis populations"), "état / state", "P",
                 [{"name": "diag ρ", "x": labels, "y": np.real(np.diag(rho)).tolist(), "type": "bar"}])
        res.field_("bloch_reduced", "bloch", t("Vecteurs de Bloch réduits", "Reduced Bloch vectors"),
                   {"vectors": [bloch_vector(rhoA), bloch_vector(rhoB)], "labels": ["ρ_A", "ρ_B"]})
        # Concurrence et S en fonction du bruit
        ps = np.linspace(0, 1, 41)
        Cs, Ss = [], []
        for qq in ps:
            r2 = (1 - qq) * rho_pure + qq * np.eye(4) / 4
            Cs.append(concurrence(r2)); Ss.append(chsh_max(r2))
        res.plot("noise_scan", t("Robustesse au bruit dépolarisant", "Robustness to depolarising noise"), "p", "valeur / value",
                 [{"name": "C", "x": ps.tolist(), "y": Cs, "mode": "lines"},
                  {"name": "S_CHSH/2", "x": ps.tolist(), "y": [s / 2 for s in Ss], "mode": "lines"},
                  {"name": "borne locale / local bound", "x": [0, 1], "y": [1, 1], "mode": "lines", "dash": "dash"}])


# =========================================================================== 6. Lindblad
def lindblad_superop(H: np.ndarray, Ls: list[np.ndarray]) -> np.ndarray:
    """Superopérateur 𝓛 agissant sur vec(ρ) (empilement par lignes, ρ ↦ ρ.reshape(-1))."""
    d = H.shape[0]
    Id = np.eye(d)
    # vec(AρB) = (A ⊗ Bᵀ) vec(ρ) pour l'empilement par lignes
    S = -1j * (np.kron(H, Id) - np.kron(Id, H.T))
    for L in Ls:
        LdL = L.conj().T @ L
        S += np.kron(L, L.conj()) - 0.5 * np.kron(LdL, Id) - 0.5 * np.kron(Id, LdL.T)
    return S


@register
class DecoherenceLindblad(Simulation):
    id = "decoherence-lindblad"
    domain = "quantum"
    title = t("Décohérence d'un qubit (équation de Lindblad)", "Qubit decoherence (Lindblad equation)")
    summary = t("Relaxation T₁, déphasage T_φ, franges de Ramsey et Rabi amorti ; comparaison aux exponentielles exactes.",
                "T₁ relaxation, T_φ dephasing, Ramsey fringes and damped Rabi; comparison with exact exponentials.")
    equations = [
        r"\dot\rho = -\frac{i}{\hbar}[H,\rho] + \sum_k \left(L_k\rho L_k^\dagger - \tfrac12\{L_k^\dagger L_k,\rho\}\right)",
        r"L_1 = \sqrt{1/T_1}\,\sigma_-,\qquad L_2 = \sqrt{1/2T_\varphi}\,\sigma_z",
        r"\frac{1}{T_2} = \frac{1}{2T_1}+\frac{1}{T_\varphi},\qquad \rho_{11}(t)=\rho_{11}(0)e^{-t/T_1},\quad \rho_{01}(t)=\rho_{01}(0)e^{-i\Delta t-t/T_2}",
    ]
    assumptions = [
        t("Bain markovien à température nulle (pas d'excitation thermique).", "Markovian bath at zero temperature (no thermal excitation)."),
        t("Référentiel tournant : H = (ħ/2)(Δσz + Ωσx), fréquences en MHz, temps en µs.", "Rotating frame: H = (ħ/2)(Δσz + Ωσx), frequencies in MHz, time in µs."),
        t("|0⟩ = état fondamental (pôle nord), |1⟩ = état excité.", "|0⟩ = ground state (north pole), |1⟩ = excited state."),
    ]
    explanation = t(
        "L'équation maîtresse est linéaire en $\\rho$ : on construit le superopérateur $4\\times4$ et on propage "
        "exactement par $e^{\\mathcal L\\,\\delta t}$. Le protocole « relaxation » part de $|1\\rangle$ ($T_1$), « Ramsey » de "
        "$|+\\rangle$ avec un désaccord (franges amorties en $T_2$), « Rabi amorti » d'un pilotage continu. $T_2$ est "
        "ré-extrait par ajustement des données simulées, comme dans une expérience.",
        "The master equation is linear in $\\rho$: the $4\\times4$ superoperator is built and propagated exactly with "
        "$e^{\\mathcal L\\,\\delta t}$. The \"relaxation\" protocol starts from $|1\\rangle$ ($T_1$), \"Ramsey\" from $|+\\rangle$ "
        "with a detuning (fringes damped in $T_2$), \"damped Rabi\" uses continuous driving. $T_2$ is re-extracted by "
        "fitting the simulated data, as in an experiment.")
    params = [
        Param("protocol", t("Protocole", "Protocol"), "ramsey", kind="choice", choices=["relaxation", "ramsey", "rabi_damped"]),
        Param("T1", t("Temps de relaxation T₁", "Relaxation time T₁"), 20.0, unit="µs", min=0.01, max=1e4, step=0.1),
        Param("Tphi", t("Temps de déphasage pur T_φ", "Pure dephasing time T_φ"), 30.0, unit="µs", min=0.01, max=1e4, step=0.1),
        Param("delta_mhz", t("Désaccord Δ/2π", "Detuning Δ/2π"), 0.2, unit="MHz", min=-50.0, max=50.0, step=0.01),
        Param("omega_mhz", t("Fréquence de Rabi Ω/2π (Rabi amorti)", "Rabi frequency Ω/2π (damped Rabi)"), 0.5, unit="MHz", min=0.0, max=50.0, step=0.01),
        Param("t_max", t("Durée", "Duration"), 50.0, unit="µs", min=0.01, max=1e5, step=0.1),
        Param("n_t", t("Points en temps", "Time points"), 500, kind="int", min=20, max=5000),
    ]
    references = ["G. Lindblad, Commun. Math. Phys. 48, 119 (1976)",
                  "V. Gorini, A. Kossakowski, E. C. G. Sudarshan, J. Math. Phys. 17, 821 (1976)",
                  "H.-P. Breuer, F. Petruccione, The Theory of Open Quantum Systems (OUP, 2002)"]
    tags = ["open-systems", "decoherence", "lindblad"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        T1, Tphi = p["T1"], p["Tphi"]
        De = 2 * math.pi * p["delta_mhz"]
        Om = 2 * math.pi * p["omega_mhz"] if p["protocol"] == "rabi_damped" else 0.0
        H = 0.5 * (De * SZ + Om * SX)
        sm = np.array([[0, 1], [0, 0]], dtype=complex)  # σ₋ = |0⟩⟨1|
        Ls = [math.sqrt(1 / T1) * sm, math.sqrt(1 / (2 * Tphi)) * SZ]
        Lsup = lindblad_superop(H, Ls)
        ts = np.linspace(0, p["t_max"], p["n_t"])
        U = expm(Lsup * (ts[1] - ts[0]))
        if p["protocol"] == "relaxation":
            rho0 = np.array([[0, 0], [0, 1]], dtype=complex)
        elif p["protocol"] == "ramsey":
            rho0 = 0.5 * np.array([[1, 1], [1, 1]], dtype=complex)
        else:
            rho0 = np.array([[1, 0], [0, 0]], dtype=complex)
        v = rho0.reshape(-1)
        rhos = np.empty((len(ts), 2, 2), dtype=complex)
        for i in range(len(ts)):
            rhos[i] = v.reshape(2, 2)
            v = U @ v
        P1 = np.real(rhos[:, 1, 1])
        coh = rhos[:, 0, 1]
        T2 = 1 / (1 / (2 * T1) + 1 / Tphi)
        trace_err = float(np.max(np.abs(np.real(np.trace(rhos, axis1=1, axis2=2)) - 1)))
        min_eig = float(min(np.min(np.linalg.eigvalsh(r)) for r in rhos))
        res.check(t("Conservation de la trace", "Trace preservation"), trace_err, 0.0, tol=1e-10, mode="abs")
        res.check(t("Positivité de ρ", "Positivity of ρ"), min(min_eig, 0.0), 0.0, tol=1e-10, mode="abs")
        res.scalar("T2", T2, "µs", t("T₂ théorique", "Theoretical T₂"))
        if p["protocol"] in ("relaxation", "ramsey"):
            P1_ex = np.real(rho0[1, 1]) * np.exp(-ts / T1)
            coh_ex = rho0[0, 1] * np.exp(-1j * De * ts - ts / T2)
            res.check(t("ρ₁₁(t) vs e^{−t/T₁}", "ρ₁₁(t) vs e^{−t/T₁}"), float(np.max(np.abs(P1 - P1_ex))), 0.0, tol=1e-9, mode="abs")
            res.check(t("ρ₀₁(t) vs e^{−iΔt−t/T₂}", "ρ₀₁(t) vs e^{−iΔt−t/T₂}"), float(np.max(np.abs(coh - coh_ex))), 0.0, tol=1e-9, mode="abs")
        if p["protocol"] == "ramsey":
            env = 2 * np.abs(coh)
            m = env > 1e-6
            if m.sum() > 5:
                slope, _ = np.polyfit(ts[m], np.log(env[m]), 1)
                T2_fit = -1 / slope
                res.scalar("T2_fit", T2_fit, "µs", t("T₂ ajusté (enveloppe)", "Fitted T₂ (envelope)"))
                res.check(t("T₂ ajusté vs 1/(1/2T₁+1/T_φ)", "Fitted T₂ vs 1/(1/2T₁+1/T_φ)"), T2_fit, T2, tol=1e-6, mode="rel", unit="µs")
            Pp = 0.5 * (1 + 2 * np.real(coh))  # population de |+⟩ après π/2 final
            res.plot("ramsey", t("Franges de Ramsey", "Ramsey fringes"), "t [µs]", "P(+)",
                     [{"name": "P(+)", "x": ts.tolist(), "y": Pp.tolist(), "mode": "lines"},
                      {"name": "enveloppe e^{−t/T₂}", "x": ts.tolist(), "y": (0.5 + 0.5 * np.exp(-ts / T2)).tolist(), "mode": "lines", "dash": "dash"}])
        res.plot("populations", t("Population excitée et cohérence", "Excited population and coherence"), "t [µs]", "valeur / value",
                 [{"name": "ρ₁₁", "x": ts.tolist(), "y": P1.tolist(), "mode": "lines"},
                  {"name": "|ρ₀₁|", "x": ts.tolist(), "y": np.abs(coh).tolist(), "mode": "lines"},
                  {"name": "pureté / purity", "x": ts.tolist(), "y": [float(np.real(np.trace(r @ r))) for r in rhos], "mode": "lines"}])
        if p["protocol"] == "rabi_damped":
            # état stationnaire : noyau de 𝓛, comparé à la solution des équations de Bloch optiques
            w, vecs = np.linalg.eig(Lsup)
            k = int(np.argmin(np.abs(w)))
            rss = vecs[:, k].reshape(2, 2)
            rss = rss / np.trace(rss)
            pee = float(np.real(rss[1, 1]))
            pee_th = Om**2 * T1 * T2 / (2 * (1 + De**2 * T2**2 + Om**2 * T1 * T2))
            res.scalar("rho11_ss", pee, "", t("Population stationnaire ρ₁₁", "Steady-state population ρ₁₁"))
            res.check(t("État stationnaire vs équations de Bloch optiques", "Steady state vs optical Bloch equations"), pee, pee_th,
                      tol=1e-9, mode="abs", reference_label="Ω²T₁T₂ / 2(1+Δ²T₂²+Ω²T₁T₂)")
            if p["t_max"] > 10 * max(T1, T2):
                res.check(t("ρ₁₁(t_max) → état stationnaire", "ρ₁₁(t_max) → steady state"),
                          float(P1[-1]), pee_th, tol=max(2 * math.exp(-p["t_max"] / max(T1, T2)), 1e-6), mode="abs")
            else:
                res.note(t("t_max < 10·max(T₁,T₂) : le régime stationnaire n'est pas encore atteint.",
                           "t_max < 10·max(T₁,T₂): the steady state is not reached yet."))
        bl = np.array([bloch_vector(r) for r in rhos])
        idx = downsample(ts, 300)
        res.field_("bloch", "bloch", t("Trajectoire de Bloch (entre dans la boule)", "Bloch trajectory (enters the ball)"),
                   {"vectors": [bl[-1].tolist()], "labels": ["ρ(t_max)"], "trajectory": bl[idx].tolist()})
        res.error(t("Erreur de propagation (exponentielle exacte)", "Propagation error (exact exponential)"), trace_err,
                  t("e^{𝓛δt} calculée par Padé (expm) ; erreur ~ précision machine", "e^{𝓛δt} via Padé (expm); error ~ machine precision"))


# =========================================================================== 7. circuits
GATES_1Q: dict[str, np.ndarray] = {
    "H": np.array([[1, 1], [1, -1]], dtype=complex) / math.sqrt(2),
    "X": SX, "Y": SY, "Z": SZ,
    "S": np.diag([1, 1j]).astype(complex), "SDG": np.diag([1, -1j]).astype(complex),
    "T": np.diag([1, np.exp(1j * math.pi / 4)]).astype(complex),
    "TDG": np.diag([1, np.exp(-1j * math.pi / 4)]).astype(complex),
}
PARAM_1Q = {"RX", "RY", "RZ", "P"}
TWO_Q = {"CNOT", "CX", "CZ", "SWAP", "CP"}
THREE_Q = {"CCX", "CCZ"}
MAX_QUBITS = 10


def gate_matrix(name: str, theta: float | None = None) -> np.ndarray:
    if name in GATES_1Q:
        return GATES_1Q[name]
    c, s = math.cos((theta or 0) / 2), math.sin((theta or 0) / 2)
    if name == "RX":
        return np.array([[c, -1j * s], [-1j * s, c]], dtype=complex)
    if name == "RY":
        return np.array([[c, -s], [s, c]], dtype=complex)
    if name == "RZ":
        return np.diag([np.exp(-1j * theta / 2), np.exp(1j * theta / 2)]).astype(complex)
    if name == "P":
        return np.diag([1, np.exp(1j * theta)]).astype(complex)
    raise ParamError(f"porte inconnue : {name}")


def apply_1q(state: np.ndarray, U: np.ndarray, q: int, n: int) -> np.ndarray:
    st = state.reshape([2] * n)
    st = np.moveaxis(np.tensordot(U, st, axes=([1], [q])), 0, q)
    return st.reshape(-1)


def apply_controlled(state: np.ndarray, U: np.ndarray, controls: list[int], target: int, n: int) -> np.ndarray:
    st = state.reshape([2] * n).copy()
    sl: list[Any] = [slice(None)] * n
    for c in controls:
        sl[c] = 1
    sub = st[tuple(sl)]
    # l'axe cible dans le sous-tableau : décalé par le nombre de contrôles avant lui
    ax = target - sum(1 for c in controls if c < target)
    sub = np.moveaxis(np.tensordot(U, sub, axes=([1], [ax])), 0, ax)
    st[tuple(sl)] = sub
    return st.reshape(-1)


def run_circuit(n: int, gates: list[dict[str, Any]], state: np.ndarray | None = None) -> np.ndarray:
    """Simule un circuit. gates : [{name, targets, controls?, params?}]. Renvoie le vecteur d'état."""
    if not 1 <= n <= MAX_QUBITS:
        raise ParamError(f"nombre de qubits hors bornes (1–{MAX_QUBITS})")
    if state is None:
        state = np.zeros(2**n, dtype=complex)
        state[0] = 1.0
    for g in gates:
        name = g["name"].upper()
        tg = list(g.get("targets", []))
        ct = list(g.get("controls", []))
        prm = list(g.get("params", []))
        for q in tg + ct:
            if not (isinstance(q, (int, np.integer)) and 0 <= q < n):
                raise ParamError(f"qubit invalide {q} pour {name}")
        if len(set(tg + ct)) != len(tg + ct):
            raise ParamError(f"qubits répétés dans {name}")
        if name in GATES_1Q or name in PARAM_1Q:
            U = gate_matrix(name, prm[0] if prm else None)
            if name in PARAM_1Q and not prm:
                raise ParamError(f"{name} requiert un angle")
            if ct:
                state = apply_controlled(state, U, ct, tg[0], n)
            else:
                state = apply_1q(state, U, tg[0], n)
        elif name in ("CNOT", "CX"):
            state = apply_controlled(state, SX, ct, tg[0], n)
        elif name == "CZ":
            state = apply_controlled(state, SZ, ct, tg[0], n)
        elif name == "CP":
            state = apply_controlled(state, gate_matrix("P", prm[0]), ct, tg[0], n)
        elif name == "CCX":
            state = apply_controlled(state, SX, ct, tg[0], n)
        elif name == "CCZ":
            state = apply_controlled(state, SZ, ct, tg[0], n)
        elif name == "SWAP":
            a, b = tg
            st = state.reshape([2] * n)
            state = np.swapaxes(st, a, b).reshape(-1)
        else:
            raise ParamError(f"porte inconnue : {name}")
    return state


_LINE = re.compile(r"^[A-Za-z]+(\s+[^\s]+)*$")


def parse_circuit(src: str, n: int) -> list[dict[str, Any]]:
    """Syntaxe : « H 0; CNOT 0 1; RZ pi/2 1; CCX 0 1 2 ». Angles : nombres ou expressions sûres (pi)."""
    from app.sim.safe_expr import compile_expression
    if len(src) > 4000:
        raise ParamError("circuit trop long")
    gates = []
    for raw in re.split(r"[;\n]", src):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if not _LINE.match(line):
            raise ParamError(f"ligne invalide : {line!r}")
        tok = line.split()
        name = tok[0].upper()
        args = tok[1:]
        try:
            if name in PARAM_1Q or name == "CP":
                ang = float(compile_expression(args[0], ())())
                qs = [int(a) for a in args[1:]]
            else:
                ang = None
                qs = [int(a) for a in args]
        except (ValueError, IndexError) as exc:
            raise ParamError(f"arguments invalides : {line!r}") from exc
        need = 1 if (name in GATES_1Q or name in PARAM_1Q) else 2 if name in TWO_Q else 3 if name in THREE_Q else -1
        if need < 0:
            raise ParamError(f"porte inconnue : {name}")
        if len(qs) != need:
            raise ParamError(f"{name} attend {need} qubit(s) : {line!r}")
        g: dict[str, Any] = {"name": name, "params": [ang] if ang is not None else []}
        if need == 1 or name == "SWAP":
            g["targets"], g["controls"] = qs, []
        else:
            g["targets"], g["controls"] = [qs[-1]], qs[:-1]
        gates.append(g)
    if len(gates) > 2000:
        raise ParamError("trop de portes (2000 max)")
    _ = n
    return gates


def G(name: str, targets: list[int], controls: list[int] | None = None, params: list[float] | None = None) -> dict[str, Any]:
    return {"name": name, "targets": targets, "controls": controls or [], "params": params or []}


def qft_gates(n: int) -> list[dict[str, Any]]:
    gates = []
    for j in range(n):
        gates.append(G("H", [j]))
        for k in range(j + 1, n):
            gates.append(G("CP", [j], [k], [math.pi / 2 ** (k - j)]))
    for j in range(n // 2):
        gates.append(G("SWAP", [j, n - 1 - j]))
    return gates


def mcz(qs: list[int]) -> dict[str, Any]:
    if len(qs) == 1:
        return G("Z", qs)
    if len(qs) == 2:
        return G("CZ", [qs[1]], [qs[0]])
    return G("CCZ", [qs[2]], qs[:2])


def grover_gates(n: int, target: int) -> tuple[list[dict[str, Any]], int]:
    N = 2**n
    k = int(math.floor(math.pi / 4 * math.sqrt(N)))
    qs = list(range(n))
    bits = [(target >> (n - 1 - q)) & 1 for q in qs]
    gates = [G("H", [q]) for q in qs]
    for _ in range(k):
        gates += [G("X", [q]) for q in qs if bits[q] == 0]
        gates.append(mcz(qs))
        gates += [G("X", [q]) for q in qs if bits[q] == 0]
        gates += [G("H", [q]) for q in qs] + [G("X", [q]) for q in qs]
        gates.append(mcz(qs))
        gates += [G("X", [q]) for q in qs] + [G("H", [q]) for q in qs]
    return gates, k


@register
class QuantumCircuit(Simulation):
    id = "quantum-circuit"
    domain = "quantum"
    title = t("Circuits et algorithmes quantiques", "Quantum circuits and algorithms")
    summary = t("Simulateur de vecteur d'état (≤ 10 qubits) : Bell, GHZ, téléportation, Deutsch–Jozsa, Grover, QFT, circuit libre.",
                "State-vector simulator (≤ 10 qubits): Bell, GHZ, teleportation, Deutsch–Jozsa, Grover, QFT, custom circuit.")
    equations = [
        r"|\psi_{\text{out}}\rangle = U_K\cdots U_2U_1|0\rangle^{\otimes n},\qquad P(x) = |\langle x|\psi_{\text{out}}\rangle|^2",
        r"\text{Grover : } P_{\text{succès}} = \sin^2\!\big((2k+1)\theta\big),\ \sin\theta = 1/\sqrt N,\ k=\lfloor\tfrac{\pi}{4}\sqrt N\rfloor",
        r"\mathrm{QFT}|j\rangle = \frac{1}{\sqrt N}\sum_{k=0}^{N-1}e^{2\pi i jk/N}|k\rangle",
    ]
    assumptions = [
        t("Portes parfaites, aucun bruit ; mesure projective finale de tous les qubits.", "Perfect gates, no noise; final projective measurement of all qubits."),
        t("Téléportation : mesures différées (principe de mesure différée) remplacées par CNOT/CZ contrôlés.",
          "Teleportation: deferred measurement principle (classically controlled gates replaced by CNOT/CZ)."),
        t("Qubit 0 = bit de poids fort de l'étiquette |q0 q1 …⟩.", "Qubit 0 = most significant bit of the label |q0 q1 …⟩."),
    ]
    explanation = t(
        "Le vecteur d'état ($2^n$ amplitudes complexes) est mis à jour porte par porte par contraction tensorielle. "
        "Les probabilités exactes sont comparées à un histogramme de $N$ tirages (graine fixée, erreur binomiale). "
        "Chaque préréglage a son contrôle : probabilité de succès de Grover, sortie de la QFT comparée à la FFT de NumPy, "
        "fidélité de la téléportation, réponse déterministe de Deutsch–Jozsa.\n\n"
        "Syntaxe libre : `H 0; CNOT 0 1; RZ pi/2 1; CCX 0 1 2; SWAP 0 2` (contrôles avant la cible).",
        "The state vector ($2^n$ complex amplitudes) is updated gate by gate by tensor contraction. Exact probabilities "
        "are compared with a histogram of $N$ shots (fixed seed, binomial error). Each preset has its own check: Grover "
        "success probability, QFT output vs NumPy's FFT, teleportation fidelity, deterministic Deutsch–Jozsa answer.\n\n"
        "Custom syntax: `H 0; CNOT 0 1; RZ pi/2 1; CCX 0 1 2; SWAP 0 2` (controls before target).")
    params = [
        Param("preset", t("Circuit", "Circuit"), "bell", kind="choice",
              choices=["bell", "ghz", "teleportation", "deutsch_jozsa", "grover", "qft", "custom"]),
        Param("n_qubits", t("Nombre de qubits", "Number of qubits"), 3, kind="int", min=1, max=MAX_QUBITS,
              help=t("GHZ, QFT, circuit libre ; Grover : 2 ou 3", "GHZ, QFT, custom; Grover: 2 or 3")),
        Param("target", t("État marqué (Grover) / entrée (QFT)", "Marked state (Grover) / input (QFT)"), 5, kind="int", min=0, max=1023),
        Param("oracle", t("Oracle Deutsch–Jozsa", "Deutsch–Jozsa oracle"), "balanced", kind="choice", choices=["balanced", "constant"]),
        Param("theta", t("θ de l'état téléporté", "θ of teleported state"), 1.0, unit="rad", min=0.0, max=math.pi, step=0.01),
        Param("phi", t("φ de l'état téléporté", "φ of teleported state"), 0.5, unit="rad", min=-math.pi, max=math.pi, step=0.01),
        Param("custom", t("Circuit libre", "Custom circuit"), "H 0; CNOT 0 1; RY pi/3 2; CCX 0 1 2", kind="str"),
        Param("shots", t("Nombre de tirages", "Shots"), 2000, kind="int", min=1, max=1_000_000),
    ]
    references = ["M. A. Nielsen, I. L. Chuang, Quantum Computation and Quantum Information (CUP, 2000)",
                  "L. K. Grover, Phys. Rev. Lett. 79, 325 (1997)",
                  "D. Deutsch, R. Jozsa, Proc. R. Soc. Lond. A 439, 553 (1992)",
                  "C. H. Bennett et al., Phys. Rev. Lett. 70, 1895 (1993)"]
    stochastic = True
    tags = ["circuits", "algorithms", "statevector"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        pre, n = p["preset"], p["n_qubits"]
        state0 = None
        if pre == "bell":
            n = 2
            gates = [G("H", [0]), G("CNOT", [1], [0])]
        elif pre == "ghz":
            n = max(n, 2)
            gates = [G("H", [0])] + [G("CNOT", [q + 1], [q]) for q in range(n - 1)]
        elif pre == "teleportation":
            n = 3
            th, ph = p["theta"], p["phi"]
            gates = [G("RY", [0], params=[th]), G("RZ", [0], params=[ph]),
                     G("H", [1]), G("CNOT", [2], [1]),            # paire de Bell 1–2
                     G("CNOT", [1], [0]), G("H", [0]),            # mesure de Bell (différée)
                     G("CNOT", [2], [1]), G("CZ", [2], [0])]      # corrections contrôlées
        elif pre == "deutsch_jozsa":
            n = 4  # 3 qubits d'entrée + 1 ancilla
            gates = [G("X", [3])] + [G("H", [q]) for q in range(4)]
            if p["oracle"] == "balanced":
                gates += [G("CNOT", [3], [q]) for q in range(3)]   # f(x) = x0⊕x1⊕x2
            else:
                gates += [G("X", [3])]                             # f(x) = 1
            gates += [G("H", [q]) for q in range(3)]
        elif pre == "grover":
            n = min(max(n, 2), 3)
            if p["target"] >= 2**n:
                raise ParamError(f"état marqué {p['target']} ≥ 2^{n}")
            gates, kit = grover_gates(n, p["target"])
        elif pre == "qft":
            if p["target"] >= 2**n:
                raise ParamError(f"entrée {p['target']} ≥ 2^{n}")
            state0 = np.zeros(2**n, dtype=complex)
            state0[p["target"]] = 1
            gates = qft_gates(n)
        else:
            gates = parse_circuit(p["custom"], n)
            used = [q for g in gates for q in g["targets"] + g["controls"]]
            if used and max(used) >= n:
                raise ParamError(f"le circuit utilise le qubit {max(used)} mais n_qubits = {n}")
        psi = run_circuit(n, gates, state0)
        probs = np.abs(psi) ** 2
        res.check(t("Norme du vecteur d'état", "State-vector norm"), float(np.sum(probs)), 1.0, tol=1e-12, mode="abs")
        labels = [format(i, f"0{n}b") for i in range(2**n)]
        shots = p["shots"]
        counts = rng.multinomial(shots, probs / probs.sum())
        freq = counts / shots
        sig = np.sqrt(np.maximum(probs * (1 - probs), 1e-300) / shots)
        dev = np.abs(freq - probs)
        worst = float(np.max(dev / np.maximum(sig, 1e-12) * (sig > 1e-12)))
        res.scalar("max_dev_sigma", worst, "σ", t("Écart max tirages/exact", "Max shots/exact deviation"))
        # 5σ par issue + correction de Bonferroni approximative pour 2^n issues
        nsig = 5 + math.sqrt(2 * math.log(2**n))
        res.check(t("Histogramme vs probabilités exactes", "Histogram vs exact probabilities"), worst, 0.0, tol=nsig, mode="abs",
                  unit="σ", reference_label=f"≤ {nsig:.1f}σ")
        if pre == "bell":
            res.check(t("P(00) = P(11) = ½", "P(00) = P(11) = ½"), float(probs[0]), 0.5, tol=1e-12, mode="abs")
        elif pre == "ghz":
            res.check(t("P(0…0) + P(1…1) = 1", "P(0…0) + P(1…1) = 1"), float(probs[0] + probs[-1]), 1.0, tol=1e-12, mode="abs")
        elif pre == "teleportation":
            th, ph = p["theta"], p["phi"]
            # état préparé : RZ(φ) RY(θ)|0⟩
            target = gate_matrix("RZ", ph) @ gate_matrix("RY", th) @ np.array([1, 0], dtype=complex)
            rho = np.outer(psi, psi.conj()).reshape(2, 2, 2, 2, 2, 2)
            rho_q2 = np.einsum("abiabj->ij", rho)
            F = float(np.real(target.conj() @ rho_q2 @ target))
            res.scalar("fidelity", F, "", t("Fidélité de la téléportation", "Teleportation fidelity"))
            res.check(t("Fidélité ⟨ψ|ρ_q2|ψ⟩ = 1", "Fidelity ⟨ψ|ρ_q2|ψ⟩ = 1"), F, 1.0, tol=1e-12, mode="abs")
            res.field_("bloch", "bloch", t("État téléporté (qubit 2)", "Teleported state (qubit 2)"),
                       {"vectors": [bloch_vector(rho_q2), bloch_vector(np.outer(target, target.conj()))],
                        "labels": ["q2 (sortie / output)", "q0 (entrée / input)"]})
        elif pre == "deutsch_jozsa":
            P0 = float(sum(probs[i] for i in range(16) if (i >> 1) == 0))  # entrée |000⟩, ancilla quelconque
            ref = 1.0 if p["oracle"] == "constant" else 0.0
            res.scalar("P_input_000", P0, "", t("P(entrée = 000)", "P(input = 000)"))
            res.check(t("Deutsch–Jozsa : P(000) = 1 (constant) ou 0 (équilibré)", "Deutsch–Jozsa: P(000) = 1 (constant) or 0 (balanced)"),
                      P0, ref, tol=1e-12, mode="abs")
        elif pre == "grover":
            Nn = 2**n
            th = math.asin(1 / math.sqrt(Nn))
            Pth = math.sin((2 * kit + 1) * th) ** 2
            res.scalar("iterations", kit, "", t("Itérations de Grover", "Grover iterations"))
            res.scalar("P_success", float(probs[p["target"]]), "", t("Probabilité de succès", "Success probability"))
            res.check(t("Succès de Grover vs sin²((2k+1)θ)", "Grover success vs sin²((2k+1)θ)"), float(probs[p["target"]]), Pth,
                      tol=1e-12, mode="abs")
        elif pre == "qft":
            ref = np.fft.ifft(state0) * math.sqrt(2**n)
            res.check(t("QFT vs FFT NumPy", "QFT vs NumPy FFT"), float(np.max(np.abs(psi - ref))), 0.0, tol=1e-12, mode="abs")
        res.plot("probabilities", t("Probabilités de mesure", "Measurement probabilities"), "issue / outcome", "P",
                 [{"name": "exact", "x": labels, "y": probs.tolist(), "type": "bar"},
                  {"name": f"{shots} tirages / shots", "x": labels, "y": freq.tolist(), "type": "bar", "error_y": sig.tolist()}])
        nz = [i for i in range(2**n) if abs(psi[i]) > 1e-10][:64]
        res.table("amplitudes", t("Amplitudes non nulles", "Non-zero amplitudes"), ["|x⟩", "Re", "Im", "|a|²", "arg [rad]"],
                  [[labels[i], float(psi[i].real), float(psi[i].imag), float(probs[i]), float(np.angle(psi[i]))] for i in nz])
        res.field_("circuit", "circuit", t("Circuit", "Circuit"),
                   {"n_qubits": n, "gates": [{"name": g["name"], "targets": g["targets"], "controls": g["controls"],
                                              "params": g.get("params", [])} for g in gates]})
        res.scalar("n_gates", len(gates), "", t("Nombre de portes", "Number of gates"))
        res.error(t("Erreur d'arrondi sur la norme", "Round-off error on norm"), abs(float(np.sum(probs)) - 1),
                  t("|Σ|a|² − 1|", "|Σ|a|² − 1|"))
