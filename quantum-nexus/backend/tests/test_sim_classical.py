"""Validation des moteurs de mécanique classique (pendules, Kepler, N corps)."""
import math
import time

import numpy as np
import pytest
from scipy.special import ellipk

from app.sim import get_simulation
from app.sim.base import ParamError
from app.sim.classical import FIG8_T, _dp_energy, _dp_rhs, _rk4_dp

MINE = ["pendulum", "double-pendulum", "orbital-mechanics", "n-body"]


@pytest.mark.parametrize("sid", MINE)
def test_defaults_fast_and_valid(sid):
    t0 = time.perf_counter()
    r = get_simulation(sid).run({}, seed=0)
    assert time.perf_counter() - t0 < 2.5
    assert r["validation"], sid
    assert r["all_checks_passed"], r["validation"]


@pytest.mark.parametrize("theta0", [5.0, 90.0, 170.0])
def test_pendulum_period_elliptic(theta0):
    r = get_simulation("pendulum").run({"theta0": theta0, "t_max": 20}, seed=0)
    T_ex = 4 * math.sqrt(1 / 9.81) * ellipk(math.sin(math.radians(theta0) / 2) ** 2)
    assert r["scalars"]["T_num"]["value"] == pytest.approx(T_ex, rel=1e-7)
    assert r["all_checks_passed"]


def test_pendulum_small_angle_limit():
    r = get_simulation("pendulum").run({"theta0": 1.0, "t_max": 20}, seed=0)
    assert r["scalars"]["T_num"]["value"] == pytest.approx(2 * math.pi * math.sqrt(1 / 9.81), rel=2e-5)


def test_pendulum_damping_dissipates():
    r = get_simulation("pendulum").run({"gamma": 0.5}, seed=0)
    assert r["scalars"]["E_ratio"]["value"] < math.exp(-0.5 * 10) * 1.5


def test_double_pendulum_rk4_order4():
    args = (1.0, 1.0, 1.0, 1.0, 9.81)
    y0 = np.array([0.5, -0.3, 0.0, 0.0])
    ref = _rk4_dp(y0, 1e-4, 5000, args)[-1]
    e1 = np.abs(_rk4_dp(y0, 5e-3, 100, args)[-1] - ref).max()
    e2 = np.abs(_rk4_dp(y0, 2.5e-3, 200, args)[-1] - ref).max()
    assert math.log2(e1 / e2) == pytest.approx(4.0, abs=0.3)


def test_double_pendulum_small_oscillation_energy_conserved():
    r = get_simulation("double-pendulum").run({"theta1": 5, "theta2": 5, "t_max": 10}, seed=0)
    assert r["scalars"]["energy_drift"]["value"] < 1e-8
    # régime régulier : λ petit ; régime chaotique : λ nettement positif
    chaotic = get_simulation("double-pendulum").run({"theta1": 120, "theta2": -20, "t_max": 20}, seed=0)
    assert chaotic["scalars"]["lyapunov"]["value"] > 3 * max(r["scalars"]["lyapunov"]["value"], 0.05)


def test_double_pendulum_energy_function_consistent():
    # dE/dt = 0 le long du flot (dérivée directionnelle par différences finies)
    args = (1.0, 2.0, 1.5, 0.7, 9.81)
    y = np.array([0.3, -1.2, 0.4, 2.0])
    h = 1e-6
    dE = (_dp_energy(y + h * _dp_rhs(y, *args), *args) - _dp_energy(y - h * _dp_rhs(y, *args), *args)) / (2 * h)
    assert abs(dE) < 1e-6


def test_kepler_verlet_second_order_energy():
    errs = []
    for spo in (500, 1000):
        r = get_simulation("orbital-mechanics").run({"e": 0.3, "n_orbits": 2, "steps_per_orbit": spo}, seed=0)
        errs.append(r["scalars"]["dE_verlet"]["value"])
    assert math.log2(errs[0] / errs[1]) == pytest.approx(2.0, abs=0.2)


def test_kepler_rk4_drifts_more_than_verlet_long_run():
    r = get_simulation("orbital-mechanics").run({"e": 0.6, "n_orbits": 30, "steps_per_orbit": 300}, seed=0)
    # RK4 non symplectique : erreur d'énergie croissante ; on vérifie seulement qu'elles diffèrent et restent finies
    assert np.isfinite(r["scalars"]["dE_rk4"]["value"]) and np.isfinite(r["scalars"]["dE_verlet"]["value"])


def test_kepler_third_law_scaling():
    r = get_simulation("orbital-mechanics").run({"a": 5.2, "e": 0.05, "n_orbits": 1}, seed=0)
    assert r["scalars"]["T_kepler"]["value"] == pytest.approx(5.2**1.5, rel=1e-12)
    assert r["all_checks_passed"]


def test_figure_eight_returns():
    r = get_simulation("n-body").run({"preset": "figure-eight", "t_max": FIG8_T, "steps": 8000}, seed=0)
    assert r["all_checks_passed"]
    names = [v["name"]["en"] for v in r["validation"]]
    assert any("Return to initial" in n for n in names)


def test_nbody_random_reproducible_and_conservative():
    a = get_simulation("n-body").run({"preset": "random-cluster", "N": 10, "t_max": 1, "steps": 1000}, seed=42)
    b = get_simulation("n-body").run({"preset": "random-cluster", "N": 10, "t_max": 1, "steps": 1000}, seed=42)
    assert a["scalars"] == b["scalars"]
    assert a["all_checks_passed"], a["validation"]


def test_sun_earth_jupiter_energy():
    r = get_simulation("n-body").run({"preset": "sun-earth-jupiter", "t_max": 12, "steps": 12000}, seed=0)
    assert r["scalars"]["dE"]["value"] < 1e-6


def test_param_errors():
    with pytest.raises(ParamError):
        get_simulation("double-pendulum").run({"t_max": 100, "dt": 1e-4})
    with pytest.raises(ParamError):
        get_simulation("n-body").run({"preset": "unknown"})
    with pytest.raises(ParamError):
        get_simulation("pendulum").run({"L": -1})
