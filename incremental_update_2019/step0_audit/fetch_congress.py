"""Fetch only missing ProPublica summaries. Set DATA_GOV_API_KEY before downloading."""
import csv
import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'INPUT/congress'
LOCAL = threading.local()


def fetch(i):
    dest = CACHE / (i + '.json')
    if dest.exists():
        return 'cached'
    kind, number, term = re.fullmatch(r'(hr|s|sjres|hjres)(\d+)-(\d+)', i).groups()
    url = f'https://api.congress.gov/v3/bill/{term}/{kind}/{number}/summaries'
    if not hasattr(LOCAL, 'session'):
        LOCAL.session = requests.Session()
        LOCAL.session.mount('https://', HTTPAdapter(max_retries=Retry(
            total=4, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))
    try:
        r = LOCAL.session.get(url, params={'format':'json','limit':250},
                              headers={'X-Api-Key': os.environ['DATA_GOV_API_KEY']},
                              timeout=45, allow_redirects=False)
        if r.status_code != 200:
            return str(r.status_code)
        data = r.json()
        if len(data['summaries']) != data['pagination']['count']:
            return 'pagination'
        result = dict(bill_id=i, url=url, retrieved=datetime.now(timezone.utc).isoformat(),
                      summaries=data['summaries'], request=data.get('request', {}))
        tmp = dest.with_suffix(f'.{os.getpid()}.part')
        tmp.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
        tmp.replace(dest)
        return 'ok'
    except (requests.RequestException, KeyError, ValueError) as e:
        return type(e).__name__


if __name__ == '__main__':
    from collections import Counter
    with (ROOT / 'OUTPUT/missing_summaries.csv').open(encoding='utf-8-sig') as f:
        ids = [r['bill_id'] for r in csv.DictReader(f)]
    assert len(set(ids)) == len(ids) == 1343
    if CACHE.with_suffix('.zip').exists():
        with ZipFile(CACHE.with_suffix('.zip')) as z:
            cached = {Path(n).stem for n in z.namelist() if n.endswith('.json')}
        ids = [i for i in ids if i not in cached]
        if not ids:
            print('All requested summaries are cached in congress.zip.')
            raise SystemExit(0)
    CACHE.mkdir(exist_ok=True, parents=True)
    probe = next((i for i in reversed(ids) if not (CACHE / (i+'.json')).exists()), ids[0])
    status = fetch(probe)
    print(probe, status, flush=True)
    if status not in ('ok','cached'):
        raise SystemExit(1)
    stats = Counter()
    if os.getenv('FETCH_REVERSE'):
        ids.reverse()
    with ThreadPoolExecutor(max_workers=15) as pool:
        for n, status in enumerate(pool.map(fetch, ids), 1):
            stats[status] += 1
            if n % 100 == 0:
                print(n, stats, flush=True)
    print(stats)
    if stats['ok'] + stats['cached'] != len(ids):
        raise SystemExit(1)
