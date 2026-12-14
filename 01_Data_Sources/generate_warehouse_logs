import csv
import random
from datetime import date

# Set deterministic seed so math and row counts are 100% reproducible
random.seed(42)

OUTPUT_PATH = "warehouse_activity_logs.csv"
FIELDNAMES = [
    "event_id",
    "event_date",
    "client_id",
    "warehouse_code",
    "order_id",
    "channel",
    "activity_type",
    "sku_id",
    "quantity",
    "unit_of_measure",
    "source_system",
]

OCT_DAYS = [date(2026, 10, d).isoformat() for d in range(1, 32)]
PRE_OCT15 = [date(2026, 10, d).isoformat() for d in range(1, 15)]
POST_OCT15 = [date(2026, 10, d).isoformat() for d in range(15, 32)]

rows = []
seq = 1


def next_id(prefix="EVT"):
    global seq
    eid = f"{prefix}-{seq:05d}"
    seq += 1
    return eid


def add_row(
    event_date,
    client_id,
    warehouse_code,
    order_id,
    channel,
    activity_type,
    sku_id,
    quantity,
    unit_of_measure,
    source_system,
    custom_event_id=None,
):
    rows.append(
        {
            "event_id": custom_event_id if custom_event_id else next_id(),
            "event_date": event_date,
            "client_id": client_id,
            "warehouse_code": warehouse_code,
            "order_id": order_id,
            "channel": channel,
            "activity_type": activity_type,
            "sku_id": sku_id,
            "quantity": quantity,
            "unit_of_measure": unit_of_measure,
            "source_system": source_system,
        }
    )


# ==============================================================================
# 1. BRAND_A (Apex Athletics - PA-LAN & NV-LAS)
# ==============================================================================
brand_a_skus = ["APX-TEE-BLK", "APX-JOG-GRY", "APX-HDY-NVY", "APX-CAP-WHT"]
brand_a_orders = []

# 900 Pick_Pack_Base events: 450 pre-Oct 15, 450 on/after Oct 15 (ERR-01)
for i in range(900):
    wh = "PA-LAN" if i % 2 == 0 else "NV-LAS"
    ev_date = random.choice(PRE_OCT15) if i < 450 else random.choice(POST_OCT15)
    ord_id = f"ORD-A-{10000 + i}"
    sku = random.choice(brand_a_skus)

    add_row(
        event_date=ev_date,
        client_id="BRAND_A",
        warehouse_code=wh,
        order_id=ord_id,
        channel="D2C",
        activity_type="Pick_Pack_Base",
        sku_id=sku,
        quantity=1,
        unit_of_measure="order",
        source_system="WMS_SCAN",
    )
    brand_a_orders.append((ord_id, ev_date, wh, sku))

    # 1 Poly_Mailer supply event per D2C order
    add_row(
        event_date=ev_date,
        client_id="BRAND_A",
        warehouse_code=wh,
        order_id=ord_id,
        channel="D2C",
        activity_type="Poly_Mailer",
        sku_id="SUP-POLY-MD",
        quantity=1,
        unit_of_measure="mailer",
        source_system="WMS_SCAN",
    )

# ERR-03: Plant 5 duplicate scan events from BRAND_A PA-LAN Pick_Pack_Base rows
pa_lan_picks = [
    r
    for r in rows
    if r["client_id"] == "BRAND_A"
    and r["warehouse_code"] == "PA-LAN"
    and r["activity_type"] == "Pick_Pack_Base"
][:5]

for idx, orig in enumerate(pa_lan_picks, start=1):
    add_row(
        event_date=orig["event_date"],
        client_id=orig["client_id"],
        warehouse_code=orig["warehouse_code"],
        order_id=orig["order_id"],
        channel=orig["channel"],
        activity_type=orig["activity_type"],
        sku_id=orig["sku_id"],
        quantity=orig["quantity"],
        unit_of_measure=orig["unit_of_measure"],
        source_system=orig["source_system"],
        custom_event_id=f"EVT-DUP-{idx:02d}",
    )

# ERR-02: 400 Pick_Extra_Unit events, with exactly 35 having quantity = 4 (tier gap)
extra_unit_qtys = [4] * 35 + [random.choice([1, 2, 3, 5, 6]) for _ in range(365)]
random.shuffle(extra_unit_qtys)

for i, qty in enumerate(extra_unit_qtys):
    ord_id, ev_date, wh, sku = brand_a_orders[i]
    add_row(
        event_date=ev_date,
        client_id="BRAND_A",
        warehouse_code=wh,
        order_id=ord_id,
        channel="D2C",
        activity_type="Pick_Extra_Unit",
        sku_id=sku,
        quantity=qty,
        unit_of_measure="unit",
        source_system="WMS_SCAN",
    )

