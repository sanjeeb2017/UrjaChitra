"""Identifiers audited against hackathon_data_dictionary.csv. No dynamic SQL."""
PROFILE = "SELECT * FROM gold_consumer_360 WHERE meter_code = ?"
CONSUMERS = "SELECT * FROM gold_consumer_360 ORDER BY expected_month_kwh DESC LIMIT 1100"
INTERVALS = "SELECT interval_start_ts, kwh_import, v_r, v_y, v_b FROM gold_meter_interval_consumption WHERE meter_code = ? AND usage_date >= ? AND usage_date <= ? AND is_target_withheld = false ORDER BY interval_start_ts"
DAILY = "SELECT usage_date, daily_kwh, max_kwh_15min, n_intervals FROM gold_consumer_daily_consumption WHERE meter_code = ? AND usage_date >= ? AND usage_date <= ? ORDER BY usage_date"
BILLS = "SELECT posting_month, net_units_kwh, net_units_kvah, net_billed_amount, billing_uom, rate_category, supply_type, san_load_kw, billed_load FROM gold_billing_monthly WHERE contract_account_code = ? ORDER BY posting_month DESC LIMIT 12"
ANOMALIES = "SELECT usage_date, severity, explanation, recommended_action, top_bucket, actual_kwh, expected_kwh FROM gold_anomaly_daily WHERE meter_code = ? AND is_anomaly = true AND usage_date >= ? AND usage_date <= ? ORDER BY usage_date DESC"
FORECAST = "SELECT interval_start_ts, forecast_kwh, kwh_import, model_name FROM ml_interval_forecast WHERE meter_code = ? AND usage_date = ? ORDER BY interval_start_ts"
OUTAGES = "SELECT outage_start_ts, restoration_ts, outage_minutes FROM gold_outage WHERE meter_code = ? AND outage_date >= ? AND outage_date <= ? ORDER BY outage_start_ts DESC"
EVENTS = "SELECT event_date, event_occurrences, distinct_event_types FROM gold_meter_event_daily WHERE meter_code = ? AND event_date >= ? AND event_date <= ? ORDER BY event_date DESC"
SYSTEM = "SELECT interval_start_ts, system_kwh_15min, reporting_meters FROM gold_system_demand_15min WHERE usage_date = ? ORDER BY interval_start_ts"
DR = "SELECT meter_code, dr_opportunity_score, est_shiftable_kwh_per_day, avg_peak_share_pct FROM gold_demand_response_opportunity ORDER BY dr_opportunity_score DESC"
QUEUE_ALERTS = "SELECT meter_code, usage_date, severity, top_bucket, explanation, recommended_action FROM gold_anomaly_daily WHERE is_anomaly = true AND usage_date >= ? AND usage_date <= ? ORDER BY usage_date DESC"
LATEST_READING = "SELECT MAX(usage_date) AS latest_date FROM gold_meter_interval_consumption WHERE is_target_withheld = false"
AVAILABLE_TABLES = "SHOW TABLES"
NETWORK_OUTAGES = """
SELECT d.division, d.section, d.sub_division, d.feeder_name, d.transformer_name,
       o.outage_start_ts, o.restoration_ts
FROM gold_outage o LEFT JOIN gold_dim_consumer d ON o.meter_code = d.meter_code
WHERE o.outage_start_ts <= ? AND (o.outage_start_ts >= ? OR o.restoration_ts >= ?)
ORDER BY o.outage_start_ts DESC
"""
AREA_OUTAGES = """
SELECT o.outage_start_ts, o.restoration_ts, o.outage_minutes
FROM gold_outage o
JOIN gold_dim_consumer d ON o.meter_code = d.meter_code
JOIN gold_dim_consumer target ON target.meter_code = ?
WHERE (o.meter_code = target.meter_code OR
 (target.feeder_name IS NOT NULL AND TRIM(target.feeder_name) <> ''
 AND d.feeder_name = target.feeder_name
 AND d.division <=> target.division AND d.sub_division <=> target.sub_division))
AND o.outage_start_ts <= ?
AND (o.outage_start_ts >= ? OR o.restoration_ts >= ?)
ORDER BY o.outage_start_ts DESC
"""
LOCATION_DEMAND = """
WITH readings AS (
  SELECT CASE ?
    WHEN 'division' THEN COALESCE(d.division, 'Unassigned')
    WHEN 'sub_division' THEN CONCAT_WS(' / ', COALESCE(d.division, 'Unassigned'), COALESCE(d.sub_division, 'Unassigned'))
    ELSE CONCAT_WS(' / ', COALESCE(d.division, 'Unassigned'), COALESCE(d.sub_division, 'Unassigned'), COALESCE(d.feeder_name, 'Unassigned'))
    END AS location,
    c.meter_code, c.interval_start_ts, c.kwh_import
  FROM gold_meter_interval_consumption c
  LEFT JOIN gold_dim_consumer d ON c.meter_code = d.meter_code
  WHERE c.usage_date = ? AND c.is_target_withheld = false AND c.kwh_import IS NOT NULL
), slots AS (
  SELECT location, interval_start_ts, SUM(kwh_import) AS slot_kwh
  FROM readings GROUP BY location, interval_start_ts
), coverage AS (
  SELECT location, COUNT(DISTINCT meter_code) AS reporting_meters, COUNT(*) AS reading_count
  FROM readings GROUP BY location
)
SELECT s.location, SUM(s.slot_kwh) AS energy_kwh, MAX(s.slot_kwh) * 4 AS peak_kw,
       MAX_BY(s.interval_start_ts, s.slot_kwh) AS peak_at,
       COUNT(*) AS observed_slots, MAX(c.reporting_meters) AS reporting_meters,
       MAX(c.reading_count) AS reading_count
FROM slots s JOIN coverage c ON s.location = c.location
GROUP BY s.location ORDER BY energy_kwh DESC
"""

NETWORK_LOCATIONS = "SELECT DISTINCT division, sub_division, feeder_name, transformer_name FROM gold_dim_consumer ORDER BY division, sub_division, feeder_name, transformer_name"
NETWORK_DEMAND = """
SELECT c.interval_start_ts, SUM(c.kwh_import) AS system_kwh_15min,
       COUNT(DISTINCT c.meter_code) AS reporting_meters
FROM gold_meter_interval_consumption c
LEFT JOIN gold_dim_consumer d ON c.meter_code = d.meter_code
WHERE c.usage_date = ? AND c.is_target_withheld = false AND c.kwh_import IS NOT NULL
  AND (? IS NULL OR d.division = ?) AND (? IS NULL OR d.sub_division = ?) AND (? IS NULL OR d.feeder_name = ?)
GROUP BY c.interval_start_ts ORDER BY c.interval_start_ts
"""
