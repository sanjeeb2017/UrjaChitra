# Local ticket storage

Tickets now use local JSON files for the demonstration, in both live-data and sample-data modes. Authentication and sessions continue to use the existing local identity database. New tickets and status updates do **not** write to the SQLite tickets table or to Databricks.

Default folder, relative to the project root:

```text
ticket/
  customer-CODL1008-<stable-customer-key>/
    customer.json
    UC-<ticket-reference>.json
    UC-<another-reference>.json
```

Folder names use a sanitised meter identifier and a stable hash of the customer's identity. Names and emails do not become filesystem paths. Separate customers on the same demo meter receive separate folders.

`customer.json` contains the customer's application ID, name, email, phone, meter and account identifier when known. Each ticket JSON contains the reference, category, description, urgency, status, creation/update timestamps, customer snapshot, submitting actor, and status history. Passwords, session tokens and Databricks credentials are excluded. Operators creating a ticket for a uniquely registered meter owner use that customer's folder; if ownership is ambiguous or unregistered, the file retains meter/account context without guessing personal details.

The same files supply customer ticket history, the operator queue, open-ticket counts and status updates. Consumer access is filtered by authenticated owner ID. Records are also scoped by data mode so demo tickets do not appear in the live-data operator queue.

Recent ticket references and the support-desk confirmation link open a ticket-details window at `#ticket=<reference>`. It shows current status, request details and status history, with manual refresh and 30-second polling. Links can be reopened after a page reload; access is checked again through `GET /api/tickets/{reference}`. Other customers receive the same not-found response as a missing ticket. Creating a ticket updates the support desk and recent list without adding a chatbot message.

`TICKET_DIRECTORY` can override the default root. Relative values resolve against this project directory. The `ticket/` folder is ignored by source control and is not exposed as a public static directory. The files contain customer information and should be handled as application data.

Writes use a temporary file in the destination directory, flush it, and atomically replace the JSON file. A process lock protects local concurrent writes. Failed saves return an error instead of claiming a ticket was created. This adapter is intended for a single application process on a local filesystem. For multiple workers/replicas, use a transactional database adapter with appropriate concurrency controls.

## Existing tickets

Run `python -m backend.migrate_tickets` to export records from the configured legacy SQLite database. Existing JSON tickets are not overwritten, so their newer statuses are preserved. Original database records remain as a backup, but are no longer read or updated by the ticket APIs. Legacy records may have no account identifier because the old table did not store it.

## Future database storage

All application ticket operations go through `backend/app/ticket_store.py`: `create`, `list`, `get`, and `update_status`. Replace the `ticket_store()` factory with a database repository implementing those operations, migrate the versioned JSON records, and keep the existing frontend/API workflows.
