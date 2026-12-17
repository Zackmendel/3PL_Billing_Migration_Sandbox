# AI Validation & Human-in-the-Loop Audit Log

**Project:** 3PL Billing Audit & Portal Migration Sandbox (`OCT_2026_SANDBOX`)  
**Scope:** Rate card migration (`portal_rate_rules.json`), WMS test fixture generation (`portal_test_fixtures.csv`), and automated billing reconciliation (`migrate_and_validate_rules.py`).

---

## 1. AI Acceleration
* **What was accelerated:** Used an LLM to scaffold the nested portal import schema (`portal_rate_rules.json`, v`1.0.0`)—including multi-tier pricing structures, warehouse scope priorities, and metadata fields—and to generate realistic synthetic October 2026 warehouse activity log distributions across all three fulfillment centers (`PA-LAN`, `NV-LAS`, `TX-DAL`) with deliberately planted contract and operational edge cases.
* **Impact:** Compressed initial schema design and multi-facility test data generation from hours of manual setup into minutes, allowing more time for audit verification and edge-case testing.

---

## 2. AI Error Caught & Corrected
* **Defect identified during review:** The initial AI-generated rate-matching function contained two subtle logic bugs:
  1. **Strict Warehouse Equality:** It matched rules using `warehouse_code == rule_warehouse` with no fallback for `"ALL"` wildcard rules—producing `0` matches across all brand-wide Storage, Supplies, Account Management, and IT rules.
  2. **Exclusive End-Date Boundary:** It evaluated `event_date < effective_end` instead of inclusive `<=`, silently dropping October 14 orders on `BRAND_A`'s `Pick_Pack_Base` rules (`R-001` / `R-003`) right before the October 15 rate reduction.
* **Correction applied:** Updated `match_rule()` in `migrate_and_validate_rules.py` (and the companion `reconcile_billing.sql`) to:
  * Match `r['warehouse_scope'] in (warehouse_code, 'ALL')` and sort candidates by `priority` (`10` for warehouse-specific, `20` for `ALL`).
  * Enforce inclusive date-window boundaries (`start <= event_date <= end` / `BETWEEN effective_start AND effective_end`).

---

## 3. Deterministic Guardrail Added
* **Guardrail implemented:** Added automated Python `assert` checks in `migrate_and_validate_rules.py` that execute on every run before any rule payload is approved for portal migration:
  * **Uniqueness:** `assert` zero duplicate `portal_rule_id` values.
  * **Date Integrity:** `assert` zero overlapping effective date windows for identical `(client_id, warehouse_scope, activity_type)` keys.
  * **Rate Sanity:** `assert` zero null or negative `rate_usd` values across all tiers.
  * **Financial Reconciliation:** Simulates October 2026 billing on cleaned activity logs using `portal_rate_rules.json` (including monthly minimum floors) and asserts that the simulated total matches the reconciled Excel `04_Invoice_Reconciliation` (`Expected_Contract_USD`) baseline within **`<= $0.01`**.
