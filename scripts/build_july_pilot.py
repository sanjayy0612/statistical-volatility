"""Build an audited Stage 1 feasibility sample. Does not enable Stage 2."""
import argparse
import json
from pathlib import Path
from iv_arb.data.pilot import build_pilot

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--source-root', type=Path, default=Path('data/source_samples/trademarkk'))
p.add_argument('--source-spec', type=Path, default=Path('config/free_pilot_sources.json'))
p.add_argument('--config', type=Path, default=Path('config/july_pilot.json'))
p.add_argument('--official', type=Path, default=Path('data/source_samples/nse/daily'))
p.add_argument('--out', type=Path, required=True)
a = p.parse_args()
print(json.dumps(build_pilot(a.source_root, a.source_spec, a.config, a.official, a.out), indent=2))
