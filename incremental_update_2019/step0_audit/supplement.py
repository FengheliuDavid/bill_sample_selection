"""Rebuild the combined audit offline from audit.py and fetch_congress.py outputs."""
import csv
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent
BASE = ROOT / 'OUTPUT'
OUT = BASE / 'combined'
CACHE = ROOT / 'INPUT/congress'
ORIG = 'propublica_original'
PP = 'propublica_updated'
CG = 'congress_gov_supplement'
csv.field_size_limit(10_000_000)


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def save(name, fields, rows):
    with (OUT / (name + '.csv')).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields.split(), extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def lookup(i, archived):
    path = CACHE / (i + '.json')
    record = json.loads(path.read_bytes() if path.exists() else archived[i])
    req = record['request']
    assert i == record['bill_id'] == f"{req['billType'].lower()}{req['billNumber']}-{req['congress']}"
    choices = []
    for s in record['summaries']:
        soup = BeautifulSoup(s.get('text') or '', 'html.parser')
        for block in soup.find_all(['p', 'li', 'br', 'div']):
            block.insert_after('\n')
        text = '\n'.join(' '.join(line.split()) for line in soup.get_text().splitlines() if line.strip())
        if text:
            choices.append((s, text))
    # Prefer introduction for sponsorship analysis. Use the earliest available
    # legislative action as fallback, breaking ties by most recent revision.
    choices.sort(key=lambda p: p[0].get('updateDate',''), reverse=True)
    choices.sort(key=lambda p: (not p[0]['actionDesc'].startswith('Introduced'),
                                p[0].get('actionDate') or '9999'))
    s, text = choices[0] if choices else ({}, '')
    return dict(bill_id=i, summary=text, summary_date=s.get('updateDate',''),
                action_date=s.get('actionDate',''), action_desc=s.get('actionDesc',''),
                version_code=s.get('versionCode',''), versions=len(record['summaries']),
                retrieved_utc=record['retrieved'], source_url=record['url'],
                summary_source=CG if text else 'missing')


def titles(gaps):
    out = {}
    for term in {i.split('-')[1] for i in gaps}:
        with ZipFile(ROOT / 'INPUT' / (term + '.zip')) as z:
            for name in z.namelist():
                if name.endswith('/data.json'):
                    i = name.split('/')[-2] + '-' + term
                    if i in gaps:
                        d = json.loads(z.read(name))
                        assert d['bill_id'] == i and d['introduced_at'] == gaps[i]['introduced_at']
                        out[i] = d.get('short_title') or ''
    assert out.keys() == gaps.keys()
    return out


def workbook(annual, gaps, details):
    book = Workbook()
    book.remove(book.active)
    baseline = read(BASE/'annual_coverage_audit.csv')
    for row in baseline:
        for k in row:
            if row[k].isdigit():
                row[k] = int(row[k])
    sheets = [('Annual coverage', annual), ('ProPublica only', baseline),
              ('Remaining gaps', gaps), ('Congress.gov checks', details)]
    for name, rows in sheets:
        sheet = book.create_sheet(name)
        if not rows:
            sheet.append(['No remaining gaps'])
            continue
        fields = [k for k in rows[0] if k != 'summary']
        sheet.append([k.replace('_',' ').capitalize() for k in fields])
        for row in rows:
            sheet.append([row[k] for k in fields])
        sheet.freeze_panes = 'B2'
        sheet.auto_filter.ref = f'A1:{get_column_letter(len(fields))}{len(rows) + (rows[-1].get("year") != "Total")}'
        sheet.sheet_view.showGridLines = False
        sheet.row_dimensions[1].height = 45
        for j, key in enumerate(fields, 1):
            sheet.column_dimensions[get_column_letter(j)].width = {
                'official_title':55,'action_desc':36,'summary_source':31,
                'source_url':64,'retrieved_utc':37,'summary_date':26,'year':11
            }.get(key, 17)
        for n, cells in enumerate(sheet.iter_rows(), 1):
            total = cells[0].value == 'Total'
            for k, cell in zip(fields, cells):
                color = '16354D' if n == 1 else 'BCE5DC' if total else 'EAF3F7' if n % 2 == 0 else 'FFFFFF'
                cell.fill = PatternFill('solid', fgColor=color)
                cell.font = Font(name='Calibri', size=11, bold=n == 1 or total,
                                 color='FFFFFF' if n == 1 else '12364C')
                if n == 1:
                    cell.alignment = Alignment(wrap_text=True, vertical='center')
                elif k == 'coverage':
                    cell.number_format = '0.00%'
                elif name in ('Annual coverage', 'ProPublica only') and k != 'year':
                    cell.number_format = '#,##0'
    book.save(OUT / 'annual_coverage_audit.xlsx')


