# Monthly billing downloads

In Bills & Forecast, each Billing Statements row has a View details button opening a popup. Earlier months offer Download PDF inside the popup; the latest available month is view-only, enforced by both the UI and API. The PDF contains the posting month, customer name and postal address, account/meter, billed usage and amount, available tariff details, for the selected month only. No other billing months are included.

Customers can save their own billing name and postal address above the table. Databricks does not supply a postal address. These details are stored atomically in ignored `customer_details/` JSON files, scoped by user and data mode (`BILLING_DETAILS_DIRECTORY` overrides the folder). Include this directory in local backups. Operator views use the uniquely registered customer's details; ambiguous or unregistered ownership leaves contact fields unavailable.

Downloads are authenticated and restricted to the customer's linked meter or authorized operators. Changes require CSRF verification. No warehouse records are modified. Missing values remain unavailable. PDFs are generated summaries, not original utility invoices; due dates, payment status and taxes are not fabricated.

Install backend requirements for ReportLab PDF generation. `BILL_FONT_PATH` may point to a TrueType font supporting the required customer-address characters.

Validation: `python -m pytest backend/tests -q`, frontend `npm run build`, and `python -m backend.live_e2e --spec bills.spec.ts` against the running live app. The live browser check removes its temporary accounts and saved contact details.
