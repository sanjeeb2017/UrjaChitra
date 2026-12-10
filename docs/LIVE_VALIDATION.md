# Live validation — 9 December 2026

Result: **passed** with the updated local OAuth secret. The secret is stored in the ignored `.env` and is not included in this report.

- Databricks OAuth `sql` scope: token issuance succeeded.
- Warehouse connection: `hackathon.gold` verified using the native Databricks SQL connector.
- Consumer serving population: 1,100 records.
- Observed system profile: 96 intervals; demand-response list: 50 candidates.
- Production TypeScript/Vite build: passed. A non-blocking chart bundle-size warning remains.
- Backend regression tests: 14 passed.
- Live Playwright end-to-end test: passed in approximately 1.7 minutes.

The browser test covered consumer authentication, actual consumption charts, billing history, alert display, a grounded billing-assistant reply, support-ticket creation, denied cross-account/operator access, operator authentication, risk filters, Consumer 360 drilldown, demand/grid insights and mobile horizontal-overflow checks. No browser JavaScript errors were recorded. Temporary validation users, sessions and tickets were removed after the test. Warehouse operations were read-only.

## Source-data findings handled by the application

The latest actual interval/system readings are **30 September 2026**. Default usage views use that date and explicitly label historical readings. Retrieving data from the live warehouse does not mean the measurements are from today.

`ml_interval_forecast`, `feature_interval_forecast` and `ml_model_eval_metrics` are absent from the configured gold schema. Interval forecast charts remain unavailable; supplied consumer 360 estimates are retained with their forecast source date. No synthetic readings or forecasts are substituted in live mode.

Some recent billing rows contain null amounts. The assistant reports those amounts as unavailable, not zero. Source bill-risk labels are mapped to the operator filter vocabulary. A redundant operator refresh was removed. A transient connection-reset failure prompted a single bounded transport retry; authentication and SQL errors still fail closed.

## Access

The application is served at `http://127.0.0.1:8000`. A separate live operator account, `operator@urjachitra.local`, has been provisioned at the user's request. Its generated password was supplied in the conversation and is stored only as a salted scrypt hash in the application database. Demo identities remain separate. No permanent live consumer-to-meter ownership binding was assumed.

Rerun connectivity with `python -m backend.check_databricks`. Rerun the live browser validation with `python -m backend.live_e2e` while the application is running.
