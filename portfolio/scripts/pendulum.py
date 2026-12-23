"""Regenerate the illustrative trajectory with the original L3 model."""
from pathlib import Path
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "projets/01-pendule-double-chaos/src"))
from simulation import integrer, positions

_, states = integrer(np.radians([120, 0, -20, 0]), 8, .001)
coords = np.array(positions(states[::20])).T
for x, y, u, v in coords:
    assert np.isclose(x*x+y*y, 1) and np.isclose((x-u)**2+(y-v)**2, 1)
(ROOT / "public/pendulum.json").write_text(json.dumps(coords.round(5).tolist()) + "\n")
