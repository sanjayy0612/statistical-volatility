"""Read-only, single-chunk acquisition. Native responses are not canonical tables."""
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener

from .storage import digest, put


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward a bearer token to another host.


def fetch(root: Path, kind: str, key: str, day: str):
    date.fromisoformat(day)
    if kind not in ('expiries', 'options', 'futures', 'candles'):
        raise ValueError('Unsupported read-only request')
    base = 'https://api.upstox.com/v2/expired-instruments/'
    if kind == 'candles':
        url = base + f'historical-candle/{quote(key, safe="")}/1minute/{day}/{day}'
    else:
        endpoint = {'expiries': 'expiries', 'options': 'option/contract', 'futures': 'future/contract'}[kind]
        query = {'instrument_key': key}
        if kind != 'expiries':
            query['expiry_date'] = day
        url = base + endpoint + '?' + urlencode(query)
    request_id = digest(url.encode())
    record_path = root/'provider_registry'/f'{request_id}.json'
    if record_path.exists():
        record = json.loads(record_path.read_text())
        if digest((root/'provider_raw'/f"{record['sha256']}.json").read_bytes()) != record['sha256']:
            raise ValueError('Provider raw checksum mismatch')
        return record_path
    token = os.environ.get('UPSTOX_ACCESS_TOKEN')
    if not token:
        raise ValueError('UPSTOX_ACCESS_TOKEN is not configured; no request made')
    req = Request(url, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
    try:
        with build_opener(NoRedirect()).open(req, timeout=30) as response:
            payload = response.read()
    except HTTPError as exc:
        raise ValueError(f'Upstox HTTP {exc.code}; no raw error body logged; check entitlement/rate limits') from None
    except URLError:
        raise ValueError('Upstox network failed; rerun this same chunk locally') from None
    data = json.loads(payload)
    if data.get('status') != 'success' or 'data' not in data:
        raise ValueError('Upstox did not return a successful data response')
    sha = digest(payload)
    put(root/'provider_raw'/f'{sha}.json', payload)
    record = {'url': url, 'sha256': sha, 'source': 'Upstox', 'tier': 'native_metadata' if kind != 'candles' else 'candle_proxy',
              'retrieved_at': datetime.now(timezone.utc).isoformat()}
    put(record_path, json.dumps(record, sort_keys=True, indent=2).encode())
    return record_path
