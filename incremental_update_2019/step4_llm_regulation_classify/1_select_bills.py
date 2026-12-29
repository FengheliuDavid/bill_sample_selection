"""Rebuild the proposed regulation sample from the two Step 3 releases."""
import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
SCOPE = BASE / 'step3_llm_classify/OUTPUT/4_scoped_in_bills'
INPUT = HERE / 'INPUT'
SAMPLE = INPUT / 'bills.csv'


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)


def save(path, records):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def main():
    selected = {}
    status = list(rows(SCOPE / '4_all_bills_scope_status.csv'))
    prior = {r['bill_id'] for r in rows(SCOPE / '4_scoped_in_bills.csv')}
    assert len(status) == len({r['bill_id'] for r in status}) == 2529
    assert prior == {r['bill_id'] for r in status if r['scoped_in'] == 'TRUE'} and len(prior) == 1132
    for r in status:
        if r['topic'] not in ('healthcare-related', 'pension-related'):
            continue
        if r['step'] == '1_disagreement_manual_reconciliation' and r['decision'].endswith('-Yes'):
            basis = 'manual_yes'
        elif r['step'] == '2_agreement_memo_manual_check' and r['decision'] == 'exclude':
            # Team's retrospective grouping. Preserve the actual memo decision.
            basis = 'memo_exclusion_inferred'
        elif r['step'] == '3_agreement_not_flagged':
            basis = 'agreed_relevant'
        else:
            continue
        selected[r['bill_id']] = (r, basis)
    bills = []

    def add(meta, origin, topic, basis, decision, summary_source):
        i = meta['bill_id']
        assert meta['official_title'].strip() and meta['introduced_at']
        bills.append(dict(bill_id=i, congress=i.split('-')[1], introduced_at=meta['introduced_at'],
                          official_title=meta['official_title'], short_title=meta['short_title'],
                          origin=origin, topic=topic, selection_basis=basis,
                          previous_decision=decision, summary_source=summary_source))

    for m in rows(BASE / 'step1_pull_bills/llm_input_metadata_no_prefilter.csv'):
        if m['bill_id'] in selected:
            r, basis = selected[m['bill_id']]
            add(m, 'original', r['topic'], basis, r['decision'], 'original_step1')
    assert len(bills) == len(selected) == 971
    for r in rows(HERE.parent / 'step3_llm_classify/OUTPUT/incremental_relevant_bills_with_topic.csv'):
        assert r['relevant'].lower() in ('true','1','yes')
        add(r, 'incremental_2019', r['topic'], r['decision_source'], r['review_decision'], r['summary_source'])
    ids = {b['bill_id'] for b in bills}
    counts = Counter((b['origin'], b['topic']) for b in bills)
    print(counts, Counter(b['selection_basis'] for b in bills))
    assert len(ids) == len(bills) == 1162 and not ids.intersection(prior)
    assert counts == {('original','healthcare-related'):608, ('original','pension-related'):363,
                      ('incremental_2019','none-related'):124, ('incremental_2019','healthcare-related'):39,
                      ('incremental_2019','pension-related'):28}
    INPUT.mkdir(exist_ok=True)
    save(SAMPLE, sorted(bills, key=lambda b: (b['introduced_at'], b['bill_id'])))


if __name__ == '__main__':
    main()
