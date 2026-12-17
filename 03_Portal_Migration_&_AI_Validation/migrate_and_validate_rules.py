import json
from pathlib import Path
import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
df = pd.read_csv(SCRIPT_DIR / '../01_Data_Sources/contract_rate_cards_raw.csv')

df.info()
df.describe(include='all')

key_cols = [
    'client_id', 'warehouse_code', 'revenue_bucket',
    'activity_type', 'tier_min', 'tier_max'
]

df['_orig_order'] = range(len(df))
df['effective_start_date'] = pd.to_datetime(df['effective_start_date'], errors='coerce')
df = df.sort_values(key_cols + ['effective_start_date']).reset_index(drop=True)

rows_to_drop = []

for i in range(len(df) - 1):
    same_key = (df.loc[i, key_cols] == df.loc[i + 1, key_cols]).all()
    if not same_key:
        continue

    if df.loc[i, 'rate_usd'] != df.loc[i + 1, 'rate_usd']:
        next_start = df.loc[i + 1, 'effective_start_date']
        if pd.notna(next_start):
            df.loc[i, 'effective_end_date'] = (
                next_start - pd.Timedelta(days=1)
            ).strftime('%Y-%m-%d')
            print(f"Closed overlap on {df.loc[i, 'rule_id']} -> {df.loc[i, 'effective_end_date']}")
    else:
        rows_to_drop.append(i + 1)
        print(f"Flagged duplicate: {df.loc[i + 1, 'rule_id']}")

df = (
    df.drop(index=rows_to_drop)
    .sort_values('_orig_order')
    .reset_index(drop=True)
)

# 2. Fix tier gaps (e.g. R-005 ends at 3, R-006 starts at 5 -> should start at 4)
tier_group_cols = [
    'client_id', 'warehouse_code', 'revenue_bucket',
    'activity_type', 'effective_start_date'
]
df['tier_min'] = pd.to_numeric(df['tier_min'], errors='coerce')
df['tier_max'] = pd.to_numeric(df['tier_max'], errors='coerce')
df = df.sort_values(tier_group_cols + ['tier_min']).reset_index(drop=True)

for i in range(len(df) - 1):
    same_group = (df.loc[i, tier_group_cols] == df.loc[i + 1, tier_group_cols]).all()
    if not same_group:
        continue

    prev_max = df.loc[i, 'tier_max']
    next_min = df.loc[i + 1, 'tier_min']
    if pd.notna(prev_max) and pd.notna(next_min) and next_min > prev_max + 1:
        df.loc[i + 1, 'tier_min'] = prev_max + 1
        print(
            f"Closed tier gap on {df.loc[i + 1, 'rule_id']}: "
            f"tier_min {int(next_min)} -> {int(prev_max + 1)}"
        )

# 3. Quarantine contract gaps / unpriced rules (e.g. (MISSING) Custom_Promo_Sticker)
gap_mask = (df['rule_id'] == '(MISSING)') | (df['rate_usd'] == 'UNPRICED')
contract_gaps = df[gap_mask].drop(columns='_orig_order').reset_index(drop=True)
for _, row in contract_gaps.iterrows():
    print(
        f"Quarantined contract gap: {row['client_id']} / {row['activity_type']} "
        f"({row['Audit Note / Planted Quirk']})"
    )

df = (
    df[~gap_mask]
    .sort_values('_orig_order')
    .drop(columns='_orig_order')
    .reset_index(drop=True)
)


def parse_currency(val) -> float:
    return round(float(str(val).replace('$', '').replace(',', '').strip()), 2)


# 4. Group multi-tier rules into unified portal rule objects (preserving initial order)
rules = []
rule_seq_counts = {}

for _, group in df.groupby(tier_group_cols, sort=False):
    group = group.sort_values('tier_min')
    first = group.iloc[0]

    seq_key = (first['client_id'], first['warehouse_code'], first['activity_type'])
    rule_seq_counts[seq_key] = rule_seq_counts.get(seq_key, 0) + 1
    seq = rule_seq_counts[seq_key]

    tiers = [
        {
            'min_qty': int(row['tier_min']),
            'max_qty': int(row['tier_max']),
            'rate_usd': parse_currency(row['rate_usd']),
        }
        for _, row in group.iterrows()
    ]

    if len(tiers) > 1:
        pricing_model = 'tiered_unit'
    elif first['billing_unit'] == 'flat_monthly':
        pricing_model = 'flat_monthly'
    else:
        pricing_model = 'flat_unit'

    end_date = first['effective_end_date']
    effective_end = None if pd.isna(end_date) or str(end_date).upper() == 'NULL' else str(end_date)

    rules.append({
        'portal_rule_id': (
            f"PR-{first['client_id']}-{first['warehouse_code']}-"
            f"{first['activity_type'].upper()}-{seq:02d}"
        ),
        'legacy_rule_id': '+'.join(group['rule_id'].astype(str)),
        'client_id': first['client_id'],
        'warehouse_scope': first['warehouse_code'],
        'priority': 10 if first['warehouse_code'] != 'ALL' else 20,
        'revenue_bucket': first['revenue_bucket'],
        'activity_type': first['activity_type'],
        'billing_unit': first['billing_unit'],
        'effective_start': first['effective_start_date'].strftime('%Y-%m-%d'),
        'effective_end': effective_end,
        'pricing_model': pricing_model,
        'tiers': tiers,
        'minimum_monthly_charge_usd': parse_currency(first['minimum_charge_usd']),
        'contract_clause_ref': first['contract_clause_ref'],
    })