def main():
    OUT.mkdir(exist_ok=True)
    gaps = {r['bill_id']:r for r in read(BASE / 'missing_summaries.csv')}
    assert len(gaps) == 1343
    archived = {}
    if CACHE.with_suffix('.zip').exists():
        with ZipFile(CACHE.with_suffix('.zip')) as z:
            archived = {Path(n).stem:z.read(n) for n in z.namelist()
                        if n.endswith('.json') and Path(n).stem in gaps}
    uncached = [i for i in gaps if i not in archived and not (CACHE / (i + '.json')).exists()]
    if uncached:
        raise RuntimeError(f'{len(uncached)} API responses missing. Run fetch_congress.py first.')
    details = {i:lookup(i, archived) for i in gaps}
    short = titles(gaps)
    pp = read(BASE / 'incremental_bill_ids.csv')
    for r in pp:
        r['summary_source'] = PP
    additions = [dict(gaps[i], **{k:v for k,v in d.items() if k != 'bill_id'},
                      short_title=short[i], pp_gap=gaps[i]['reason'])
                 for i,d in details.items() if d['summary']]
    for r in additions:
        r['reason'] = 'recovered' if r['pp_gap']=='still_missing' else (
            'after_cutoff' if r['introduced_at'] > '2019-09-27' else 'other_new')
    pending = [dict(gaps[i],summary_source='missing') for i,d in details.items() if not d['summary']]
    inc = sorted(pp + additions, key=lambda r:(r['introduced_at'],r['bill_id']))
    ids = {r['bill_id']:r['summary_source'] for r in inc}
    original = {r['bill_id'] for r in read(ROOT.parents[1]/'step1_pull_bills/llm_input_metadata_no_prefilter.csv')}
    assert len(original)==94365 and len(pp)==8408 and len(inc)==len(ids)
    assert not original.intersection(ids) and all(r['summary'].strip() for r in inc)
    comparison = read(BASE/'bill_comparison.csv')
    counts = {str(y):Counter() for y in range(2000,2020)}
    universe = {r['bill_id'] for r in comparison}
    assert len(comparison)==len(universe)==104116
    assert original | set(ids) | {r['bill_id'] for r in pending} == universe
    assert all(r['bill_id'] in original for r in comparison if r['status']=='changed')
    for r in comparison:
        i = r['bill_id']
        source = ORIG if i in original else ids.get(i,'missing')
        r['summary_source'] = source
        r['propublica_status'] = r['status']
        if source == CG:
            r['status'] = 'supplemented'
        c = counts[r['refreshed_date'][:4]]
        c['refreshed'] += 1
        c['frozen'] += bool(r['original_date'])
        c[source] += 1
        if source == 'missing':
            c[r['status']] += 1
        if i in gaps:
            c['pp_gaps'] += 1
    counts['Total'] = sum(counts.values(), Counter())
    annual = []
    for year,c in counts.items():
        n = c[ORIG]+c[PP]+c[CG]
        assert n+c['still_missing']+c['new_missing']==c['refreshed']
        assert c['pp_gaps']==c[CG]+c['missing']
        annual.append(dict(year=year, frozen=c['frozen'],original_sample=c[ORIG],
                           refreshed=c['refreshed'], propublica_added=c[PP],propublica_gaps=c['pp_gaps'],
                           congress_gov_added=c[CG],incremental=c[PP]+c[CG],with_summary=n,
                           still_missing=c['still_missing'],new_missing=c['new_missing'],
                           total_missing=c['missing'], coverage=n/c['refreshed']))
    assert annual[-1]['incremental']==len(inc) and annual[-1]['total_missing']==len(pending)
    meta = 'summary_source action_date action_desc version_code versions retrieved_utc source_url'
    save('annual_coverage_audit',' '.join(annual[0]),annual)
    save('bill_comparison','bill_id original_date refreshed_date propublica_status status summary_source',comparison)
    save('incremental_bill_ids','bill_id introduced_at reason official_title short_title summary_date summary pp_gap '+meta,inc)
    save('missing_summaries','bill_id introduced_at reason official_title summary_source',pending)
    save('congress_gov_checks','bill_id summary_date '+meta+' summary',details.values())
    workbook(annual,pending,list(details.values()))
    print(annual[-1])
    print(Counter(d['action_desc'] for d in details.values()))


if __name__ == '__main__':
    main()
