"""Rejoue l'exécution du 2026-12-04 : 2 offres Alice & Bob, adaptations rédigées en mode manuel."""
import json, sys
from pathlib import Path
here = Path(__file__).parent
sys.path.insert(0, str(here.parent.parent))
from jobpilot import pipeline
from jobpilot.tailor import Adaptation, validate
from jobpilot.profile import load_profile

offres = json.loads((here / "offres.json").read_text())
adapts = ["adaptation-1-cat-qubit-simulation.json", "adaptation-2-digital-twin.json"]
for o, f in zip(offres, adapts):
    oid = pipeline.add_manual_offer(**{k: o[k] for k in ("titre", "entreprise", "lieu", "url", "description")})
    ad = validate(Adaptation.model_validate_json((here / f).read_text()), load_profile())
    r = pipeline.prepare(oid, mode="manuel", adaptation=ad)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    print(json.dumps(pipeline.send_application(r["candidature"]), ensure_ascii=False))
