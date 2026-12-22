"""Build and verify the incremental Qwen input ZIP without extracting any text files."""
import csv
import io
import json
import sqlite3
from collections import Counter
from contextlib import closing
from zipfile import ZipFile, ZIP_DEFLATED

from fetch_subjects import AUDIT, DB, ROOT, cohort

OUT = ROOT / 'OUTPUT'
META = 'llm_input_metadata_no_prefilter.csv'
PACKAGE = 'incremental_qwen_input.zip'
FIELDS = ('bill_id congress_term introduced_at policy_area subjects official_title '
          'short_title summary_source').split()


def subject_fields(i, pages):
    policies, names = set(), []
    for page in pages:
        request = page['request']
        returned = f"{request['billType'].lower()}{request['billNumber']}-{request['congress']}"
        if returned != i:
            raise ValueError(f'{i} returned {returned}')
        subjects = page['subjects']
        policy = (subjects.get('policyArea') or {}).get('name', '').strip()
        if policy:
            policies.add(policy)
        names.extend(item['name'].strip() for item in subjects.get('legislativeSubjects') or [])
    # Congress.gov counts the policy area alongside the legislative subjects.
    if len(policies) > 1 or pages[-1]['pagination'].get('next'):
        raise ValueError(f'Inconsistent subject pages for {i}')
    count = pages[0]['pagination']['count']
    if count != len(names) + len(policies):
        raise ValueError(f'{i}: API count {count}, {len(names)} subjects, {len(policies)} policies')
    return next(iter(policies), ''), '|'.join(dict.fromkeys(filter(None, names)))


def csv_bytes(fields, rows):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8')


def summary_path(i):
    return f'llm_input_texts_no_prefilter/{i}_summary.txt'


def validate(rows):
    with (AUDIT / 'bill_comparison.csv').open(encoding='utf-8-sig', newline='') as f:
        expected = {r['bill_id']:r['summary_source'] for r in csv.DictReader(f)
                    if r['summary_source'] in {'propublica_updated', 'congress_gov_supplement'}}
    if {r['bill_id']:r['summary_source'] for r in rows} != expected:
        raise ValueError('IDs or sources disagree with the combined audit')
    original = ROOT.parents[1] / 'step1_pull_bills/llm_input_metadata_no_prefilter.csv'
    with original.open(encoding='utf-8-sig', newline='') as f:
        if any(r['bill_id'] in expected for r in csv.DictReader(f)):
            raise ValueError('Overlap with original Step 1 sample')
    for r in rows:
        if not r['summary'].strip() or not r['official_title'].strip():
            raise ValueError(f"Missing summary or title for {r['bill_id']}")


def enrich(rows):
    with closing(sqlite3.connect(DB.as_uri() + '?mode=ro', uri=True)) as db:
        for r in rows:
            i = r['bill_id']
            raw = db.execute('SELECT pages FROM responses WHERE bill_id=?', (i,)).fetchone()
            if not raw:
                raise ValueError(f'Missing API response for {i}. Rerun fetch_subjects.py.')
            r['congress_term'] = i.split('-')[1]
            r['policy_area'], r['subjects'] = subject_fields(i, json.loads(raw[0]))


def coverage(rows):
    stats = {}
    for r in rows:
        for key in (r['introduced_at'][:4], 'Total'):
            counts = stats.setdefault(key, Counter())
            counts['bills'] += 1
            counts[r['summary_source']] += 1
            for field in ('policy_area', 'subjects', 'short_title', 'official_title', 'summary'):
                counts['missing_' + field] += not r[field].strip()
            counts['summary_over_4000_chars'] += len(r['summary'].strip()) > 4000
    fields = ('year bills propublica_updated congress_gov_supplement missing_policy_area '
              'missing_subjects missing_short_title missing_official_title missing_summary '
              'summary_over_4000_chars').split()
    report = [dict(year=y, **{k:stats[y][k] for k in fields[1:]}) for y in sorted(stats)]
    return csv_bytes(fields, report)


def package(rows):
    metadata = csv_bytes(FIELDS, rows)
    temp = OUT / (PACKAGE + '.part')
    with ZipFile(temp, 'w', compression=ZIP_DEFLATED) as z:
        z.writestr(META, metadata)
        for r in rows:
            z.writestr(summary_path(r['bill_id']), r['summary'].encode('utf-8'))
    with ZipFile(temp) as z:
        if len(z.namelist()) != len(rows)+1 or z.read(META) != metadata:
            raise ValueError('Invalid archive or metadata')
        for r in rows:
            if z.read(summary_path(r['bill_id'])).decode('utf-8') != r['summary']:
                raise ValueError(f"Summary mismatch for {r['bill_id']}")
    temp.replace(OUT / PACKAGE)
    (OUT / META).write_bytes(metadata)
    report = coverage(rows)
    (OUT / 'input_coverage.csv').write_bytes(report)
    print(report.decode('utf-8'))


if __name__ == '__main__':
    candidates = cohort()
    validate(candidates)
    enrich(candidates)
    OUT.mkdir(exist_ok=True)
    package(candidates)
