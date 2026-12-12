# 3PL Billing & Portal Migration Scenario Blueprint
**Billing Period:** October 1, 2026 – October 31, 2026 (`2026-10`)  
**Purpose:** Quick-reference master specification defining fulfillment centers, client profiles, active revenue streams, and deliberately planted contract/operational discrepancies for dataset generation, Excel reconciliation, and portal migration testing.

---

## 1. Fulfillment Center Network

| Warehouse Code | City, State | Time Zone | Primary Operations & Supported Clients |
| :--- | :--- | :--- | :--- |
| **`PA-LAN`** | Lancaster, PA | EST (`UTC-5`) | East Coast D2C parcel fulfillment & B2B pallet storage (`BRAND_A`, `BRAND_B`) |
| **`NV-LAS`** | Las Vegas, NV | PST (`UTC-8`) | West Coast D2C high-velocity parcel & subscription kitting (`BRAND_A`, `BRAND_C`) |
| **`TX-DAL`** | Dallas, TX | CST (`UTC-6`) | Central hub for B2B pallet receiving/storage & subscription assembly (`BRAND_B`, `BRAND_C`) |

---

## 2. Client Profiles & Active Billing Mechanics

### 2.1 `BRAND_A` — Apex Athletics (D2C Apparel)
* **Assigned Warehouses:** `PA-LAN`, `NV-LAS`
* **Operational Profile:** High-velocity D2C apparel fulfillment. Low average units per order, ships predominantly in poly mailers, minimal pallet storage.
* **Active Revenue Buckets:**
  * **Operations:** Base D2C order pick & pack + incremental extra-unit pick fee + RMA returns processing.
  * **Supplies:** Poly mailers (`poly_mailer`), thermal shipping labels.
  * **Account Management:** Flat monthly dedicated account management fee.
  * **IT Charges:** Monthly WMS/Order Portal access fee.
* **Planted Contract & Data Quirks (Test Cases):**
  1. **Mid-Month Rate Change (Overlapping Rule):** Negotiated a Q4 base pick-and-pack rate reduction from **`$2.50/order`** to **`$2.25/order`** effective **`2026-10-15`**. The raw rate card lacks an `effective_end_date` (`2026-10-14`) on the `$2.50` rule, and the legacy invoice erroneously billed `$2.50` for the entire month.
  2. **Extra-Unit Tier Boundary Gap:** Extra-unit pick tiers are defined for **`1–3 units`** and **`5+ units`**, leaving **`4 units`** undefined in the contract rate table.
  3. **Duplicate WMS Scan Events:** 5 D2C order pick events in `warehouse_activity_logs.csv` were ingested twice with identical `order_id` and timestamps, causing duplicate billing in the legacy invoice.

---

### 2.2 `BRAND_B` — Lumina Home (Mixed B2B & D2C Home Goods)
* **Assigned Warehouses:** `PA-LAN`, `TX-DAL`
* **Operational Profile:** Heavy bulk pallet storage, inbound B2B pallet receiving, outbound D2C corrugated box shipments, and custom Value-Added Services (VAS) kitting.
* **Active Revenue Buckets:**
  * **Operations:** Inbound B2B pallet receiving (`per_pallet`), D2C order pick & pack, custom VAS kitting (`per_kit`).
  * **Storage:** Daily pallet storage (`per_pallet_day`) subject to a contractual monthly minimum floor.
  * **Supplies:** Corrugated boxes (`box_md`, `box_lg`), dunnage/bubble wrap, shrink wrap/pallets.
  * **Account Management:** Flat monthly account management retainer.
  * **IT Charges:** Monthly WMS Portal access fee.
* **Planted Contract & Data Quirks (Test Cases):**
  1. **Unenforced Monthly Storage Minimum:** Contract mandates a **`$1,200.00/month`** storage minimum *per warehouse*. Actual October 2026 pallet storage usage in **`TX-DAL`** totals **`$940.00`**, testing whether the billing engine enforces the `$1,200.00` floor (`+$260.00` top-up) vs. the legacy system which underbilled at `$940.00`.
  2. **Duplicate IT Fee Rule:** Raw rate sheet contains two identical rows for `WMS Portal Access` (`$150.00/month`), causing the legacy invoice to double-bill `$300.00` instead of `$150.00`.
  3. **Unit-of-Measure (UOM) Ingestion Anomaly:** An inbound B2B receiving log in `TX-DAL` recorded **`240 units`** instead of **`10 pallets`** (24 units/pallet), requiring pre-billing UOM sanity validation to prevent severe overbilling.

---

### 2.3 `BRAND_C` — TerraBrew Coffee (Subscription Boxes)
* **Assigned Warehouses:** `TX-DAL`, `NV-LAS`
* **Operational Profile:** Monthly recurring subscription box assembly (kitting), multi-size corrugated box usage, and automated EDI/API order integration.
* **Active Revenue Buckets:**
  * **Operations:** Subscription box kitting/assembly (`per_kit`), D2C outbound fulfillment, manual VAS promo sticker application.
  * **Storage:** Shelving/bin storage (`per_bin_day`) and reserve pallet storage.
  * **Supplies:** Small and medium corrugated boxes (`box_sm`, `box_md`).
  * **Account Management:** Flat monthly account management fee.
  * **IT Charges:** Monthly EDI/API integration & maintenance fee.
* **Planted Contract & Data Quirks (Test Cases):**
  1. **Unpriced Operational Activity (Revenue Leakage):** Warehouse staff logged **`420` `Custom_Promo_Sticker`** VAS events in October across `TX-DAL` and `NV-LAS`, but Account Management never added a corresponding rate rule to the contract rate card—resulting in `$0.00` billed on the legacy invoice and requiring escalation before portal migration.

---

## 3. Master Discrepancy & Test Matrix Summary

| Test ID | Client | Warehouse | Revenue Bucket | Discrepancy / Edge Case | Expected Reconciliation Impact |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`ERR-01`** | `BRAND_A` | `PA-LAN`, `NV-LAS` | `Operations` | Stale `$2.50` rate applied Oct 15–31 instead of `$2.25` | **Overbilled** (Client credit due) |
| **`ERR-02`** | `BRAND_A` | `PA-LAN`, `NV-LAS` | `Operations` | Extra-unit tier gap at `quantity = 4` (`1–3` vs. `5+`) | **Rule Ambiguity** (Escalate & patch rule) |
| **`ERR-03`** | `BRAND_A` | `PA-LAN` | `Operations` | 5 duplicate `WMS_SCAN` order pick events billed twice | **Overbilled** (Dedup in activity QA) |
| **`ERR-04`** | `BRAND_B` | `TX-DAL` | `Storage` | `$940` actual storage billed instead of `$1,200` minimum | **Underbilled** (`+$260` revenue recovery) |
| **`ERR-05`** | `BRAND_B` | `PA-LAN`, `TX-DAL` | `IT_Charges` | Duplicate `$150` WMS Portal fee rule billed twice | **Overbilled** (`-$150` per duplicate) |
| **`ERR-06`** | `BRAND_B` | `TX-DAL` | `Operations` | B2B receiving logged as `240 units` instead of `10 pallets` | **Data Anomaly** (UOM conversion flag) |
| **`ERR-07`** | `BRAND_C` | `TX-DAL`, `NV-LAS` | `Operations` | `420` `Custom_Promo_Sticker` events with no contract rate | **Underbilled** (Unpriced VAS escalation) |
