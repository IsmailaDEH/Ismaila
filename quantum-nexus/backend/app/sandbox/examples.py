"""Bibliothèque d'exemples scientifiques reproductibles (exécutés par les tests dans le bac à sable)."""
from __future__ import annotations

from app.core.i18n import t

EXAMPLES: list[dict] = [
    {
        "id": "ising-metropolis", "category": "statistical", "keywords": ["ising", "metropolis", "monte carlo", "spin"],
        "title": t("Ising 2D par Metropolis (damier)", "2D Ising with Metropolis (checkerboard)"),
        "code": '''"""Modèle d'Ising 2D : aimantation en fonction de la température (k_B = J = 1)."""
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(42)          # graine reproductible
L = 24
ii, jj = np.indices((L, L))
masks = [(ii + jj) % 2 == c for c in (0, 1)]

def sweep(s, beta):
    for m in masks:
        nb = np.roll(s, 1, 0) + np.roll(s, -1, 0) + np.roll(s, 1, 1) + np.roll(s, -1, 1)
        dE = 2 * s * nb
        flip = m & (rng.random(s.shape) < np.exp(-beta * dE))
        s[flip] *= -1

Ts = np.linspace(1.5, 3.2, 12)
mags = []
s = np.ones((L, L), dtype=int)
for T in Ts:
    for _ in range(300):
        sweep(s, 1 / T)
    m = []
    for _ in range(600):
        sweep(s, 1 / T)
        m.append(abs(s.mean()))
    mags.append(np.mean(m))
    print(f"T = {T:.2f}   <|m|> = {mags[-1]:.3f}")

Tc = 2 / np.log(1 + np.sqrt(2))
plt.plot(Ts, mags, "o-", label=f"MC, L={L}")
plt.axvline(Tc, ls="--", c="gray", label="T_c (Onsager)")
plt.xlabel("T [J/k_B]"); plt.ylabel("<|m|>"); plt.legend(); plt.title("Ising 2D")
plt.show()
'''},
    {
        "id": "schrodinger-fd", "category": "quantum", "keywords": ["schrodinger", "schrödinger", "eigen", "puits", "well", "oscillateur"],
        "title": t("Schrödinger 1D par différences finies", "1D Schrödinger by finite differences"),
        "code": '''"""États propres de l'oscillateur harmonique (ħ = m = ω = 1) : E_n = n + 1/2."""
import numpy as np
from scipy.linalg import eigh_tridiagonal
import matplotlib.pyplot as plt

N, L = 1500, 16.0
x = np.linspace(-L / 2, L / 2, N)
dx = x[1] - x[0]
V = 0.5 * x**2
d = 1 / dx**2 + V
e = -0.5 / dx**2 * np.ones(N - 1)
E, psi = eigh_tridiagonal(d, e, select="i", select_range=(0, 5))
for n, En in enumerate(E):
    print(f"E_{n} = {En:.6f}   exact = {n + 0.5:.6f}   écart = {abs(En - n - 0.5):.2e}")

plt.plot(x, V, "k", lw=2)
for n in range(6):
    plt.plot(x, E[n] + 0.6 * psi[:, n] / np.abs(psi[:, n]).max())
plt.ylim(0, 6.5); plt.xlim(-6, 6); plt.xlabel("x"); plt.ylabel("E")
plt.title("Oscillateur harmonique quantique")
plt.show()
'''},
    {
        "id": "fft-signal", "category": "engineering", "keywords": ["fft", "fourier", "signal", "spectre", "spectrum"],
        "title": t("Transformée de Fourier d'un signal bruité", "Fourier transform of a noisy signal"),
        "code": '''import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(0)
fs, T = 1000.0, 2.0                       # Hz, s
t = np.arange(0, T, 1 / fs)
x = np.sin(2 * np.pi * 50 * t) + 0.5 * np.sin(2 * np.pi * 120 * t) + 0.8 * rng.standard_normal(t.size)
X = np.fft.rfft(x * np.hanning(t.size))
f = np.fft.rfftfreq(t.size, 1 / fs)
# Théorème de Parseval (sans fenêtre)
Xr = np.fft.fft(x)
print("Parseval :", np.sum(x**2), "≈", np.sum(np.abs(Xr)**2) / x.size)
peaks = f[np.argsort(np.abs(X))[-2:]]
print("Pics détectés (Hz) :", np.sort(peaks))
plt.semilogy(f, np.abs(X)); plt.xlabel("f [Hz]"); plt.ylabel("|X(f)|"); plt.title("Spectre (fenêtre de Hann)")
plt.show()
'''},
    {
        "id": "ode-pendulum", "category": "classical", "keywords": ["ode", "pendule", "pendulum", "edo", "solve_ivp"],
        "title": t("Pendule non linéaire (solve_ivp) et période exacte", "Nonlinear pendulum (solve_ivp) and exact period"),
        "code": '''import numpy as np
from scipy.integrate import solve_ivp
from scipy.special import ellipk
import matplotlib.pyplot as plt

g, L, th0 = 9.81, 1.0, np.radians(120)
f = lambda t, y: [y[1], -g / L * np.sin(y[0])]
ev = lambda t, y: y[1]; ev.direction = 1
sol = solve_ivp(f, (0, 20), [th0, 0], rtol=1e-11, atol=1e-12, events=ev, dense_output=True)
T_num = np.diff(sol.t_events[0]).mean()
T_exact = 4 * np.sqrt(L / g) * ellipk(np.sin(th0 / 2) ** 2)
print(f"Période numérique {T_num:.8f} s ; exacte {T_exact:.8f} s ; écart relatif {abs(T_num/T_exact-1):.1e}")
t = np.linspace(0, 10, 1000)
plt.plot(t, np.degrees(sol.sol(t)[0])); plt.xlabel("t [s]"); plt.ylabel("θ [°]"); plt.title("Pendule simple")
plt.show()
'''},
    {
        "id": "bell-chsh", "category": "quantum", "keywords": ["bell", "chsh", "intrication", "entanglement", "qubit"],
        "title": t("État de Bell et violation de CHSH", "Bell state and CHSH violation"),
        "code": '''import numpy as np

X = np.array([[0, 1], [1, 0]]); Z = np.diag([1, -1])
phi = np.array([1, 0, 0, 1]) / np.sqrt(2)          # |Φ+>
rho = np.outer(phi, phi.conj())
def E(A, B): return np.real(np.trace(rho @ np.kron(A, B)))
A0, A1 = Z, X
B0, B1 = (Z + X) / np.sqrt(2), (Z - X) / np.sqrt(2)
S = E(A0, B0) + E(A0, B1) + E(A1, B0) - E(A1, B1)
print(f"S = {S:.6f}   (borne classique 2, borne de Tsirelson 2√2 = {2*np.sqrt(2):.6f})")
# Entropie d'intrication
rhoA = rho.reshape(2, 2, 2, 2).trace(axis1=1, axis2=3)
w = np.linalg.eigvalsh(rhoA)
print("Entropie de von Neumann de ρ_A :", -np.sum(w * np.log2(w)), "bit")
'''},
    {
        "id": "heat-cn", "category": "classical", "keywords": ["chaleur", "heat", "diffusion", "crank", "pde", "edp"],
        "title": t("Équation de la chaleur (Crank–Nicolson)", "Heat equation (Crank–Nicolson)"),
        "code": '''import numpy as np
from scipy.linalg import solve_banded
import matplotlib.pyplot as plt

D, Lx, N, dt, steps = 1.0, 1.0, 200, 1e-4, 1000
x = np.linspace(0, Lx, N + 2)[1:-1]; dx = x[1] - x[0]
u = np.sin(np.pi * x)                       # mode propre : u(x,t) = sin(πx) e^{-π² D t}
r = D * dt / dx**2
ab = np.zeros((3, N)); ab[0, 1:] = -r / 2; ab[1] = 1 + r; ab[2, :-1] = -r / 2
for _ in range(steps):
    rhs = (1 - r) * u + r / 2 * (np.r_[u[1:], 0] + np.r_[0, u[:-1]])
    u = solve_banded((1, 1), ab, rhs)
t = steps * dt
exact = np.sin(np.pi * x) * np.exp(-np.pi**2 * D * t)
print(f"t = {t} ; erreur max = {np.abs(u - exact).max():.2e}")
plt.plot(x, u, label="Crank–Nicolson"); plt.plot(x, exact, "--", label="exact"); plt.legend(); plt.show()
'''},
    {
        "id": "sympy-hydrogen", "category": "quantum", "keywords": ["sympy", "symbolique", "symbolic", "hydrogène", "hydrogen"],
        "title": t("Calcul symbolique : normalisation de l'hydrogène", "Symbolic: hydrogen normalisation"),
        "code": '''import sympy as sp
r, a = sp.symbols("r a", positive=True)
R10 = 2 / a**sp.Rational(3, 2) * sp.exp(-r / a)
print("∫|R10|² r² dr =", sp.simplify(sp.integrate(R10**2 * r**2, (r, 0, sp.oo))))
print("<r>_1s =", sp.simplify(sp.integrate(r * R10**2 * r**2, (r, 0, sp.oo))))
'''},
    {
        "id": "rlc-bode", "category": "engineering", "keywords": ["rlc", "bode", "circuit", "filtre", "filter"],
        "title": t("Circuit RLC : diagramme de Bode", "RLC circuit: Bode plot"),
        "code": '''import numpy as np
from scipy import signal
import matplotlib.pyplot as plt

R, L, C = 10.0, 1e-3, 1e-6                 # Ω, H, F
sys = signal.TransferFunction([1], [L * C, R * C, 1])   # tension aux bornes de C
w, mag, phase = signal.bode(sys, np.logspace(3, 6, 500))
w0 = 1 / np.sqrt(L * C); Q = np.sqrt(L / C) / R
print(f"f0 = {w0/2/np.pi:.1f} Hz, Q = {Q:.3f}, gain max = {mag.max():.2f} dB (théorie ≈ {20*np.log10(Q):.2f} dB)")
fig, (a1, a2) = plt.subplots(2, 1, sharex=True)
a1.semilogx(w / 2 / np.pi, mag); a1.set_ylabel("|H| [dB]")
a2.semilogx(w / 2 / np.pi, phase); a2.set_ylabel("φ [°]"); a2.set_xlabel("f [Hz]")
plt.show()
'''},
    {
        "id": "kepler-verlet", "category": "classical", "keywords": ["kepler", "orbite", "orbit", "verlet", "gravitation"],
        "title": t("Orbite de Kepler (Verlet) et conservation", "Kepler orbit (Verlet) and conservation"),
        "code": '''import numpy as np
import matplotlib.pyplot as plt

GM = 4 * np.pi**2                           # UA³/an² (Soleil)
r = np.array([1.0, 0.0]); v = np.array([0.0, 2 * np.pi * 0.8])
dt, n = 1e-3, 5000
acc = lambda r: -GM * r / np.linalg.norm(r)**3
E0 = 0.5 * v @ v - GM / np.linalg.norm(r)
traj = []
a = acc(r)
for _ in range(n):
    v_half = v + 0.5 * dt * a
    r = r + dt * v_half
    a = acc(r)
    v = v_half + 0.5 * dt * a
    traj.append(r.copy())
E1 = 0.5 * v @ v - GM / np.linalg.norm(r)
print(f"dérive relative d'énergie : {abs(E1/E0 - 1):.2e}")
traj = np.array(traj)
plt.plot(traj[:, 0], traj[:, 1]); plt.plot(0, 0, "y*", ms=15); plt.axis("equal"); plt.show()
'''},
    {
        "id": "data-fit", "category": "data", "keywords": ["ajustement", "fit", "curve_fit", "données", "data", "incertitude"],
        "title": t("Ajustement de données avec incertitudes", "Data fitting with uncertainties"),
        "code": '''"""Données SYNTHÉTIQUES (générées ici, graine fixée) : décroissance exponentielle + bruit."""
import numpy as np
from scipy.optimize import curve_fit
import matplotlib.pyplot as plt

rng = np.random.default_rng(1)
t = np.linspace(0, 10, 40)
sigma = 0.05
y = 2.0 * np.exp(-t / 3.0) + rng.normal(0, sigma, t.size)
f = lambda t, A, tau: A * np.exp(-t / tau)
p, cov = curve_fit(f, t, y, p0=(1, 1), sigma=np.full(t.size, sigma), absolute_sigma=True)
err = np.sqrt(np.diag(cov))
chi2 = np.sum(((y - f(t, *p)) / sigma) ** 2) / (t.size - 2)
print(f"A = {p[0]:.3f} ± {err[0]:.3f} ; tau = {p[1]:.3f} ± {err[1]:.3f} ; χ²/ddl = {chi2:.2f}")
plt.errorbar(t, y, sigma, fmt="o", ms=3); plt.plot(t, f(t, *p)); plt.show()
'''},
]


def list_examples() -> list[dict]:
    return EXAMPLES


def find_examples(query: str) -> list[dict]:
    q = query.lower()
    scored = []
    for ex in EXAMPLES:
        s = sum(2 for k in ex["keywords"] if k in q) + sum(1 for w in q.split() if len(w) > 3 and w in ex["code"].lower())
        if s:
            scored.append((s, ex))
    return [e for _, e in sorted(scored, key=lambda z: -z[0])]
