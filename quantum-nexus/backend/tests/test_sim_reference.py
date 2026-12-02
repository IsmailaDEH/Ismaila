"""Validation scientifique des moteurs de référence (Ising, Schrödinger stationnaire)."""
import itertools
import math

import numpy as np
import pytest

from app.sim import REGISTRY, get_simulation
from app.sim.base import ParamError
from app.sim.quantum import HB2M, finite_well_exact
from app.sim.statistical import (TC_ONSAGER, ising1d_exact, onsager_energy, onsager_magnetization,
                                 run_metropolis_2d)


def test_constants():
    # ħ²/2mₑ = 0.0380998 eV·nm² (CODATA)
    assert HB2M == pytest.approx(0.0380998, rel=1e-5)
    assert TC_ONSAGER == pytest.approx(2.269185, rel=1e-6)


def test_onsager_limits():
    assert onsager_energy(0.5) == pytest.approx(-2.0, abs=1e-3)       # état fondamental e=-2J
    assert onsager_energy(TC_ONSAGER) == pytest.approx(-math.sqrt(2), rel=1e-3)  # e(Tc) = -√2 J
    assert onsager_magnetization(1.0) == pytest.approx(0.99927, rel=1e-4)
    assert onsager_magnetization(3.0) == 0.0


def exact_enumeration_2d(L, T, J=1.0):
    """Énumération exacte des 2^(L²) états (L=4 → 65 536 états), vectorisée."""
    N = L * L
    conf = np.array(list(itertools.product((-1, 1), repeat=N))).reshape(-1, L, L)
    E = -J * np.sum(conf * (np.roll(conf, 1, 1) + np.roll(conf, 1, 2)), axis=(1, 2))
    M = np.abs(conf.sum(axis=(1, 2)))
    w = np.exp(-(E - E.min()) / T)
    Z = w.sum()
    return float((E * w).sum() / Z / N), float((M * w).sum() / Z / N)


@pytest.mark.parametrize("T", [1.5, 2.5, 4.0])
def test_metropolis_matches_exact_enumeration(T):
    L = 4
    e_ex, m_ex = exact_enumeration_2d(L, T)
    r = run_metropolis_2d(L, T, 1.0, 0.0, 2000, 40000, np.random.default_rng(7))
    assert r["e"] == pytest.approx(e_ex, abs=5 * r["e_err"] + 2e-3)
    assert r["m"] == pytest.approx(m_ex, abs=5 * r["m_err"] + 2e-3)


def test_ising2d_reproducible_seed():
    sim = get_simulation("ising-2d")
    a = sim.run({"L": 8, "n_equil": 50, "n_meas": 100}, seed=123)
    b = sim.run({"L": 8, "n_equil": 50, "n_meas": 100}, seed=123)
    assert a["scalars"] == b["scalars"]


def test_ising2d_low_and_high_T_vs_onsager():
    sim = get_simulation("ising-2d")
    for T in (1.5, 3.5):
        r = sim.run({"L": 32, "T": T, "n_equil": 300, "n_meas": 1500}, seed=1)
        assert r["all_checks_passed"], r["validation"]


def test_ising2d_scan_peak_near_tc():
    r = get_simulation("ising-2d").run({"mode": "scan", "L": 16, "T_min": 1.8, "T_max": 2.8, "n_T": 11,
                                        "n_equil": 300, "n_meas": 1500}, seed=3)
    assert r["all_checks_passed"], r["validation"]


def test_ising1d_transfer_matrix_limits():
    # N→∞, h=0 : e = -J tanh(βJ)
    for T in (0.5, 1.0, 3.0):
        assert ising1d_exact(400, T, 1.0, 0.0)["e"] == pytest.approx(-math.tanh(1 / T), rel=1e-6)
    # m(h) = sinh(βh)/sqrt(sinh² + e^{-4βJ})
    T, h = 1.0, 0.3
    m_inf = math.sinh(h / T) / math.sqrt(math.sinh(h / T) ** 2 + math.exp(-4 / T))
    assert ising1d_exact(400, T, 1.0, h)["m"] == pytest.approx(m_inf, rel=1e-5)


def test_ising1d_mc_vs_exact():
    r = get_simulation("ising-1d").run({"N": 40, "T": 1.5, "h": 0.2, "n_meas": 4000}, seed=5)
    assert r["all_checks_passed"], r["validation"]


@pytest.mark.parametrize("pot", ["infinite_well", "harmonic", "finite_well"])
def test_schrodinger_against_exact(pot):
    params = {"potential": pot, "L": 20.0 if pot == "finite_well" else 10.0, "n_states": 4}
    r = get_simulation("schrodinger-1d").run(params, seed=0)
    assert r["all_checks_passed"], r["validation"]


def test_schrodinger_second_order_convergence():
    from app.sim.quantum import build_potential, solve_fd
    p = {"width": 1, "V0": 0, "hbar_omega": 0.1, "expr": ""}
    errs = []
    for N in (100, 200, 400):
        x = np.linspace(-5, 5, N + 2)[1:-1]
        E, _ = solve_fd(build_potential("infinite_well", x, p), x[1] - x[0], 1)
        errs.append(abs(E[0] - math.pi**2 * HB2M / 100))
    order = math.log(errs[0] / errs[1], 2), math.log(errs[1] / errs[2], 2)
    assert order[0] == pytest.approx(2.0, abs=0.05) and order[1] == pytest.approx(2.0, abs=0.05)


def test_finite_well_deep_limit():
    # Puits très profond → niveaux proches du puits infini de même largeur
    a, V0 = 1.0, 1e4
    E = finite_well_exact(V0, a, 2)
    inf = [n**2 * math.pi**2 * HB2M / a**2 for n in (1, 2)]
    for e, ei in zip(E, inf):
        assert e + V0 == pytest.approx(ei, rel=0.01)


def test_safe_expression_rejects_code():
    sim = get_simulation("schrodinger-1d")
    for bad in ["__import__('os').system('ls')", "x.__class__", "open('f')", "[1 for _ in range(9)]", "lambda: 1"]:
        with pytest.raises(ParamError):
            sim.run({"potential": "custom", "expr": bad})


def test_param_validation():
    sim = get_simulation("ising-2d")
    with pytest.raises(ParamError):
        sim.run({"L": 100000})
    with pytest.raises(ParamError):
        sim.run({"nope": 1})
    with pytest.raises(ParamError):
        sim.run({"T": float("nan")})


def test_every_simulation_declares_metadata_and_runs_with_defaults():
    for sid, cls in REGISTRY.items():
        meta = cls.meta()
        assert meta["equations"], sid
        assert meta["assumptions"], sid
        assert meta["title"]["fr"] and meta["title"]["en"], sid
        for prm in cls.params:
            assert prm.label["fr"] and prm.label["en"]