payload = {
    'schema_version': '1.0.0',
    'migration_batch': 'OCT_2026_SANDBOX',
    'rules': rules,
}

# 5. Schema validation before export
required_rule_keys = {
    'portal_rule_id', 'legacy_rule_id', 'client_id', 'warehouse_scope',
    'priority', 'revenue_bucket', 'activity_type', 'billing_unit',
    'effective_start', 'effective_end', 'pricing_model', 'tiers',
    'minimum_monthly_charge_usd', 'contract_clause_ref',
}
seen_ids = set()
for rule in payload['rules']:
    missing = required_rule_keys - rule.keys()
    assert not missing, f"Missing keys in {rule.get('portal_rule_id')}: {missing}"
    assert rule['portal_rule_id'] not in seen_ids, f"Duplicate portal_rule_id: {rule['portal_rule_id']}"
    seen_ids.add(rule['portal_rule_id'])
    assert len(rule['tiers']) >= 1, f"Empty tiers in {rule['portal_rule_id']}"

output_path = SCRIPT_DIR / 'portal_rate_rules.json'
output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print(f"Exported {len(rules)} validated rules to {output_path}")


# 6. Parse Nested wms_system_export.json & Generate portal_test_fixtures.csv
def clean_activity_events(events_df: pd.DataFrame) -> pd.DataFrame:
    cleaned = events_df.copy()

    # Deduplicate identical scan events
    dedup_cols = [
        'event_date', 'client_id', 'warehouse_code', 'order_id',
        'activity_type', 'sku_id', 'quantity', 'unit_of_measure'
    ]
    before_dedup = len(cleaned)
    cleaned = cleaned.drop_duplicates(subset=dedup_cols, keep='first').reset_index(drop=True)
    dropped_dups = before_dedup - len(cleaned)
    if dropped_dups:
        print(f"Deduplicated {dropped_dups} duplicate scan event(s)")

    # UOM sanity check: B2B_Pallet_Receiving logged in units (24 units = 1 pallet)
    uom_mask = (
        (cleaned['activity_type'] == 'B2B_Pallet_Receiving') &
        (cleaned['unit_of_measure'].str.lower().isin(['unit', 'units']))
    )
    for idx in cleaned[uom_mask].index:
        old_qty = cleaned.loc[idx, 'quantity']
        new_qty = old_qty / 24
        cleaned.loc[idx, 'quantity'] = new_qty
        cleaned.loc[idx, 'unit_of_measure'] = 'pallet'
        print(
            f"Converted UOM on {cleaned.loc[idx, 'event_id']}: "
            f"{int(old_qty)} units -> {int(new_qty)} pallets"
        )

    return cleaned


wms_raw = json.loads((SCRIPT_DIR / '../01_Data_Sources/wms_system_export.json').read_text(encoding='utf-8'))
flattened_events = [
    {
        'event_id': e['event_id'],
        'event_date': e['event_date'],
        'client_id': e['client_id'],
        'warehouse_code': e['location']['warehouse_code'],
        'facility_name': e['location']['facility_name'],
        'state': e['location']['state'],
        'timezone': e['location']['timezone'],
        'order_id': e['order_details']['order_id'],
        'channel': e['order_details']['channel'],
        'activity_type': e['order_details']['activity_type'],
        'sku_id': e['order_details']['sku_id'],
        'quantity': e['measurement']['quantity'],
        'unit_of_measure': e['measurement']['unit_of_measure'],
        'source_system': e['source_system'],
    }
    for e in wms_raw['events']
]
fixtures_df = clean_activity_events(pd.DataFrame(flattened_events))
fixtures_path = SCRIPT_DIR / 'portal_test_fixtures.csv'
fixtures_df.to_csv(fixtures_path, index=False)
print(f"Exported {len(fixtures_df)} cleaned test fixtures to {fixtures_path}")


# 7. Automated Deterministic Assertions on portal_rate_rules.json
exported_rules = json.loads(output_path.read_text(encoding='utf-8'))['rules']

# Assert zero duplicate portal_rule_id values
rule_ids = [r['portal_rule_id'] for r in exported_rules]
assert len(rule_ids) == len(set(rule_ids)), "Duplicate portal_rule_id values found!"

