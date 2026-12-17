# 3PL Billing Logic Inventory & Portal Migration QA Protocol

**Migration Batch:** `OCT_2026_SANDBOX` | **Clients:** `BRAND_A` (Apex Athletics), `BRAND_B` (Lumina Home), `BRAND_C` (TerraBrew Coffee)  
**Fulfillment Network:** `PA-LAN` (EST), `NV-LAS` (PST), `TX-DAL` (CST) | **Audience:** Billing Coordinators, Finance Controllers, Account Management

---

## 1. Billing Logic Inventory

This table is the single source of truth mapping all 14 active billable activities across the 5 revenue buckets to their upstream source systems, governing contract clauses, and known migration edge cases.

| Revenue Bucket | Billable Activity | Measurement Unit | Source System / Table | Governing Contract Clause | Known Edge Cases / Migration Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Operations** | `Pick_Pack_Base` | `per_order` | `WMS_SCAN` (`warehouse_activity_logs`) | MSA-A §3.1, AMD-A4 §1.1, MSA-B §3.2 | Mid-month Q4 rate cut (`$2.50` → `$2.25` eff. `2026-10-15`) for `BRAND_A`; `R-001`/`R-003` closed `2026-10-14` (`ERR-01`); 5 duplicate scans suppressed (`ERR-03`) |
| **Operations** | `Pick_Extra_Unit` | `per_extra_unit` | `WMS_SCAN` (`warehouse_activity_logs`) | MSA-A §3.2 | Tier gap at `qty = 4` (`1–3` vs `5+`); patched to `4+` in sandbox (`R-005+R-006`), pending AM written addendum (`ERR-02`) |
| **Operations** | `Returns_Processing` | `per_order` | `WMS_SCAN` (`warehouse_activity_logs`) | MSA-A §3.4 | Standard RMA inspection & restock (`$3.00/order`) across `ALL` warehouses |
| **Operations** | `B2B_Pallet_Receiving` | `per_pallet` | `MANUAL_OPS_LOG` / `WMS_SCAN` | MSA-B §3.1 | UOM ingestion anomaly in `TX-DAL`: `240 units` logged instead of `10 pallets` (`24 units/pallet`) (`ERR-06`) |
| **Operations** | `Custom_Kitting_VAS` | `per_kit` | `MANUAL_OPS_LOG` / `WMS_SCAN` | MSA-B §3.5 | Value-added bundle assembly (`$1.75/kit`) across `ALL` warehouses |
| **Operations** | `Subscription_Kitting` | `per_kit` | `WMS_SCAN` (`warehouse_activity_logs`) | MSA-C §3.1 | Monthly coffee subscription box assembly (`$1.20/kit`) across `ALL` warehouses |
| **Operations** | `Custom_Promo_Sticker` | `per_unit` | `MANUAL_OPS_LOG` | **None (Contract Gap)** | 420 events logged for `BRAND_C` (`TX-DAL`/`NV-LAS`) at `$0.00` rate; quarantined & escalated to AM (`ERR-07`) |
| **Storage** | `Pallet_Storage` | `per_pallet_day` | `INVENTORY_SNAPSHOT` | MSA-B §4.2, MSA-C §4.1 | Per-warehouse monthly minimum floor: `$1,200` (`BRAND_B` — `TX-DAL` actual `$940` requires `+$260` top-up, `ERR-04`); `$500` (`BRAND_C`) |
| **Storage** | `Bin_Storage` | `per_bin_day` | `INVENTORY_SNAPSHOT` | MSA-A §4.1 | Daily apparel bin storage (`$0.18/bin-day`) across `ALL` warehouses; no minimum floor |
| **Supplies** | `Poly_Mailer` | `per_mailer` | `WMS_SCAN` (`warehouse_activity_logs`) | MSA-A §5.1 | 1:1 consumption mapping to outbound D2C apparel orders (`$0.28/mailer`) |
| **Supplies** | `Corrugated_Box_SM` / `MD` / `LG` | `per_box` | `WMS_SCAN` (`warehouse_activity_logs`) | MSA-B §5.1, MSA-C §5.1–5.2 | 1:1 consumption mapping to outbound parcel shipments (`SM $0.65`, `MD $0.95`, `LG $1.45`) |
| **Account_Mgmt** | `Dedicated_AM_Retainer` | `flat_monthly` | Billing Schedule | MSA-A §6.1, MSA-B §6.1, MSA-C §6.1 | Recurring monthly retainer (`BRAND_A $750`, `BRAND_B $1,000`, `BRAND_C $600`) billed at month-end close |
| **IT_Charges** | `WMS_Portal_Access` | `flat_monthly` | Billing Schedule | MSA-A §7.1, MSA-B §7.1 | `$150/month`; duplicate rule `R-020` deprecated for `BRAND_B` to prevent `$300` double-billing (`ERR-05`) |
| **IT_Charges** | `EDI_API_Integration_Fee` | `flat_monthly` | Billing Schedule | MSA-C §7.2 | Recurring monthly subscription platform EDI sync fee (`$250/month`) |

