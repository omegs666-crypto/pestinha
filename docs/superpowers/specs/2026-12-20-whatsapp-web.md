# WhatsApp Web — optional background session

## Goal
Offer an optional WhatsApp Web route that does not foreground the Desktop app while preparing a message. Pairing is visible once via QR; after pairing, a persistent QtWebEngine profile is kept in the app. Existing Desktop UIA remains available as fallback.

## User flow
1. User explicitly chooses WhatsApp Web and opens “Conectar”; a dialog shows `web.whatsapp.com` for QR pairing.
2. After WhatsApp Web reports an authenticated session, the user may close the dialog; the WebEngine page/profile remain alive but hidden.
3. A message request searches only the requested contact, prepares a draft, and returns the exact contact and text to the existing confirmation chat.
4. Only the existing Confirm button may send. Before invoking Send, the backend verifies the current WhatsApp Web origin, exact selected contact, and exact composer text. Any unavailable/ambiguous/mismatched DOM state fails closed; it never guesses or falls back to a send.
5. If the session is not paired, open the pairing dialog and ask the user to retry the request after pairing. The old Desktop route remains separately selectable.

## Constraints and non-goals
- This uses the consumer WhatsApp Web site, not the official Business API. It may violate WhatsApp terms, can break after site updates, and may trigger account restrictions. The UI must label it experimental and keep it opt-in.
- No library or browser extension that bypasses WhatsApp protections; no bulk sending, contact scraping, message-history reading, or automatic sending.
- Do not store phone numbers or WhatsApp message history. Session cookies remain only in the local app data profile.
- QtWebEngine operations run on the GUI thread. The background-message worker must not call a QWebEngine object directly.
- No actual message may be sent by tests or during implementation verification.

## Acceptance
- A persistent WebEngine profile is scoped under the app's memory directory and can load the login page without changing the existing island profile.
- Connection UI visibly shows the WhatsApp Web page for QR pairing and reports paired/unpaired state.
- Web preparation is disabled until the page is authenticated; no input is typed before then.
- Contact ambiguity, missing selectors, changed origin, expired session, or text mismatch all fail closed.
- The existing explicit confirmation remains the sole send trigger; re-validation occurs immediately before sending.
- Desktop UIA behavior remains selectable and its existing tests continue to pass.
- Tests use a local fixture page or a fake page adapter; no live WhatsApp message or external account is touched.
