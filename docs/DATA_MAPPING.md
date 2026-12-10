# Authoritative table-to-feature mapping

Source inspected before SQL: `hackathon_data_dictionary.csv` (schema `hackathon.gold`). Original names are preserved. `meter_code` is the interval/feature join key; billing joins through `contract_account_code`. Meter/account mappings come from the consumer dimension or consumer 360 serving record.

| Supplied table | Columns used / relevant | App feature |
| --- | --- | --- |
| `gold_dim_consumer` | `meter_code`, `contract_account_code`, `tariff_category`, `contract_load`, `sanctioned_load_kw`, `section`, `sub_division`, `division`, `transformer_name`, `feeder_name` | Authoritative identity mapping/geography; serving UI reads their copies in consumer 360 |
| `gold_meter_interval_consumption` | `interval_start_ts`, `kwh_import`, `v_r`, `v_y`, `v_b`, `is_target_withheld`, `usage_date` | 15-minute usage, phase voltage, peak interval kW; withheld targets excluded |
| `gold_consumer_daily_consumption` | `usage_date`, `daily_kwh`, `max_kwh_15min`, `n_intervals` | Fixed reference daily query; current UI aggregates requested intervals |
| `gold_consumer_monthly_consumption` | `usage_month`, `monthly_kwh`, `avg_daily_kwh`, `n_days`, `avg_peak_share_pct` | Monthly baseline/reference pipeline input; not queried by current UI |
| `gold_outage` | `outage_start_ts`, `restoration_ts`, `outage_minutes`, `outage_date` | Meter outages in selected period |
| `gold_meter_event_daily` | `event_date`, `event_occurrences`, `distinct_event_types` | Event counts; detailed event codes not supplied |
| `gold_billing_monthly` | `posting_month`, `net_units_kwh`, `net_billed_amount`, `contract_account_code` | Bill history / summary, observed effective rates |
| `gold_system_demand_15min` | `interval_start_ts`, `system_kwh_15min`, `reporting_meters`, `usage_date` | Network demand; kWh per interval × 4 yields average interval kW |
| `gold_demand_response_opportunity` | `meter_code`, `dr_opportunity_score`, `est_shiftable_kwh_per_day`, `avg_peak_share_pct` | Flexible-load candidate list |
| `gold_consumer_segmentation` | `segment_name`, `segment_description`, `night_share`, `evening_share`, `peak_window_share`, `weekend_ratio`, `cv_daily` | Segmentation reference; UI reads supplied segment in consumer 360 |
| `gold_anomaly_daily` | `usage_date`, `severity`, `explanation`, `recommended_action`, `top_bucket`, `actual_kwh`, `expected_kwh`, `is_anomaly` | Consumer alerts and recommended actions |
| `gold_consumer_360` | `expected_month_kwh`, `expected_next_day_kwh`, `expected_month_bill`, `rate_per_kwh`, `forecast_for_date`, `bill_shock_risk`, `usage_trend_ratio`, `recent7_avg_daily_kwh`, `prior28_avg_daily_kwh`, `last_anomaly_date`, `last_anomaly_severity`, `last_anomaly_explanation`, `primary_recommendation`, `anomaly_days_30d`, `dr_opportunity_score`, `est_shiftable_kwh_per_day` plus identity/geography/segment | Consumer overview, predictions, operator search/queue, explanations and feeder grouping |
| `feature_interval_forecast` | `lag_28d`, `lag_14d`, `lag_7d`, `lag_1d`, `slot_28d_mean`, `slot_28d_std`, `slot_28d_max`, `daily_kwh_prev`, `daily_kwh_roll7`, `daily_peak_roll7`, `peak_share_roll7`, `events_prev_day`, `outage_min_prev_day`, calendar/tariff/load flags, `data_split`, `is_target_withheld` | Leakage-safe ML feature design; not trained by the web server |
| `ml_interval_forecast` | `interval_start_ts`, `forecast_kwh`, `kwh_import`, `model_name`, `model_run_id`, `scored_at`, `usage_date` | Next-day interval forecast; actuals may be missing/withheld |
| `ml_model_eval_metrics` | `model_mae`, `model_rmse`, `model_wape`, `baseline_wape`, `n_intervals`, `scope`, `segment`, `eval_window`, `evaluated_at` | Reference model monitoring; future admin screen |

## Fixed prepared-query examples

These are executable constants in `backend/app/queries.py`. Catalog and schema are set on the JDBC connection, not interpolated into SQL.

```sql
SELECT interval_start_ts, kwh_import, v_r, v_y, v_b
FROM gold_meter_interval_consumption
WHERE meter_code = ? AND usage_date >= ? AND usage_date <= ?
  AND is_target_withheld = false
ORDER BY interval_start_ts
```

Bindings: `[authorised_meter, start_iso_date, end_iso_date]`.

```sql
SELECT posting_month, net_units_kwh, net_billed_amount
FROM gold_billing_monthly
WHERE contract_account_code = ?
ORDER BY posting_month DESC LIMIT 12
```