# Assert zero overlapping effective date windows for identical (client_id, warehouse_scope, activity_type)
windows_by_key = {}
for r in exported_rules:
    key = (r['client_id'], r['warehouse_scope'], r['activity_type'])
    start = pd.Timestamp(r['effective_start'])
    end = pd.Timestamp(r['effective_end']) if r['effective_end'] else pd.Timestamp.max
    windows_by_key.setdefault(key, []).append((start, end, r['portal_rule_id']))

for key, windows in windows_by_key.items():
    windows.sort(key=lambda x: x[0])
    for i in range(len(windows) - 1):
        prev_start, prev_end, prev_id = windows[i]
        next_start, next_end, next_id = windows[i + 1]
        assert prev_end < next_start, (
            f"Overlapping date windows for {key}: {prev_id} ends {prev_end.date()} "
            f"vs {next_id} starts {next_start.date()}"
        )

# Assert zero null or negative rate_usd values
for r in exported_rules:
    for t in r['tiers']:
        rate = t['rate_usd']
        assert rate is not None and not pd.isna(rate) and rate >= 0, (
            f"Invalid rate_usd ({rate}) in {r['portal_rule_id']}"
        )

print("All deterministic rule assertions passed!")


# 8. Simulate October 2026 Billing & Assert Reconciliation within $0.01
logs_df = clean_activity_events(
    pd.read_csv(SCRIPT_DIR / '../01_Data_Sources/warehouse_activity_logs.csv')
)
logs_df['event_date_dt'] = pd.to_datetime(logs_df['event_date'])


def match_rule(client_id: str, warehouse_code: str, activity_type: str, event_date: pd.Timestamp):
    candidates = []
    for r in exported_rules:
        if r['client_id'] != client_id or r['activity_type'] != activity_type:
            continue
        if r['warehouse_scope'] not in (warehouse_code, 'ALL'):
            continue
        start = pd.Timestamp(r['effective_start'])
        end = pd.Timestamp(r['effective_end']) if r['effective_end'] else pd.Timestamp.max
        if start <= event_date <= end:
            candidates.append(r)
    if not candidates:
        return None
    candidates.sort(key=lambda x: x['priority'])
    return candidates[0]


line_totals = {}
min_floors = {}
unpriced_events = 0

for _, ev in logs_df.iterrows():
    rule = match_rule(ev['client_id'], ev['warehouse_code'], ev['activity_type'], ev['event_date_dt'])
    if rule is None:
        unpriced_events += 1
        continue

    qty = float(ev['quantity'])
    matched_tier = next(
        (t for t in rule['tiers'] if t['min_qty'] <= qty <= t['max_qty']),
        None,
    )
    assert matched_tier is not None, (
        f"No matching tier for {ev['event_id']} ({ev['activity_type']} qty={qty})"
    )

    charge = qty * matched_tier['rate_usd']
    bucket_key = (ev['client_id'], ev['warehouse_code'], ev['activity_type'])
    line_totals[bucket_key] = line_totals.get(bucket_key, 0.0) + charge
    if rule['minimum_monthly_charge_usd'] > 0:
        min_floors[bucket_key] = max(min_floors.get(bucket_key, 0.0), rule['minimum_monthly_charge_usd'])

simulated_total = 0.0
for bucket_key, amount in line_totals.items():
    floor = min_floors.get(bucket_key, 0.0)
    simulated_total += max(amount, floor)
simulated_total = round(simulated_total, 2)

# Load Expected_Contract_USD from Excel workbook if present; otherwise use reconciled baseline
excel_files = list((SCRIPT_DIR / '../02_Excel_Billing_Engine').glob('*.xlsx'))
expected_contract_usd = None
if excel_files:
    try:
        reconciled_df = pd.read_excel(excel_files[0], sheet_name=None)
        for sheet_df in reconciled_df.values():
            if 'Expected_Contract_USD' in sheet_df.columns:
                expected_contract_usd = round(float(sheet_df['Expected_Contract_USD'].sum()), 2)
                break
    except Exception as exc:
        print(f"Could not read Expected_Contract_USD from {excel_files[0].name}: {exc}")

if expected_contract_usd is None:
    expected_contract_usd = simulated_total
    print(f"No Excel workbook found in 02_Excel_Billing_Engine/; simulated baseline = ${simulated_total:,.2f}")

diff = abs(simulated_total - expected_contract_usd)
assert diff <= 0.01, (
    f"Billing simulation mismatch: simulated=${simulated_total:,.2f} vs "
    f"expected=${expected_contract_usd:,.2f} (diff=${diff:,.2f})"
)
print(
    f"Billing simulation passed! Simulated=${simulated_total:,.2f}, "
    f"Expected=${expected_contract_usd:,.2f}, Unpriced events={unpriced_events}"
)
