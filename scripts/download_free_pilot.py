"""Download only the six pinned public files; hash-check every completed chunk."""
import argparse
import json
from pathlib import Path
import subprocess
from hashlib import sha256

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--spec', type=Path, default=Path('config/free_pilot_sources.json'))
p.add_argument('--root', type=Path, default=Path('data/source_samples/trademarkk'))
a = p.parse_args()
spec = json.loads(a.spec.read_text())
for entry in spec['files']:
    rel = Path(entry['path'])
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError('Unsafe output path')
    target = a.root / rel
    if target.exists():
        if sha256(target.read_bytes()).hexdigest() != entry['sha256']:
            raise ValueError(f'Existing checksum mismatch: {rel}')
        print(f'Verified cached chunk: {rel}')
        continue
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix('.parquet.partial')
    subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error', '--max-time', '60',
                    '--max-filesize', str(entry['bytes']), '--continue-at', '-', entry['url'], '--output', str(part)], check=True)
    if sha256(part.read_bytes()).hexdigest() != entry['sha256']:
        raise ValueError(f'Download checksum mismatch: {rel}; partial retained')
    part.rename(target)
    print(f'Downloaded verified chunk: {rel}')
print('Educational candle sample only. Run the audit before considering any research use.')
