"""Validation : Monte-Carlo cinétique et marches aléatoires."""
import time

import pytest

from app.sim import get_simulation
from app.sim.base import ParamError

MINE = ["kinetic-monte-carlo", "random-walk-diffusion"]


@pytest.mark.parametrize("sid", MINE)
def test_defaults_fast_and_valid(sid):
    t0 = time.perf_counter()
    r = get_simulation(sid).run({}, seed=0)
    assert time.perf_counter() - t0 < 2.5
    assert r["validation"] and r["all_checks_passed"], r["validation"]


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("T", [250.0, 400.0, 800.0])
def test_kmc_diffusion_coefficient(seed, T):
    r = get_simulation("kinetic-monte-carlo").run({"T": T, "walkers": 800, "hops": 400}, seed=seed)
    assert r["all_checks_passed"], r["validation"]


def test_kmc_arrhenius_ratio():
    a = get_simulation("kinetic-monte-carlo").run({"T": 300.0}, seed=0)["scalars"]["D_theory"]["value"]
    b = get_simulation("kinetic-monte-carlo").run({"T": 600.0}, seed=0)["scalars"]["D_theory"]["value"]
    import math
    assert b / a == pytest.approx(math.exp(0.5 / 8.617333262e-5 * (1 / 300 - 1 / 600)), rel=1e-12)


@pytest.mark.parametrize("seed", [1, 2])
def test_gillespie_mean_and_variance(seed):
    r = get_simulation("kinetic-monte-carlo").run({"mode": "gillespie-reaction", "N": 200, "runs": 400}, seed=seed)
    assert r["all_checks_passed"], r["validation"]


def test_kmc_reproducible():
    a = get_simulation("kinetic-monte-carlo").run({}, seed=9)
    b = get_simulation("kinetic-monte-carlo").run({}, seed=9)
    assert a["scalars"] == b["scalars"]


@pytest.mark.parametrize("d", [1, 2, 3])
def test_random_walk_dimensions(d):
    r = get_simulation("random-walk-diffusion").run({"dimension": d}, seed=d)
    assert r["all_checks_passed"], r["validation"]
    assert r["scalars"]["D_theory"]["value"] == pytest.approx(1.0 / (2 * d * 1e-3))


def test_limits():
    with pytest.raises(ParamError):
        get_simulation("random-walk-diffusion").run({"walkers": 20000, "steps": 5000})
    with pytest.raises(ParamError):
        get_simulation("kinetic-monte-carlo").run({"walkers": 20000, "hops": 5000})
