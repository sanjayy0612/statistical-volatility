"""Stage 0/1 CLI. Unimplemented later stages are intentionally unavailable."""
import argparse
import json
from pathlib import Path
import sys

import yaml

from .data.storage import register
from .data.audit import run_audit
from .data.upstox import fetch
from .data.validation import SCHEMAS


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ['audit', 'import-local', 'fetch-upstox']:
        p = sub.add_parser(name)
        p.add_argument('--config', type=Path, default=Path('config/baseline.yaml'))
        if name == 'audit':
            p.add_argument('--out', type=Path)
        if name == 'import-local':
            p.add_argument('--table', choices=SCHEMAS, required=True)
            p.add_argument('--file', type=Path, required=True)
            p.add_argument('--provenance', type=Path, required=True)
        if name == 'fetch-upstox':
            p.add_argument('--kind', choices=['expiries', 'options', 'futures', 'candles'], required=True)
            p.add_argument('--key', required=True)
            p.add_argument('--date', required=True, help='Expiry date for metadata, session date for candle chunk')
    args = parser.parse_args(argv)
    try:
        content = args.config.read_bytes()
        config = yaml.safe_load(content)
        base = args.config.resolve().parent.parent
        root = base / config['data_dir']
        if args.command == 'import-local':
            print(register(root, args.table, args.file, json.loads(args.provenance.read_text())))
        elif args.command == 'fetch-upstox':
            print(fetch(root, args.kind, args.key, args.date))
        else:
            report = run_audit(config, content, root, args.out or base/config['report_dir'])
            print(f"{report['status']}: {report['pilot']}")
            return 2 if report['status'] == 'BLOCKED' or report['errors'] else 0
    except (ValueError, OSError, KeyError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