---

## 2. Pre- & Post-Migration QA Testing Protocol

Cutover from the legacy billing engine to the new portal follows a strict 3-phase governance gate. No blind cutovers are permitted.

### Phase 1: Pre-Migration Data Hygiene & Rule Sign-Off
* [ ] **Rate Card Deduplication:** Enforce unique composite key on `(client_id, warehouse_code, activity_type, effective_start_date)` and deprecate exact duplicates (e.g., `R-020`).
* [ ] **Date-Window Closure:** Populate `effective_end_date` on all superseded rules (`R-001` and `R-003` closed on `2026-10-14` prior to `2026-10-15` Q4 rate reduction) and verify inclusive `BETWEEN` matching.
* [ ] **Commercial Escalation & Sign-Off:** Obtain written sign-off from **Account Management** and **Finance** on open contract ambiguities—specifically `ERR-02` (`BRAND_A` 4-unit tier boundary) and `ERR-07` (`BRAND_C` 420 unpriced `Custom_Promo_Sticker` events)—prior to production import.
* [ ] **Ingestion Guardrails:** Confirm automated UOM sanity checks (`B2B_Pallet_Receiving` unit-to-pallet conversion) and duplicate scan idempotency keys (`order_id + activity_type`) are active in the WMS ingestion pipeline.

### Phase 2: Parallel Run / User Acceptance Testing (UAT)
* [ ] **Full Historical Parallel Run:** Execute 1 complete billing cycle (**October 2026**, ~3,475 events across `PA-LAN`, `NV-LAS`, and `TX-DAL`) through the new portal rules engine using `portal_rate_rules.json` and `portal_test_fixtures.csv`.
* [ ] **Line-by-Line Reconciliation:** Reconcile simulated portal output against both `legacy_invoices_oct2026.csv` and the validated Excel `04_Invoice_Reconciliation` baseline (`Expected_Contract_USD`).
* [ ] **Regression Test Suite (`TC-PORTAL-01` – `TC-PORTAL-07`):** Pass all 7 deterministic test cases:
  * `TC-PORTAL-01` (`ERR-01`): Mid-month rate cutoff on `2026-10-14` vs. `2026-10-15` (`BRAND_A` `Pick_Pack_Base`).
  * `TC-PORTAL-02` (`ERR-02`): Extra-unit tier boundary coverage at `qty = 4` (`R-005+R-006`).
  * `TC-PORTAL-03` (`ERR-03`): Duplicate `WMS_SCAN` suppression (5 duplicate `BRAND_A` events).
  * `TC-PORTAL-04` (`ERR-04`): Per-warehouse monthly storage minimum floor (`BRAND_B` `TX-DAL` `$940` → `$1,200`).
  * `TC-PORTAL-05` (`ERR-05`): Duplicate IT fee suppression (`BRAND_B` `WMS_Portal_Access` `$150`, not `$300`).
  * `TC-PORTAL-06` (`ERR-06`): UOM conversion guardrail (`EVT-02384`: `240 units` → `10 pallets`).
  * `TC-PORTAL-07` (`ERR-07`): Unpriced activity quarantine & alert (`BRAND_C` 420 `Custom_Promo_Sticker` events).

### Phase 3: Go-Live Sign-Off & Month-End Close Readiness
* [ ] **Tolerance Threshold (Go / No-Go):** **`$0.00` variance** on rate calculation math and contractual minimum floors (automated `assert` tolerance `<= $0.01` for rounding). Any operational quantity adjustment (UOM override or credit memo) requires a documented audit trail.
* [ ] **Billing Team SOP Handoff:** Train Billing Coordinators on exception queues—specifically triaging quarantined unpriced activities (`UNPRICED_CONTRACT_GAP`) and flagged UOM anomalies before invoice generation.
* [ ] **Month-End Close Checklist:** Enforce Day-1 activity freeze, execute automated Python (`migrate_and_validate_rules.py`) and SQL (`reconcile_billing.sql`) reconciliation checks, secure Finance Controller sign-off, and archive the monthly reconciliation workbook.
