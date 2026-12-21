import csv
from collections import Counter
from pathlib import Path

csv_path = Path(r'd:/Dropbox/Legislator_PACs_AR_AS/x__Code/Step_0_bill_sample_selection/step4_llm_regulation_classify/LLM_on_100sample/OUTPUT/2026-09-29_111244/regulation_direction_sample100_4o_opus.csv')
rows = list(csv.DictReader(open(csv_path, encoding='utf-8')))

print('=== BASIC CHECKS ===')
print(f'Total rows: {len(rows)}')

api_errors_4o   = [r['bill_id'] for r in rows if 'API error' in r['net_effect_4o']]
api_errors_opus = [r['bill_id'] for r in rows if 'API error' in r['net_effect_opus']]
print(f'API errors GPT-4o:  {len(api_errors_4o)}')
print(f'API errors Opus:    {len(api_errors_opus)}')

expected = ['direct_increases','direct_decreases','potential_spillover','net_effect',
            'increase_sentences','decrease_sentences','net_effect_uncertain',
            'net_effect_reason','tax_credit_bill','notes']
missing_any = [(r['bill_id'], f) for r in rows for f in expected
               if r.get(f+'_4o','') == '' or r.get(f+'_opus','') == '']
print(f'Blank fields: {len(missing_any)}')

disagree = [r for r in rows
            if r['net_effect_4o'] != r['net_effect_opus']
            and 'API error' not in r['net_effect_4o']
            and 'API error' not in r['net_effect_opus']]
print(f'Disagreements: {len(disagree)}')
for r in disagree:
    print(f"  {r['bill_id']}: 4o={r['net_effect_4o']}  opus={r['net_effect_opus']}")

print(f'GPT-4o dist:  {dict(Counter(r["net_effect_4o"] for r in rows))}')
print(f'Opus dist:    {dict(Counter(r["net_effect_opus"] for r in rows))}')

print()
print('=== TAX CREDIT BILLS ===')
tc = [r for r in rows if r.get('tax_credit_bill_4o','0')=='1' or r.get('tax_credit_bill_opus','0')=='1']
print(f'Count: {len(tc)}')
for r in tc:
    print(f"  {r['bill_id']}: 4o net={r['net_effect_4o']} tc={r['tax_credit_bill_4o']} | opus net={r['net_effect_opus']} tc={r['tax_credit_bill_opus']}")
    print(f"    {r['official_title'][:90]}")
    # show 4o reason for tax credit bills
    print(f"    4o reason: {r['net_effect_reason_4o'][:120]}")
    print()
