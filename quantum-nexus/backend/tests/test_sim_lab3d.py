"""Validation : orbitales de l'hydrogène, réseaux cristallins, Ising 3D."""
import itertools
import math
import time

import numpy as np
import pytest

from app.sim import get_simulation
from app.sim.base import ParamError
from app.sim.lab3d import A0, LATTICES, ising3d_metropolis, periodic_neighbours, radial_R, real_ylm, xrd_peaks

IDS = ["hydrogen-orbital", "crystal-lattice", "spin-configuration-3d"]


@pytest.mark.parametrize("sid", IDS)
def test_defaults_fast_and_valid(sid):
    t0 = time.perf_counter()
    r = get_simulation(sid).run({}, seed=0)
    assert time.perf_counter() - t0 < 2.0
    assert r["all_checks_passed"] in (True, None)
    assert any(f["kind"] == "points3d" for f in r["fields"])


def test_radial_1s_closed_form():
    r = np.linspace(0, 5, 50)
    assert np.allclose(radial_R(1, 0, r), 2 * A0**-1.5 * np.exp(-r / A0))
    # 2p : R = (1/(2√6)) a0^{-3/2} (r/a0) e^{-r/2a0}
    assert np.allclose(radial_R(2, 1, r), 1 / (2 * math.sqrt(6)) * A0**-1.5 * (r / A0) * np.exp(-r / (2 * A0)))


@pytest.mark.parametrize("n,l", [(n, l) for n in range(1, 7) for l in range(n)])
def test_radial_normalisation_all(n, l):
    r = np.linspace(0, 2 * n * (n + 8) * A0, 40001)
    assert np.trapezoid((radial_R(n, l, r) * r) ** 2, r) == pytest.approx(1, abs=1e-7)


def test_real_ylm_orthonormal():
    # quadrature de Gauss–Legendre en cos θ, uniforme (exacte) en φ
    xg, wg = np.polynomial.legendre.leggauss(40)
    phs = np.linspace(0, 2 * math.pi, 80, endpoint=False)
    th, ph = np.meshgrid(np.arccos(xg), phs, indexing="ij")
    w = np.outer(wg, np.full(len(phs), 2 * math.pi / len(phs)))
    ys = [(l, m, real_ylm(l, m, th, ph)) for l in range(3) for m in range(-l, l + 1)]
    for (l1, m1, a), (l2, m2, b) in itertools.product(ys, ys):
        val = float(np.sum(a * b * w))
        assert val == pytest.approx(1.0 if (l1, m1) == (l2, m2) else 0.0, abs=1e-12)


@pytest.mark.parametrize("n,l,m", [(1, 0, 0), (2, 1, -1), (3, 2, 2), (4, 3, 0), (6, 5, 5)])
def test_orbital_checks(n, l, m):
    r = get_simulation("hydrogen-orbital").run({"n": n, "l": l, "m": m, "n_points": 3000}, seed=4)
    assert r["all_checks_passed"], r["validation"]


def test_orbital_invalid_quantum_numbers():
    with pytest.raises(ParamError):
        get_simulation("hydrogen-orbital").run({"n": 2, "l": 2, "m": 0})
    with pytest.raises(ParamError):
        get_simulation("hydrogen-orbital").run({"n": 3, "l": 1, "m": 2})


def test_orbital_reproducible():
    a = get_simulation("hydrogen-orbital").run({"n_points": 500}, seed=9)
    b = get_simulation("hydrogen-orbital").run({"n_points": 500}, seed=9)
    assert a["fields"][0]["data"]["points"] == b["fields"][0]["data"]["points"]


@pytest.mark.parametrize("kind", list(LATTICES))
def test_lattice_geometry(kind):
    a = 4.0
    d, z = periodic_neighbours(kind, a)
    assert d == pytest.approx(LATTICES[kind]["nn"] * a, rel=1e-12)
    assert z == LATTICES[kind]["z"]
    r = get_simulation("crystal-lattice").run({"lattice": kind}, seed=0)
    assert r["all_checks_passed"]


def test_xrd_selection_rules_and_copper():
    fcc = [row[0] for row in xrd_peaks("fcc", 3.6149)]
    assert fcc[:4] == ["111", "200", "220", "311"]
    bcc = [row[0] for row in xrd_peaks("bcc", 2.8665)]
    assert bcc[:3] == ["110", "200", "211"]
    dia = [row[0] for row in xrd_peaks("diamond", 5.431)]
    assert "200" not in dia and "222" not in dia and dia[:3] == ["111", "220", "311"]
    # Cu(111) à 2θ ≈ 43.3° (Cu Kα)
    assert xrd_peaks("fcc", 3.6149)[0][2] == pytest.approx(43.3, abs=0.1)
    # Si(111) à 2θ ≈ 28.44°
    assert xrd_peaks("diamond", 5.431)[0][2] == pytest.approx(28.44, abs=0.05)


def test_ising3d_exact_enumeration_L2():
    # L=2 périodique : 8 spins, 256 états, énumération exacte
    T, J = 4.0, 1.0
    confs = np.array(list(itertools.product((-1, 1), repeat=8))).reshape(-1, 2, 2, 2)
    E = -J * sum(np.sum(confs * np.roll(confs, 1, ax), axis=(1, 2, 3)) for ax in (1, 2, 3))
    w = np.exp(-(E - E.min()) / T)
    e_ex = float((E * w).sum() / w.sum() / 8)
    r = ising3d_metropolis(2, T, J, 500, 40000, np.random.default_rng(2))
    assert r["e"] == pytest.approx(e_ex, abs=5 * r["e_err"] + 2e-3)


@pytest.mark.parametrize("T", [1.5, 2.5, 15.0])
def test_ising3d_limits(T):
    r = get_simulation("spin-configuration-3d").run({"T": T, "L": 8}, seed=1)
    assert r["validation"] and r["all_checks_passed"], r["validation"]


def test_ising3d_params():
    with pytest.raises(ParamError):
        get_simulation("spin-configuration-3d").run({"L": 18})
