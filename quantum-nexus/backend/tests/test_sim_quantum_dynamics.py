"""Validation : paquet d'ondes (Crank–Nicolson), oscillateur harmonique, effet tunnel."""
import math
import time

import numpy as np
import pytest

from app.sim import get_simulation
from app.sim.base import ParamError
from app.sim.quantum import HB2M
from app.sim.quantum_dynamics import (HBAR_EVFS, barrier_transmission, ho_eigenfunctions, step_transmission,
                                      transfer_matrix)

IDS = ["tdse-wavepacket", "harmonic-oscillator", "tunneling"]


def test_hbar_ev_fs():
    assert HBAR_EVFS == pytest.approx(0.6582119569, rel=1e-9)


@pytest.mark.parametrize("sid", IDS)
def test_defaults_pass_and_fast(sid):
    t0 = time.perf_counter()
    r = get_simulation(sid).run({}, seed=0)
    assert time.perf_counter() - t0 < 2.5
    assert r["validation"] and r["all_checks_passed"], r["validation"]


@pytest.mark.parametrize("pot", ["barrier", "step", "free", "harmonic"])
def test_wavepacket_all_potentials(pot):
    r = get_simulation("tdse-wavepacket").run({"potential": pot}, seed=0)
    assert r["all_checks_passed"], [v for v in r["validation"] if not v["passed"]]
    assert r["animation"]["kind"] == "lines" and len(r["animation"]["frames"]) <= 150
    for fr in r["animation"]["frames"]:
        assert all(len(tr["x"]) <= 800 for tr in fr["traces"])


def test_wavepacket_transmission_matches_packet_average():
    r = get_simulation("tdse-wavepacket").run({"E0": 0.45, "V0": 0.5, "a": 0.8, "sigma": 8.0}, seed=0)
    assert abs(r["scalars"]["T_sim"]["value"] - r["scalars"]["T_avg"]["value"]) < 0.01


def test_barrier_formula_limits():
    # T → 1 quand V0 → 0 ; T(E=V0) = 1/(1 + m V0 a²/2ħ²)
    assert barrier_transmission(0.3, 0.0, 1.0)[0] == 1.0
    V0, a = 0.5, 1.0
    assert barrier_transmission(V0, V0, a)[0] == pytest.approx(1 / (1 + V0 * a * a / (4 * HB2M)))
    # continuité autour de E = V0
    assert barrier_transmission(V0 * (1 - 1e-7), V0, a)[0] == pytest.approx(barrier_transmission(V0 * (1 + 1e-7), V0, a)[0], rel=1e-4)
    # barrière épaisse : T ≈ 16 E(V0−E)/V0² e^{−2κa}
    E = 0.1
    kap = math.sqrt((V0 - E) / HB2M)
    a = 5.0
    approx = 16 * E * (V0 - E) / V0**2 * math.exp(-2 * kap * a)
    assert barrier_transmission(E, V0, a)[0] == pytest.approx(approx, rel=1e-6)


def test_step_flux_conservation():
    E = np.linspace(0.6, 3, 20)
    T = step_transmission(E, 0.5)
    k, kp = np.sqrt(E / HB2M), np.sqrt((E - 0.5) / HB2M)
    R = ((k - kp) / (k + kp)) ** 2
    assert np.allclose(T + R, 1, atol=1e-12)


@pytest.mark.parametrize("E", [0.05, 0.2, 0.49, 0.7, 1.5])
def test_transfer_matrix_vs_closed_form(E):
    T, R = transfer_matrix(E, [-0.5, 0.5], [0, 0.5, 0])
    assert T == pytest.approx(barrier_transmission(E, 0.5, 1.0)[0], abs=1e-10)
    assert T + R == pytest.approx(1, abs=1e-10)


def test_double_barrier_resonance_unity():
    r = get_simulation("tunneling").run({"structure": "double", "V0": 0.3, "a": 1.0, "b": 5.0}, seed=0)
    assert r["all_checks_passed"]
    E1 = r["scalars"]["E_res1"]["value"]
    # la première résonance est sous le niveau du puits infini de largeur b
    assert 0 < E1 < math.pi**2 * HB2M / 25


def test_ho_eigenfunctions_orthonormal_and_energy():
    x0 = 1.3
    x = np.linspace(-15, 15, 6001)
    dx = x[1] - x[0]
    psi = ho_eigenfunctions(x, x0, 30)
    S = psi @ psi.T * dx
    assert np.max(np.abs(S - np.eye(31))) < 1e-9
    # ⟨x²⟩_n = x0² (n + ½)
    for n in (0, 5, 20):
        assert np.sum(x**2 * psi[n] ** 2) * dx == pytest.approx(x0**2 * (n + 0.5), rel=1e-8)


def test_coherent_state_checks_various_alpha():
    for a in (0.0, 1.0, 4.0):
        r = get_simulation("harmonic-oscillator").run({"alpha": a, "phase": 0.7}, seed=0)
        assert r["all_checks_passed"], r["validation"]


def test_param_errors():
    with pytest.raises(ParamError):
        get_simulation("tdse-wavepacket").run({"E0": 20.0, "N": 200})  # grille trop grossière
    with pytest.raises(ParamError):
        get_simulation("harmonic-oscillator").run({"alpha": 6.0, "n_max": 10})
    with pytest.raises(ParamError):
        get_simulation("tunneling").run({"structure": "triple"})
