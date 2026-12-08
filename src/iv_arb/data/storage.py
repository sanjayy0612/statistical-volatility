"""Content-addressed raw storage. Never modify an imported file."""
import hashlib
import json
from pathlib import Path


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def put(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('xb') as stream:
            stream.write(data)
    except FileExistsError:
        if path.read_bytes() != data:
            raise ValueError('Immutable file checksum mismatch') from None


def register(root: Path, table: str, path: Path, provenance: dict) -> Path:
    from .validation import SCHEMAS
    if table not in SCHEMAS:
        raise ValueError('Unknown canonical table')
    required = ('source', 'permission', 'timestamp_convention', 'volume_semantics')
    if any(not isinstance(provenance.get(k), str) or not provenance[k].strip() for k in required):
        raise ValueError('Provenance requires source, permission, timestamp_convention, volume_semantics')
    if path.suffix not in ('.csv', '.parquet'):
        raise ValueError('Only canonical CSV/Parquet imports are supported')
    data = path.read_bytes()
    key = digest(data)
    record = {'table': table, 'sha256': key, 'suffix': path.suffix, 'provenance': provenance}
    raw = root / 'raw' / f'{key}{path.suffix}'
    put(raw, data)
    record_path = root / 'registry' / f'{table}-{key}.json'
    put(record_path, json.dumps(record, sort_keys=True, indent=2).encode())
    return record_path
