"""Audit the downloaded public sample; do not certify it or infer missing metadata."""
import argparse
import json
from pathlib import Path
from iv_arb.data.sample_audit import audit_public_sample

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--root', type=Path, default=Path('data/source_samples/trademarkk'))
p.add_argument('--spec', type=Path, default=Path('config/free_pilot_sources.json'))
p.add_argument('--official', type=Path, default=Path('data/source_samples/nse/daily'))
p.add_argument('--out', type=Path, required=True)
a = p.parse_args()
print(json.dumps(audit_public_sample(a.root, a.spec, a.official, a.out), indent=2))
