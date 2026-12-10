# Consumer outage alerts and budgets

The consumer workspace checks area outage reports every 60 seconds independently of the selected usage dates. The banner is visible across consumer tabs. Reports match the linked meter or the same feeder, division and subdivision; consumers cannot query another meter. Only aggregate report counts are returned, without neighbour identifiers.

The existing `gold_outage` table contains paired meter interruptions, not a real-time utility outage feed. Reports beginning or restored within the last 24 hours are checked using India local timestamps. A missing restoration is labelled unconfirmed, never proof of an active area-wide outage. No reports does not guarantee that power is available. A real-time utility incident feed is needed for authoritative ongoing/planned outages and restoration estimates.

Each consumer can save, edit or remove a recurring monthly INR budget on Overview. It is stored in the local application SQLite `budgets` table, scoped by user and data mode, with authenticated CSRF-protected writes. The gauge compares the latest non-null billed amount with that budget and displays the billing month. The chart compares up to six billing periods against the same budget. Missing values stay blank; no current-month spend or cumulative cost is fabricated. The gauge caps at 150%, while the percentage and overspend text show the full value.

Checks: backend pytest suite; frontend build; `python -m backend.live_e2e --spec planning.spec.ts`. Browser validation uses temporary accounts, reads the real area-outage query, verifies budget thresholds/persistence, and simulates a banner report without modifying warehouse data. Temporary budgets are removed with validation users.


## Future outage notices

Operators can use Scheduled power outages on Operations Overview to publish a future window for one meter or its feeder (within the same division and subdivision). The form uses IST and requires a future start, an end after the start, and a reason. Notices are stored in the local SQLite `planned_outages` table, separated by data mode. This is an operator-managed schedule because Databricks has no planned-outage feed; historical interruption timestamps are never treated as a maintenance schedule.

Consumer alerts show start, expected end, reason and scope. Once started, the notice is labelled Scheduled outage window, not confirmed active. Cancelled and expired windows are excluded on the next 60-second refresh. Only operators can publish/cancel; writes require CSRF. Existing records retain cancelled status for local audit. No schedule was published to real customers during validation.


## Operator notice board

The technical source banner is replaced on operator pages by a division-filtered Outage notice board. It combines active/future operator-issued schedules and recent (last 24 hours) meter interruption reports grouped by division, section, sub-division, feeder and transformer. Missing restoration is unconfirmed; these meter events never establish an entire division/station outage. The source has transformer identifiers but no station incident feed. Recent-report failures are shown separately while local scheduled notices remain available.

Operators may schedule for a meter, feeder, division or assigned transformer. Publish/cancel actions refresh the board immediately; otherwise it polls every 60 seconds. Matching notices also reach the affected consumer profiles.

The Energy Utilization Division basis panel offers a division dropdown and Division -> Section -> Sub-division -> Feeder drill-down. Colors represent average historical daily kWh per consumer with available usage, rather than the previous anomaly intensity. It does not claim live demand or a capacity-utilization percentage.


## Operator workflow updates

Power Outage Notification Publisher replaces Scheduled power outages. Division, sub-division, feeder and transformer selectors are optional and narrow subsequent options using the full source dimension. Every supplied field must match a valid network combination. With no selected fields the audience is the entire network, shown explicitly before publishing. New notices store their filters; consumer alerts require every supplied filter to match the consumer profile. Legacy meter/feeder notices retain their original scope. Only future windows are accepted; expiry and cancellation remove notices from consumer views at the next refresh.

Open support tickets navigates to Priority Queue, which lists Support Ticket Details before Consumer Attention Insight. Operators update ticket statuses there. Consumer 360 begins with identity/contact details and centered usage metrics, then case history and outstanding-balance availability, usage exploration, voltage/meter health, forecast/billing history, statements and energy signals. Payment or outstanding-balance data is not supplied by the warehouse and is never inferred from billed amounts.

An operator billing-contact correction requires an open Billing ticket belonging to the selected registered consumer. Name, full address and six-digit PIN code are validated on the server. Changes use the existing local billing-contact store and append operator identity, time, previous values and new values to the ticket history. These changes update statement/PDF contact details; they do not change source billing charges or meter ownership.

Next-day reference demand supports division, sub-division and feeder filters on source interval readings. It repeats the last available daily profile as a clearly labelled reference. Consumer segment links expose matching consumers and usage with Consumer 360 navigation. Demand-response search accepts consumer/account number, meter or name; an empty search includes all opportunity records.

Bijili for Operator shares the Bijili artwork and movable launcher. Select a consumer to ask about recorded cases, usage statistics, outages and bills. Network context supports overall cases and outage summaries. There is no operator support-desk form; Tickets I worked on includes only records whose history contains the signed-in operator, including billing corrections. Validation publishes only isolated test schedules, never real customer notices.


## Ticket editing, consumer changes and manager persona

The publisher audience banner is above its form. Operations Overview places Your next conversations after the publisher. Priority Queue uses a ticket table; opening a row exposes an operator-only edit form for description, category, urgency, status, resolution steps and a new comment. Updates persist together in the local ticket file and append an activity entry. The dialog preserves unsaved edits during polling and uses the original updated_at value to reject concurrent stale saves. Consumers can read the resulting activity but cannot change ticket fields.

Consumer detail editing has moved from Billing statements to Consumer details. Operators enter name, email, phone and postal address with a six-digit PIN code and record Email or Phone as the request method. This records the channel only; it sends no email or phone call. Registered consumer contact/login details update in local SQLite and billing contacts; source-only consumers use a mode-scoped local meter contact record. Each successful save creates a resolved tracking ticket with old/new values, method and operator identity. Databricks dimension identifiers and source billing amounts remain read-only.

Outstanding bill provides explicitly labelled demo scenarios: one INR 1,850 bill with a due date seven days ahead, or NO outstanding bill. Source payment data remains unavailable and is shown as unknown, never inferred to be paid. These demo amounts are not real debt records.

The upper-right persona switch changes between Operator and Grid Manager views for the same authenticated operator. It does not grant additional authorization. Grid Manager adds portfolio metrics, support status counts, division reports, forecast coverage and high-risk consumer links. Bijili no longer has a Consumer context dropdown: include a consumer/account number or meter in the question to retrieve its facts.


## Operator 360 in Manager view

Manager persona includes Operator 360 in the sidebar and a shortcut from the management summary. The report reads the current-mode local ticket files and registered operator/admin names; no Databricks writes are involved. Unresolved support tickets are attributed to the last known operator who recorded activity, explicitly labelled as activity-based workload rather than formal assignment. Cases with no known operator activity appear as unassigned. The current resolver receives credit for currently resolved support cases; a later comment by another operator does not transfer resolution credit, and reopening removes the closed count. Distinct tickets worked can overlap across staff. Average case-resolution time spans creation to closure, including wait time, and is not staff working time. The recent-updates measure covers the last 30 days; other totals are all-time. Consumer-detail tracking records are excluded from support counts and shown separately.

Operator drill-down includes searchable names, active/resolved/all-work filters, case ages, ticket links and recent history. Opening a ticket uses the existing editable dialog. Reports refresh every 60 seconds and after ticket edits. The persona is a view preference, not a new permission level; the API retains operator/admin authorization.
