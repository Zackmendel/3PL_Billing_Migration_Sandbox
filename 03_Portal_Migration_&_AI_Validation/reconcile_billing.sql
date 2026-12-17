-- =============================================================================
-- 3PL Billing Reconciliation & Portal Migration Audit Script
-- Billing Period: October 2026 (2026-10-01 to 2026-10-31)
-- Purpose: Deduplicate WMS activity logs, enforce UOM conversions, match
--          active contract rate cards via inclusive date windows & warehouse
--          fallback priority, apply monthly minimum floors, and classify
--          variances against legacy October 2026 invoices.
-- =============================================================================

WITH deduplicated_activity AS (
    SELECT
        event_id,
        CAST(event_date AS DATE) AS event_date,
        client_id,
        warehouse_code,
        order_id,
        channel,
        activity_type,
        sku_id,
        quantity,
        unit_of_measure,
        source_system,
        ROW_NUMBER() OVER (
            PARTITION BY
                event_date,
                client_id,
                warehouse_code,
                order_id,
                activity_type,
                sku_id,
                quantity,
                unit_of_measure
            ORDER BY event_id
        ) AS scan_rn
    FROM warehouse_activity_logs
),

cleaned_activity AS (
    -- Keep first scan per unique event and normalize B2B receiving UOM (24 units = 1 pallet)
    SELECT
        event_id,
        event_date,
        client_id,
        warehouse_code,
        order_id,
        channel,
        activity_type,
        sku_id,
        CASE
            WHEN activity_type = 'B2B_Pallet_Receiving'
             AND LOWER(unit_of_measure) IN ('unit', 'units')
                THEN quantity / 24.0
            ELSE CAST(quantity AS NUMERIC)
        END AS clean_qty,
        CASE
            WHEN activity_type = 'B2B_Pallet_Receiving'
             AND LOWER(unit_of_measure) IN ('unit', 'units')
                THEN 'pallet'
            ELSE unit_of_measure
        END AS clean_uom,
        source_system
    FROM deduplicated_activity
    WHERE scan_rn = 1
),

rate_matched_candidates AS (
    -- Match each cleaned event to active portal rate rules using inclusive date windows
    -- and warehouse-specific priority (10) over brand-wide 'ALL' fallback (20)
    SELECT
        a.event_id,
        a.event_date,
        a.client_id,
        a.warehouse_code,
        a.activity_type,
        a.clean_qty,
        r.portal_rule_id,
        r.revenue_bucket,
        r.rate_usd,
        r.minimum_monthly_charge_usd,
        r.priority,
        ROW_NUMBER() OVER (
            PARTITION BY a.event_id
            ORDER BY r.priority ASC, r.effective_start DESC
        ) AS rule_rank
    FROM cleaned_activity a
    LEFT JOIN portal_rate_rules r
        ON a.client_id = r.client_id
       AND a.activity_type = r.activity_type
       AND (r.warehouse_scope = a.warehouse_code OR r.warehouse_scope = 'ALL')
       AND a.event_date BETWEEN r.effective_start
                            AND COALESCE(r.effective_end, DATE '9999-12-31')
       AND a.clean_qty BETWEEN r.min_qty AND r.max_qty
),

rate_matched AS (
    SELECT
        event_id,
        event_date,
        client_id,
        warehouse_code,
        COALESCE(revenue_bucket, 'UNMAPPED') AS revenue_bucket,
        activity_type,
        clean_qty,
        portal_rule_id,
        rate_usd,
        COALESCE(minimum_monthly_charge_usd, 0.00) AS minimum_monthly_charge_usd,
        CASE
            WHEN rate_usd IS NULL THEN 0.00
            ELSE clean_qty * rate_usd
        END AS line_charge
    FROM rate_matched_candidates
    WHERE rule_rank = 1
),

expected_billing AS (
    -- Enforce contractual monthly minimum floors (e.g. BRAND_B TX-DAL $1,200 storage floor)
    SELECT
        client_id,
        warehouse_code,
        revenue_bucket,
        activity_type,
        COUNT(*) AS event_count,
        SUM(clean_qty) AS clean_quantity,
        SUM(CASE WHEN portal_rule_id IS NULL THEN 1 ELSE 0 END) AS unpriced_event_count,
        ROUND(SUM(line_charge), 2) AS raw_usage_usd,
        MAX(minimum_monthly_charge_usd) AS minimum_charge_usd,
        ROUND(
            GREATEST(SUM(line_charge), MAX(minimum_monthly_charge_usd)),
            2
        ) AS expected_contract_usd
    FROM rate_matched
    GROUP BY
        client_id,
        warehouse_code,
        revenue_bucket,
        activity_type
),

legacy_billed AS (
    SELECT
        client_id,
        warehouse_code,
        revenue_bucket,
        activity_type,
        SUM(billed_quantity) AS legacy_billed_qty,
        ROUND(SUM(billed_amount_usd), 2) AS legacy_billed_usd
    FROM legacy_invoices_oct2026
    GROUP BY
        client_id,
        warehouse_code,
        revenue_bucket,
        activity_type
),

reconciliation AS (
    SELECT
        COALESCE(e.client_id, l.client_id) AS client_id,
        COALESCE(e.warehouse_code, l.warehouse_code) AS warehouse_code,
        COALESCE(e.revenue_bucket, l.revenue_bucket) AS revenue_bucket,
        COALESCE(e.activity_type, l.activity_type) AS activity_type,
        COALESCE(e.clean_quantity, 0) AS clean_quantity,
        COALESCE(l.legacy_billed_qty, 0) AS legacy_billed_qty,
        COALESCE(e.expected_contract_usd, 0.00) AS expected_contract_usd,
        COALESCE(l.legacy_billed_usd, 0.00) AS legacy_billed_usd,
        ROUND(
            COALESCE(l.legacy_billed_usd, 0.00) - COALESCE(e.expected_contract_usd, 0.00),
            2
        ) AS variance_usd,
        CASE
            WHEN COALESCE(e.unpriced_event_count, 0) > 0
                THEN 'UNPRICED_CONTRACT_GAP'
            WHEN ABS(COALESCE(l.legacy_billed_usd, 0.00) - COALESCE(e.expected_contract_usd, 0.00)) <= 0.01
                THEN 'MATCHED'
            WHEN COALESCE(l.legacy_billed_usd, 0.00) > COALESCE(e.expected_contract_usd, 0.00)
                THEN 'OVERBILLED_CLIENT_CREDIT'
            ELSE 'UNDERBILLED_REVENUE_RECOVERY'
        END AS variance_classification
    FROM expected_billing e
    FULL OUTER JOIN legacy_billed l
        ON e.client_id = l.client_id
       AND e.warehouse_code = l.warehouse_code
       AND e.activity_type = l.activity_type
)

SELECT
    client_id,
    warehouse_code,
    revenue_bucket,
    activity_type,
    clean_quantity,
    legacy_billed_qty,
    expected_contract_usd,
    legacy_billed_usd,
    variance_usd,
    variance_classification
FROM reconciliation
ORDER BY
    client_id,
    warehouse_code,
    revenue_bucket,
    activity_type;
