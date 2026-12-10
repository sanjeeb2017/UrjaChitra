# Analytics implementation and model pipeline

Dashboards consume supplied gold and `ml_interval_forecast` outputs. They do not train models during HTTP requests. `backend/app/analytics.py` provides executable dependency-free seasonal baseline, error metrics, missing-readings/voltage/spike rules and simple effective-rate bill reference. These functions are unit tested; they are reference implementations, not validated utility models.

## Scheduled Databricks pipeline

1. Validate meter/date/slot uniqueness, interval units, negative values, phase voltage coverage and 96-slot completeness. Preserve nulls and quality flags. Separate outage periods from missing telemetry. Never use withheld targets as training labels.
2. Build calendar/slot/day-of-week/month/holiday/seasonal features from local utility time. Respect `data_split`, `is_target_withheld`, and a fixed forecast origin.
3. Use only historical `lag_1d`, `lag_7d`, `lag_14d`, `lag_28d`, slot rolling mean/std/max, rolling seven-day daily usage and peak share, previous-day events/outages, tariff and sanctioned load. Prefer the supplied `feature_interval_forecast` feature table after validating its point-in-time lineage. No future meter events or future realised billing amounts may enter features.
4. Baseline: exact 28-day same-slot value, then available 7/14/21-day same-slot mean. Return missing when history is insufficient rather than inventing a forecast. Batch-generate 96 next-day intervals per meter. Aggregate interval forecasts to next-day demand and sum remaining days plus observed month-to-date readings for monthly estimates.
5. Challenger: LightGBM/XGBoost regression with calendar, lag and rolling features, categorical tariff/segment encodings. Fit transformations on training data only; group validation by meter and use rolling chronological folds. Compare to seasonal baseline by meter/segment/feeder. Optional Prophet on aggregate daily series for interpretable seasonal effects.
6. Evaluate MAE, RMSE, WAPE, and MAPE only where actual is nonzero. Report the missing/zero exclusions and coverage. Prefer WAPE on sparse meters; zeros make MAPE unstable. Use `ml_model_eval_metrics` for model/baseline comparison, scope, segment, n_intervals and eval_window. Do not infer confidence bands from MAE without calibration; use held-out residual quantiles/conformal intervals.
7. Register versioned models and feature metadata in MLflow. Scheduled scoring writes dictionary-defined forecast columns plus model_run_id/scored_at. Validate one current row per meter/interval before promotion; if multiple model runs coexist, introduce a curated latest-run serving view with a dictionary update before changing fixed application SQL.
8. Aggregate profile predictions, bill risk, explanations, anomaly summaries and response opportunities into consumer 360. Monitor input drift, coverage, missing intervals, forecast bias, model age and alert review outcomes. A reviewed promotion gate and rollback model protect live service quality.

## Bills

Prefer actual billed net units and amount; derive an effective rate only when units are positive and rate history is usable. The reference bill calculator is `forecast_kwh × effective_rate + explicit_fixed_charge`. Production needs actual slab boundaries, taxes, fixed/demand charges, billing period dates and time-of-use rates. Report a range after calibration. Bill shock should compare like-for-like cycle duration and rate regimes; avoid classifying a tariff revision as behavioural change.

## Anomalies

Reference rules flag missing unique slots, robust high-load outliers (median plus six median absolute deviations with a minimum absolute threshold), and phase voltage outside illustrative 207–253 V bounds. Those bounds must be approved for the actual network. A spike rule on a single daily curve is only a diagnostic baseline: seasonally expected evening peaks can otherwise trigger false positives.

Production seasonal residual detection: compare observed load to same-slot weekday/weekend expectation; require a minimum absolute and relative residual, persistence across adjacent intervals, sufficient history, and good meter quality. Night usage: compare midnight–05:00 aggregate and baseload fraction against the meter's own historical nights. Shape change: normalise daily load curves then compare cosine distance/cluster residuals to historical peers. Missing readings: expected slot coverage after a telemetry lateness watermark; outage overlaps are a separate classification. Meter events: correlate supplied daily event counts/outages with quality flags; source lacks exact event codes, so do not claim tampering or safety diagnoses.

Isolation Forest can flag multivariate residual/voltage/variability outliers after robust scaling; retain rule explanations and known event suppression. Evaluate precision/recall on reviewed cases, or reviewed-alert rate when labels are sparse. Deduplicate repeated incidents and retain source/model version and review status.

## Segments and demand response

Fit K-means/hierarchical clusters on normalised 96-slot profiles plus baseload share, night share, evening/peak share, weekday/weekend ratio and coefficient of variation. Standardise within training folds and assess stability across months. Assign business names after inspecting centroids: High baseload, Evening-peaking, Low-usage, High-variability. Demand-response eligibility is a separate attribute, not necessarily a mutually exclusive cluster. Score sustained peak share, flexible energy, contracted capacity and reliability; never infer appliance-level flexibility without supporting evidence. The application serves the supplied segment/opportunity outputs rather than recomputing them on the client.

## Explainability

Explain drivers as “recent daily use versus the prior 28-day baseline”, “higher evening share”, “more overnight load”, “coverage gaps”, “rate change”, or “outage overlap”. Distinguish correlation from cause; do not identify an appliance without appliance evidence. If deploying a regression model, convert stable SHAP driver groups to reviewed templates, with units and comparison period. LLMs may rephrase scoped facts but must not invent measurements, savings, model confidence or executed operational actions.
