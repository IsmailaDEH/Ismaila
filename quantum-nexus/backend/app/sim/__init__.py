"""Moteurs de simulation. L'import des modules de domaine enregistre les simulations."""
from app.sim.base import REGISTRY, get_simulation  # noqa: F401
from app.sim import (  # noqa: F401,E402
    statistical, quantum, quantum_dynamics, quantum_info, classical, waves, engineering, lab3d, kinetic,
)
