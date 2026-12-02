"""Validation : qubit/Bloch, états de Bell, Lindblad, circuits quantiques."""
import math
import time

import numpy as np
import pytest

from app.sim import get_simulation
from app.sim.base import ParamError
from app.sim.quantum_info import (BELL, G, chsh_max, concurrence, lindblad_superop, negativity, parse_circuit,
                                  partial_trace, qft_gates, run_circuit, von_neumann)

IDS = ["qubit-bloch", "bell-states", "decoherence-lindblad", "quantum-circuit"]


@pytest.mark.parametrize("sid", IDS)
def test_defaults_pass_and_fast(sid):
    t0 = time.perf_counter()
    r = get_simulation(sid).run({}, seed=0)
    assert time.perf_counter() - t0 < 2.0
    assert r["validation"] and r["all_checks_passed"], r["validation"]


def test_rabi_resonant_full_inversion():
    r = get_simulation("qubit-bloch").run({"omega_mhz": 1.0, "delta_mhz": 0.0, "t_max": 0.5, "n_t": 101}, seed=0)
    P = r["plots"][0]["traces"][0]["y"]
    assert P[-1] == pytest.approx(1.0, abs=1e-8)  # impulsion π à t = 1/(2·Ω/2π)
    assert r["all_checks_passed"]


def test_bloch_field_shape():
    r = get_simulation("qubit-bloch").run({}, seed=0)
    f = [f for f in r["fields"] if f["kind"] == "bloch"][0]
    assert len(f["data"]["trajectory"]) <= 800 and len(f["data"]["trajectory"][0]) == 3


@pytest.mark.parametrize("name", list(BELL))
def test_bell_measures(name):
    rho = np.outer(BELL[name], BELL[name].conj())
    assert concurrence(rho) == pytest.approx(1.0, abs=1e-10)
    assert von_neumann(partial_trace(rho, 0)) == pytest.approx(1.0, abs=1e-12)
    assert chsh_max(rho) == pytest.approx(2 * math.sqrt(2), abs=1e-12)
    assert negativity(rho) == pytest.approx(0.5, abs=1e-12)


def test_product_state_unentangled():
    psi = np.kron([1, 0], [math.cos(0.3), math.sin(0.3)]).astype(complex)
    rho = np.outer(psi, psi.conj())
    assert concurrence(rho) == pytest.approx(0, abs=1e-7)
    assert chsh_max(rho) <= 2 + 1e-12


def test_werner_threshold():
    # Werner : intriqué ssi w > 1/3 ; viole CHSH ssi w > 1/√2
    for p, ent, viol in [(0.2, True, True), (0.5, True, False), (0.7, False, False)]:
        r = get_simulation("bell-states").run({"noise": "depolarizing", "p": p}, seed=0)
        assert (r["scalars"]["concurrence"]["value"] > 1e-9) == ent
        assert (r["scalars"]["chsh_max"]["value"] > 2) == viol
        assert r["all_checks_passed"]


def test_bell_sampling_reproducible():
    a = get_simulation("bell-states").run({"shots": 500}, seed=11)
    b = get_simulation("bell-states").run({"shots": 500}, seed=11)
    assert a["scalars"]["S_sampled"] == b["scalars"]["S_sampled"]


def test_lindblad_superop_trace_preserving():
    H = np.array([[0.3, 0.2], [0.2, -0.3]], dtype=complex)
    L = [np.array([[0, 1], [0, 0]], dtype=complex) * 0.5]
    S = lindblad_superop(H, L)
    # Tr est conservée : vec(I)† S = 0
    assert np.allclose(np.eye(2).reshape(-1) @ S, 0, atol=1e-14)


@pytest.mark.parametrize("proto", ["relaxation", "ramsey", "rabi_damped"])
def test_lindblad_protocols(proto):
    r = get_simulation("decoherence-lindblad").run({"protocol": proto, "t_max": 400.0}, seed=0)
    assert r["all_checks_passed"], [v for v in r["validation"] if not v["passed"]]


def test_lindblad_t2_limit():
    r = get_simulation("decoherence-lindblad").run({"T1": 10.0, "Tphi": 1e4}, seed=0)
    assert r["scalars"]["T2"]["value"] == pytest.approx(2 * 10.0 / (1 + 20.0 / 1e4))


@pytest.mark.parametrize("preset", ["bell", "ghz", "teleportation", "deutsch_jozsa", "grover", "qft", "custom"])
def test_circuit_presets(preset):
    r = get_simulation("quantum-circuit").run({"preset": preset}, seed=1)
    assert r["all_checks_passed"], r["validation"]


@pytest.mark.parametrize("n,target", [(2, 0), (2, 3), (3, 0), (3, 6)])
def test_grover_targets(n, target):
    r = get_simulation("quantum-circuit").run({"preset": "grover", "n_qubits": n, "target": target}, seed=1)
    assert r["all_checks_passed"]
    assert r["scalars"]["P_success"]["value"] > 0.9


def test_qft_matches_fft_random_state():
    rng = np.random.default_rng(3)
    n = 5
    v = rng.normal(size=2**n) + 1j * rng.normal(size=2**n)
    v /= np.linalg.norm(v)
    out = run_circuit(n, qft_gates(n), v.copy())
    assert np.allclose(out, np.fft.ifft(v) * math.sqrt(2**n), atol=1e-12)


def test_gate_identities():
    # HZH = X ; CNOT² = I ; SWAP via 3 CNOT
    rng = np.random.default_rng(0)
    v = rng.normal(size=8) + 1j * rng.normal(size=8)
    v /= np.linalg.norm(v)
    a = run_circuit(3, [G("H", [1]), G("Z", [1]), G("H", [1])], v.copy())
    b = run_circuit(3, [G("X", [1])], v.copy())
    assert np.allclose(a, b)
    assert np.allclose(run_circuit(3, [G("CNOT", [2], [0])] * 2, v.copy()), v)
    s1 = run_circuit(3, [G("SWAP", [0, 2])], v.copy())
    s2 = run_circuit(3, [G("CNOT", [2], [0]), G("CNOT", [0], [2]), G("CNOT", [2], [0])], v.copy())
    assert np.allclose(s1, s2)


def test_big_endian_convention():
    psi = run_circuit(3, [G("X", [0])])
    assert abs(psi[0b100]) == pytest.approx(1)


def test_parser_safe_and_errors():
    g = parse_circuit("H 0; CNOT 0 1\nRZ pi/2 1; CCX 0 1 2", 3)
    assert [x["name"] for x in g] == ["H", "CNOT", "RZ", "CCX"]
    assert g[2]["params"][0] == pytest.approx(math.pi / 2)
    assert g[3]["controls"] == [0, 1] and g[3]["targets"] == [2]
    for bad in ["FOO 0", "H", "CNOT 0", "RZ __import__('os') 0", "H 0; import os", "H 0 1"]:
        with pytest.raises(ParamError):
            parse_circuit(bad, 3)
    with pytest.raises(ParamError):
        get_simulation("quantum-circuit").run({"preset": "custom", "n_qubits": 2, "custom": "H 5"})
    with pytest.raises(ParamError):
        run_circuit(11, [])
