"""Validation : ondes, chaleur, diffraction, électrostatique, magnétostatique."""
import math
import time

import numpy as np
import pytest

from app.sim import get_simulation
from app.sim.base import ParamError
from app.sim.waves import (EPS0, MU0, biot_savart, field_point_charges, fibonacci_sphere, fraunhofer_intensity,
                           loop_axis_field, parse_charges)

MINE = ["wave-equation", "heat-equation", "interference-diffraction", "electrostatics", "magnetostatics"]


@pytest.mark.parametrize("sid", MINE)
def test_defaults_fast_and_valid(sid):
    t0 = time.perf_counter()
    r = get_simulation(sid).run({}, seed=0)
    assert time.perf_counter() - t0 < 2.5
    assert r["validation"] and r["all_checks_passed"], r["validation"]


@pytest.mark.parametrize("init", ["gaussian", "mode", "pluck"])
def test_wave_dalembert(init):
    r = get_simulation("wave-equation").run({"init": init}, seed=0)
    assert r["all_checks_passed"], r["validation"]


def test_wave_courant_one_is_exact():
    r = get_simulation("wave-equation").run({"courant": 1.0, "init": "mode"}, seed=0)
    assert r["scalars"]["max_error"]["value"] < 1e-12


def test_wave_cfl_violation_detected():
    r = get_simulation("wave-equation").run({"courant": 1.1, "t_max": 5}, seed=0)
    assert r["all_checks_passed"] is False


def test_wave_second_order_smooth():
    r = get_simulation("wave-equation").run({"init": "gaussian", "courant": 0.5, "nx": 400}, seed=0)
    assert r["scalars"]["order"]["value"] >= 1.9


@pytest.mark.parametrize("init", ["sine", "gaussian", "step"])
def test_heat_cn_vs_fourier(init):
    r = get_simulation("heat-equation").run({"init": init, "method": "cn", "r": 1.0}, seed=0)
    assert r["all_checks_passed"], r["validation"]


def test_heat_orders():
    cn = get_simulation("heat-equation").run({"init": "sine", "method": "cn", "r": 1.0}, seed=0)
    assert cn["scalars"]["order"]["value"] == pytest.approx(2.0, abs=0.15)
    ft = get_simulation("heat-equation").run({"init": "sine", "method": "ftcs", "r": 0.4}, seed=0)
    assert ft["scalars"]["order"]["value"] == pytest.approx(2.0, abs=0.15)


def test_heat_ftcs_unstable_above_half():
    r = get_simulation("heat-equation").run({"init": "step", "method": "ftcs", "r": 0.6, "t_max": 2}, seed=0)
    assert r["scalars"]["err_ftcs"]["value"] is None or r["scalars"]["err_ftcs"]["value"] > 1.0


def test_heat_2d_mass_and_variance():
    r = get_simulation("heat-equation").run({"dimension": "2d", "t_max": 0.5}, seed=0)
    assert r["all_checks_passed"] and len(r["validation"]) == 2


def test_fraunhofer_limits():
    s = np.array([0.0])
    assert fraunhofer_intensity(s, 500e-9, 1e-5, 5e-5, 1)[0] == pytest.approx(1.0)
    assert fraunhofer_intensity(s, 500e-9, 1e-5, 5e-5, 4)[0] == pytest.approx(1.0)
    # premier zéro de la fente simple : sin θ = λ/a
    assert fraunhofer_intensity(np.array([500e-9 / 1e-5]), 500e-9, 1e-5, 5e-5, 1)[0] < 1e-25
    # maximum principal d'ordre 1 du réseau : sin θ = λ/d ; intensité = enveloppe
    s1 = np.array([500e-9 / 5e-5])
    assert fraunhofer_intensity(s1, 500e-9, 1e-5, 5e-5, 6)[0] == pytest.approx(np.sinc(1e-5 / 5e-5) ** 2, rel=1e-6)


@pytest.mark.parametrize("ap", ["single", "double", "grating", "circular"])
def test_diffraction_fft_vs_analytic(ap):
    kw = {"aperture": ap}
    if ap == "circular":
        kw.update(a=200.0, screen=10.0)
    r = get_simulation("interference-diffraction").run(kw, seed=0)
    assert r["all_checks_passed"], r["validation"]


def test_gauss_law_fibonacci():
    C = np.array([[2e-9, 0.01, 0.0, 0.0], [-1e-9, -0.02, 0.01, 0.0]])
    u = fibonacci_sphere(20000)
    R = 0.2
    E, _ = field_point_charges(R * u, C)
    flux = np.sum(np.sum(E * u, axis=1)) * 4 * math.pi * R**2 / len(u)
    assert flux == pytest.approx(1e-9 / EPS0, rel=1e-4)


def test_parse_charges_safe():
    assert parse_charges("1, 0, 0, 0; -2, 1, 1, 1") == [(1.0, 0.0, 0.0, 0.0), (-2.0, 1.0, 1.0, 1.0)]
    for bad in ["__import__('os')", "1,2,3", "a,b,c,d", "1e9,0,0,0", ""]:
        with pytest.raises(ParamError):
            parse_charges(bad)


@pytest.mark.parametrize("preset", ["dipole", "quadrupole", "single"])
def test_electrostatics_presets(preset):
    assert get_simulation("electrostatics").run({"preset": preset}, seed=0)["all_checks_passed"]


def test_capacitor_center_field():
    r = get_simulation("electrostatics").run({"mode": "capacitor"}, seed=0)
    assert r["all_checks_passed"]
    assert r["scalars"]["E_center"]["value"] == pytest.approx(100 / 0.02, rel=0.02)


def test_biot_savart_loop_center():
    R, I = 0.05, 2.0
    phi = np.linspace(0, 2 * math.pi, 1025)
    w = np.stack([R * np.cos(phi), R * np.sin(phi), 0 * phi], axis=1)
    B = biot_savart(np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 0.03]]), [w], I)
    assert B[0, 2] == pytest.approx(MU0 * I / (2 * R), rel=1e-5)
    assert B[1, 2] == pytest.approx(float(loop_axis_field(np.array([0.03]), R, I)[0]), rel=1e-5)


def test_biot_savart_convergence_order():
    R = 0.05
    errs = []
    for n in (32, 64):
        phi = np.linspace(0, 2 * math.pi, n + 1)
        w = np.stack([R * np.cos(phi), R * np.sin(phi), 0 * phi], axis=1)
        errs.append(abs(biot_savart(np.array([[0.0, 0.0, 0.02]]), [w], 1.0)[0, 2] - loop_axis_field(np.array([0.02]), R, 1.0)[0]))
    assert math.log2(errs[0] / errs[1]) == pytest.approx(2.0, abs=0.2)


@pytest.mark.parametrize("cfg", ["loop", "solenoid", "helmholtz"])
def test_magnetostatics_configs(cfg):
    assert get_simulation("magnetostatics").run({"config": cfg}, seed=0)["all_checks_passed"]


def test_long_solenoid_tends_to_mu0_n_i():
    r = get_simulation("magnetostatics").run({"config": "solenoid", "turns": 200, "length": 100.0, "R": 2.0, "segments": 64}, seed=0)
    assert r["scalars"]["B_center"]["value"] == pytest.approx(r["scalars"]["B_infinite"]["value"], rel=1e-3)