# 45 Returns_Processing events for BRAND_A
for i in range(45):
    ord_id, _, wh, sku = brand_a_orders[i * 15]
    ev_date = random.choice(OCT_DAYS)
    add_row(
        event_date=ev_date,
        client_id="BRAND_A",
        warehouse_code=wh,
        order_id=f"RMA-{ord_id}",
        channel="D2C",
        activity_type="Returns_Processing",
        sku_id=sku,
        quantity=1,
        unit_of_measure="order",
        source_system="WMS_SCAN",
    )

# Daily Bin_Storage snapshots (31 days x 2 warehouses = 62 rows)
for d in OCT_DAYS:
    add_row(d, "BRAND_A", "PA-LAN", "N/A", "D2C", "Bin_Storage", "LOC-BIN-A", 140, "bin_day", "INVENTORY_SNAPSHOT")
    add_row(d, "BRAND_A", "NV-LAS", "N/A", "D2C", "Bin_Storage", "LOC-BIN-A", 125, "bin_day", "INVENTORY_SNAPSHOT")

# Monthly flat fees on 2026-10-31
add_row("2026-10-31", "BRAND_A", "PA-LAN", "N/A", "D2C", "Dedicated_AM_Retainer", "FEE-AM-A", 1, "flat_month", "MANUAL_OPS_LOG")
add_row("2026-10-31", "BRAND_A", "PA-LAN", "N/A", "D2C", "WMS_Portal_Access", "FEE-IT-A", 1, "flat_month", "MANUAL_OPS_LOG")


# ==============================================================================
# 2. BRAND_B (Lumina Home - PA-LAN & TX-DAL)
# ==============================================================================
brand_b_skus = ["LUM-LAMP-01", "LUM-VASE-02", "LUM-THRW-03", "LUM-CUSH-04"]

# ERR-04: Storage Floor Test
# TX-DAL: 31 daily Pallet_Storage rows summing to 1,446 pallet-days (1,446 * $0.65 = $939.90 < $1,200 floor)
tx_pallet_counts = [47] * 20 + [46] * 11
# PA-LAN: 31 daily Pallet_Storage rows summing to 2,200 pallet-days (2,200 * $0.65 = $1,430.00 > $1,200 floor)
pa_pallet_counts = [71] * 30 + [70] * 1

for idx, d in enumerate(OCT_DAYS):
    add_row(d, "BRAND_B", "TX-DAL", "N/A", "B2B", "Pallet_Storage", "LOC-PLT-B", tx_pallet_counts[idx], "pallet_day", "INVENTORY_SNAPSHOT")
    add_row(d, "BRAND_B", "PA-LAN", "N/A", "B2B", "Pallet_Storage", "LOC-PLT-B", pa_pallet_counts[idx], "pallet_day", "INVENTORY_SNAPSHOT")

# ERR-06: 12 normal B2B_Pallet_Receiving rows + 1 corrupted UOM row (240 units instead of 10 pallets)
for i in range(12):
    wh = "PA-LAN" if i % 2 == 0 else "TX-DAL"
    add_row(
        event_date=OCT_DAYS[(i * 2) % 31],
        client_id="BRAND_B",
        warehouse_code=wh,
        order_id=f"ASN-B-{200 + i}",
        channel="B2B",
        activity_type="B2B_Pallet_Receiving",
        sku_id=random.choice(brand_b_skus),
        quantity=random.randint(4, 15),
        unit_of_measure="pallet",
        source_system="WMS_SCAN",
    )

# Corrupted UOM anomaly row in TX-DAL
add_row(
    event_date="2026-10-18",
    client_id="BRAND_B",
    warehouse_code="TX-DAL",
    order_id="ASN-B-999",
    channel="B2B",
    activity_type="B2B_Pallet_Receiving",
    sku_id="LUM-LAMP-01",
    quantity=240,
    unit_of_measure="unit",
    source_system="MANUAL_OPS_LOG",
)

# Pick_Pack_Base + Corrugated_Box_LG for BRAND_B (110 orders)
for i in range(110):
    wh = "PA-LAN" if i % 2 == 0 else "TX-DAL"
    ev_date = random.choice(OCT_DAYS)
    ord_id = f"ORD-B-{30000 + i}"
    sku = random.choice(brand_b_skus)
    add_row(ev_date, "BRAND_B", wh, ord_id, "D2C", "Pick_Pack_Base", sku, 1, "order", "WMS_SCAN")
    add_row(ev_date, "BRAND_B", wh, ord_id, "D2C", "Corrugated_Box_LG", "SUP-BOX-LG", 1, "box", "WMS_SCAN")