Binding: `[account_from_authorised_profile]`, never an unchecked client account ID.

```sql
SELECT usage_date, severity, explanation, recommended_action, top_bucket,
       actual_kwh, expected_kwh
FROM gold_anomaly_daily
WHERE meter_code = ? AND is_anomaly = true
  AND usage_date >= ? AND usage_date <= ?
ORDER BY usage_date DESC
```

```sql
SELECT interval_start_ts, forecast_kwh, kwh_import, model_name
FROM ml_interval_forecast
WHERE meter_code = ? AND usage_date = ?
ORDER BY interval_start_ts
```

## Data limitations and assumptions

- Live verification on 9 December 2026 confirms 1,100 consumer serving records and 12 gold tables. The dictionary-listed `feature_interval_forecast`, `ml_interval_forecast`, and `ml_model_eval_metrics` are absent from this schema. Profile-level forecast values remain available. Demo records remain synthetic. Names exist only for demo/registered users; the gold dictionary has no customer-name/email/phone fields.
- Time zone is Asia/Kolkata. Timestamp-without-time-zone source readings are assumed to be local utility time; confirm ingestion semantics before deployment. Zero is a real reading; null is missing. The latest observed data is 30 September 2026. The dashboard defaults to this date and explicitly labels historical readings; custom empty periods remain empty. Missing interval forecasts remain unavailable, with no generated substitute.
- Calendar month is an explicit billing-cycle proxy; actual cycle start/end are absent. Historical bill amounts are shown without invented paid/due status. Documents are unavailable; download is an informational text summary, never an invoice.
- Existing consumer 360 forecast estimates are served as provided. No confidence interval or calibrated risk probability is supplied. Refresh time is retrieval time, not source freshness; source model timestamp monitoring should be added for rollout.
- Daily comparison uses the day preceding the displayed source date. It must not be interpreted as a matched-time comparison for a partial day. Missing readings are not zero consumption. Some recent billing rows have null amounts; the assistant explicitly reports them as unavailable rather than zero.
- Tariff category and effective rate are available, but no complete tariff slab/time-of-use/tax schedule. Shifting kWh is not necessarily saving kWh or money. Monetary load-shift savings are deliberately unavailable. Demo bill formula uses a labelled illustrative ₹7.5/kWh plus ₹85 fixed charge.
- R-phase voltage is graphed if present. Other phase values are queried, ready for future phase selection. Direct power factor and detailed event codes are absent; kWh/kVAh can be used only after validating interval semantics and quality.
- No coordinates: feeder grouping replaces a geographic map. Feeder anomaly counts are summed anomaly-days, not unique current events. Operator “consumers with anomalies” counts records with a latest anomaly date, not unresolved alert count. Queue signal review labels are workflow prompts, not a source case status.
- Network next-day demand is a plainly labelled seasonal-naive daily reference, not an independently trained aggregate forecast. Supply coverage and observed-day completeness are important.
- Support tickets, app identities, consent and alert acknowledgements are application-owned records, not invented gold tables. No source password/reset/contact-verification service exists.

## Location demand chart

Operator Overview and Demand & Grid Insights include an observed-demand comparison by division, sub-division, or feeder. `/api/operator/location-demand` requires operator access and accepts a validated `group_by` plus an ISO `day`. Its fixed prepared SQL joins `gold_meter_interval_consumption.meter_code` to the documented one-row-per-meter `gold_dim_consumer` dimension. Missing geographic fields appear as Unassigned; sub-division and feeder grouping uses the geographic hierarchy to avoid merging repeated names in different areas.

Daily energy is the sum of non-null, non-withheld interval imports, in kWh. Location peak is the maximum of the location's coincident interval totals, multiplied by four to obtain kW. Peaks can occur at different times and must not be summed into a system peak. The tooltip/table exposes peak time, reporting-meter count, observed slots and reading coverage. Entirely silent meters are excluded, not treated as zero. The graph defaults to the latest source date, supports top 10/top 20/all locations and refreshes every 60 seconds. On 30 September 2026 the live query returned five divisions, 1,060 reporting meters and 56,087.76 kWh of observed imports.

## Roadmap

Production identity federation/MFA, verified meter linking, password reset delivery, managed transactional storage/audit history, pagination, connection pooling, model freshness and uncertainty monitoring, real tariffs, matched-time comparisons, and full language bundles come first. Future personas: Grid Planner, Admin and Field Technician.

Requested extensions: appliance disaggregation when appliance-labelled data is available; demand-response enrolment/incentives; outage notifications/restoration estimates; solar/net-metering insights using validated export data; prepaid balance/recharge reminders; energy-efficiency programme targeting; WhatsApp/SMS/voice integration; multilingual conversational assistant; emissions factors/carbon estimates and green recommendations; field technician meter-investigation workflow; admin roles/tariffs/thresholds/model monitoring/audit console.
