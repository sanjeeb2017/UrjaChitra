# Consumer profile

Clicking the top-right consumer avatar opens the My profile popup, which shows the registered name, email, phone, saved postal address and linked utility identifiers. The popup supports Escape/close and restores focus to the avatar. Edit profile opens a form with Save profile and Cancel actions. Account/meter and feeder details are read-only, and cannot be changed through the API.

Authenticated consumers can GET/PUT `/api/consumer/details` for their own identity, including before meter linking. Writes require CSRF and validate name, email, telephone and address length; duplicate email/phone values are rejected. Profile contact changes are local application changes, not edits to the utility warehouse. Updated email and phone are used for subsequent sign-ins; password and linked meter remain unchanged.

The name/email/phone are saved in the existing local users database. Billing name and postal address use the existing local `customer_details/` store and are included in PDFs. Profile saves update the displayed user immediately and refresh any open billing-details component.

Validation includes ownership, immutable identifiers, duplicate contact rejection, CSRF, sign-in with updated details and `python -m backend.live_e2e --spec profile.spec.ts`. Live browser validation changes only a temporary validation account, removed afterwards.