# Custom_Kitting_VAS (60 events)
for i in range(60):
    wh = "PA-LAN" if i % 2 == 0 else "TX-DAL"
    add_row(
        event_date=random.choice(OCT_DAYS),
        client_id="BRAND_B",
        warehouse_code=wh,
        order_id=f"KIT-B-{4000 + i}",
        channel="B2B",
        activity_type="Custom_Kitting_VAS",
        sku_id="LUM-BUNDLE-01",
        quantity=random.randint(5, 20),
        unit_of_measure="kit",
        source_system="WMS_SCAN",
    )

# Monthly flat fees on 2026-10-31
add_row("2026-10-31", "BRAND_B", "PA-LAN", "N/A", "B2B", "Dedicated_AM_Retainer", "FEE-AM-B", 1, "flat_month", "MANUAL_OPS_LOG")
add_row("2026-10-31", "BRAND_B", "PA-LAN", "N/A", "B2B", "WMS_Portal_Access", "FEE-IT-B", 1, "flat_month", "MANUAL_OPS_LOG")


# ==============================================================================
# 3. BRAND_C (TerraBrew Coffee - TX-DAL & NV-LAS)
# ==============================================================================
brand_c_skus = ["TBC-RST-DRK", "TBC-RST-MED", "TBC-ESP-BLD", "TBC-DCF-COL"]

# ERR-07: 420 unpriced Custom_Promo_Sticker events (250 in TX-DAL, 170 in NV-LAS)
for i in range(420):
    wh = "TX-DAL" if i < 250 else "NV-LAS"
    add_row(
        event_date=random.choice(OCT_DAYS),
        client_id="BRAND_C",
        warehouse_code=wh,
        order_id=f"SUB-C-{50000 + i}",
        channel="D2C",
        activity_type="Custom_Promo_Sticker",
        sku_id="MKT-STICKER-Q4",
        quantity=1,
        unit_of_measure="unit",
        source_system="MANUAL_OPS_LOG",
    )

# Subscription_Kitting + Box_SM / Box_MD (160 subscription shipments)
for i in range(160):
    wh = "TX-DAL" if i % 2 == 0 else "NV-LAS"
    ev_date = random.choice(OCT_DAYS)
    ord_id = f"SUB-C-{60000 + i}"
    sku = random.choice(brand_c_skus)
    add_row(ev_date, "BRAND_C", wh, ord_id, "D2C", "Subscription_Kitting", sku, 1, "kit", "WMS_SCAN")
    if i % 2 == 0:
        add_row(ev_date, "BRAND_C", wh, ord_id, "D2C", "Corrugated_Box_SM", "SUP-BOX-SM", 1, "box", "WMS_SCAN")
    else:
        add_row(ev_date, "BRAND_C", wh, ord_id, "D2C", "Corrugated_Box_MD", "SUP-BOX-MD", 1, "box", "WMS_SCAN")

# Pallet_Storage for BRAND_C (above $500 minimum: 31 days x 35 pallets = 1,085 pallet-days * $0.60 = $651.00 per WH)
for d in OCT_DAYS:
    add_row(d, "BRAND_C", "TX-DAL", "N/A", "D2C", "Pallet_Storage", "LOC-PLT-C", 35, "pallet_day", "INVENTORY_SNAPSHOT")
    add_row(d, "BRAND_C", "NV-LAS", "N/A", "D2C", "Pallet_Storage", "LOC-PLT-C", 35, "pallet_day", "INVENTORY_SNAPSHOT")

# Monthly flat fees on 2026-10-31
add_row("2026-10-31", "BRAND_C", "TX-DAL", "N/A", "D2C", "Dedicated_AM_Retainer", "FEE-AM-C", 1, "flat_month", "MANUAL_OPS_LOG")
add_row("2026-10-31", "BRAND_C", "TX-DAL", "N/A", "D2C", "EDI_API_Integration_Fee", "FEE-IT-C", 1, "flat_month", "MANUAL_OPS_LOG")

# Sort chronologically while preserving deterministic order
rows.sort(key=lambda r: (r["event_date"], r["client_id"], r["event_id"]))

with open(OUTPUT_PATH, mode="w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
    writer.writeheader()
    writer.writerows(rows)

print(f"Generated {len(rows)} rows in {OUTPUT_PATH}")
