"""Cache Congress.gov subject records for the incremental cohort in one SQLite file."""
import csv
import json
import os
import re
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parent
AUDIT = ROOT.parent / 'step0_audit/OUTPUT/combined'
DB = ROOT / 'INPUT/congress_subjects.db'
LOCAL = threading.local()
csv.field_size_limit(10_000_000)


def cohort():
    with (AUDIT / 'incremental_bill_ids.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    ids = {r['bill_id'] for r in rows}
    if len(ids) != len(rows) or len(ids) != 9741:
        raise ValueError('Expected 9,741 distinct incremental IDs')
    return rows


def fetch(i):
    kind, num, term = re.fullmatch(r'(hr|s|sjres|hjres)(\d+)-(\d+)', i).groups()
    url = f'https://api.congress.gov/v3/bill/{term}/{kind}/{num}/subjects'
    if not hasattr(LOCAL, 'session'):
        session = requests.Session()
        session.headers['X-Api-Key'] = os.environ['DATA_GOV_API_KEY']
        retry = Retry(total=4, backoff_factor=1, status_forcelist=[429,500,502,503,504,520,522,524])
        session.mount('https://', HTTPAdapter(max_retries=retry))
        LOCAL.session = session
    pages = []
    offset = 0
    while True:
        params = {'format':'json', 'limit':250, 'offset':offset}
        response = LOCAL.session.get(url, params=params, timeout=60, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError(f'HTTP {response.status_code}')
        data = response.json()
        req = data['request']
        if (str(req['congress']), req['billType'].lower(), str(req['billNumber'])) != (term, kind, num):
            raise ValueError('API returned another bill')
        pages.append(data)
        if not data['pagination'].get('next'):
            break
        offset += 250
        if offset > 10000:
            raise ValueError('Unexpected pagination')
    return i, datetime.now(timezone.utc).isoformat(), url, json.dumps(pages, ensure_ascii=False)


def main():
    rows = cohort()
    DB.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(DB)
    db.execute('CREATE TABLE IF NOT EXISTS responses (bill_id TEXT PRIMARY KEY, retrieved_utc TEXT, url TEXT, pages TEXT)')
    done = {r[0] for r in db.execute('SELECT bill_id FROM responses')}
    pending = [r['bill_id'] for r in rows if r['bill_id'] not in done]
    print('Pending', len(pending), flush=True)
    if pending and not os.environ.get('DATA_GOV_API_KEY'):
        raise SystemExit('Set DATA_GOV_API_KEY to fetch uncached bills')
    failures = []
    with ThreadPoolExecutor(max_workers=24) as pool:
        tasks = {pool.submit(fetch, i):i for i in pending}
        for n, task in enumerate(as_completed(tasks), 1):
            try:
                row = task.result()
            except (requests.RequestException, ValueError, KeyError, TypeError) as e:
                failures.append(tasks[task])
                if len(failures) <= 5:
                    print(tasks[task], type(e).__name__, str(e)[:100], flush=True)
            else:
                db.execute('INSERT INTO responses VALUES (?,?,?,?)', row)
            if n % 100 == 0:
                db.commit()
                print(n, 'checked;', len(failures), 'failed', flush=True)
    db.commit()
    db.close()
    if failures:
        raise SystemExit(f'{len(failures)} requests failed. Rerun to retry them.')
    print('All incremental IDs cached.')


if __name__ == '__main__':
    main()
