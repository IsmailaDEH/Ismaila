"""Validation : circuits, signal, PID, thermique, décroissance radioactive, diffusion neutronique."""
import math
import time

import numpy as np
import pytest

from app.sim import get_simulation
from app.sim.base import ParamError
from app.sim.engineering import bateman

MINE = ["rlc-circuit", "signal-fourier", "pid-control", "heat-transfer", "radioactive-decay", "neutron-diffusion"]


@pytest.mark.parametrize("sid", MINE)
def test_defaults_fast_and_valid(sid):
    t0 = time.perf_counter()
    r = get_simulation(sid).run({}, seed=0)
    assert time.perf_counter() - t0 < 2.5
    assert r["validation"] and r["all_checks_passed"], r["validation"]


@pytest.mark.parametrize("R", [50.0, 200.0, 1000.0])  # sous-amorti, critique (ζ=1), sur-amorti
def test_rlc_regimes(R):
    r = get_simulation("rlc-circuit").run({"R": R}, seed=0)
    assert r["all_checks_passed"], r["validation"]
    assert r["scalars"]["zeta"]["value"] == pytest.approx(R / 2 * math.sqrt(1e-6 / 1e-2))


@pytest.mark.parametrize("ck", ["RC", "RL"])
def test_first_order_circuits(ck):
    r = get_simulation("rlc-circuit").run({"circuit": ck}, seed=0)
    assert r["all_checks_passed"]
    assert r["scalars"]["tau"]["value"] == pytest.approx(0.1, rel=1e-12)  # 100 Ω·1 µF = 0.1 ms ; 10 mH/100 Ω


def test_rlc_sine_steady_state():
    r = get_simulation("rlc-circuit").run({"source": "sine", "t_max": 5.0, "f": 1591.55}, seed=0)
    assert r["all_checks_passed"], r["validation"]
    assert r["scalars"]["gain"]["value"] == pytest.approx(1.0, rel=1e-3)  # |H(jω₀)| = Q = 1 pour ζ = 0.5


def test_signal_aliasing_prediction():
    r = get_simulation("signal-fourier").run({"signal": "sines", "f1": 700.0, "A2": 0.0}, seed=0)
    assert r["scalars"]["f_peak"]["value"] == pytest.approx(300.0, abs=1.0)
    assert r["all_checks_passed"]


def test_signal_noise_reproducible():
    a = get_simulation("signal-fourier").run({"signal": "sines+noise"}, seed=3)
    b = get_simulation("signal-fourier").run({"signal": "sines+noise"}, seed=3)
    assert a["plots"][1]["traces"][0]["y"] == b["plots"][1]["traces"][0]["y"]


def test_pid_proportional_steady_state_error():
    # 1er ordre K=1, P seul Kp=4 : y∞ = KKp/(1+KKp) = 0.8
    r = get_simulation("pid-control").run({"plant": "first_order", "Kp": 4.0, "Ki": 0.0, "Kd": 0.0}, seed=0)
    assert r["scalars"]["y_final_theory"]["value"] == pytest.approx(0.8)
    assert r["all_checks_passed"]


def test_pid_integral_removes_error_and_margins_exist():
    r = get_simulation("pid-control").run({"t_max": 40}, seed=0)
    assert r["scalars"]["ss_error"]["value"] == pytest.approx(0.0, abs=1e-12)
    assert r["all_checks_passed"]
    assert 0 < r["scalars"]["phase_margin"]["value"] < 180


def test_pid_unstable_detected():
    r = get_simulation("pid-control").run({"Kp": 200.0, "Ki": 50.0, "Kd": 0.0, "delay": 1.0}, seed=0)
    assert r["scalars"]["stable"]["value"] == 0.0


def test_wall_series_resistances():
    r = get_simulation("heat-transfer").run({"e2": 0, "e3": 0, "e1": 20, "k1": 0.8, "h_in": 8, "h_out": 25}, seed=0)
    R = 1 / 8 + 0.2 / 0.8 + 1 / 25
    assert r["scalars"]["q"]["value"] == pytest.approx(25 / R)
    assert r["all_checks_passed"]


def test_cooling_biot():
    low = get_simulation("heat-transfer").run({"mode": "cooling"}, seed=0)
    assert low["scalars"]["Bi"]["value"] < 0.1 and low["all_checks_passed"]
    high = get_simulation("heat-transfer").run({"mode": "cooling", "k_solid": 1.0, "h_out": 200.0}, seed=0)
    assert high["scalars"]["Bi"]["value"] > 0.1
    assert high["scalars"]["max_dev"]["value"] > low["scalars"]["max_dev"]["value"]


def test_bateman_conservation_and_secular_limits():
    lam = np.array([0.1, 1.0, 0.3])
    tt = np.linspace(0, 50, 200)
    B = bateman(tt, lam, 1.0)
    assert np.all(B.sum(axis=0) <= 1 + 1e-12)
    np.testing.assert_allclose(B[0], np.exp(-0.1 * tt), rtol=1e-12)
    # équilibre transitoire : N2/N1 → λ1/(λ2-λ1)
    assert B[1, -1] / B[0, -1] == pytest.approx(0.1 / 0.9, rel=1e-6)


@pytest.mark.parametrize("preset", ["C-14", "I-131", "Co-60"])
def test_decay_presets(preset):
    r = get_simulation("radioactive-decay").run({"preset": preset}, seed=1)
    assert r["all_checks_passed"], r["validation"]


def test_decay_fluctuations_scale_sqrt_n():
    small = get_simulation("radioactive-decay").run({"preset": "I-131", "N0": 100}, seed=0)["scalars"]["rel_fluct"]["value"]
    big = get_simulation("radioactive-decay").run({"preset": "I-131", "N0": 10000}, seed=0)["scalars"]["rel_fluct"]["value"]
    assert small / big == pytest.approx(10.0, rel=0.05)


def test_decay_equal_half_lives_rejected():
    with pytest.raises(ParamError):
        get_simulation("radioactive-decay").run({"T1": 2.0, "T2": 2.0, "n_species": 2})


def test_neutron_pedagogical_and_critical_size():
    sim = get_simulation("neutron-diffusion")
    assert sim.pedagogical
    r = sim.run({}, seed=0)
    assert any("Pedagogical" in n["en"] for n in r["notes"])
    ac = r["scalars"]["a_critical"]["value"]
    rc = sim.run({"a": ac, "N": 1000}, seed=0)
    assert rc["scalars"]["k_eff"]["value"] == pytest.approx(1.0, abs=1e-5)


def test_neutron_second_order():
    from app.sim.engineering import NeutronDiffusion
    k_an = 0.07 / (0.066 + 1.0 * (math.pi / (50 + 2 * 2.1312)) ** 2)
    e = [abs(NeutronDiffusion._solve(50, 1.0, 0.066, 0.07, N)[2] - k_an) for N in (50, 100)]
    assert math.log2(e[0] / e[1]) == pytest.approx(2.0, abs=0.15)
