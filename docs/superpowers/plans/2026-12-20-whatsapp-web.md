# Optional WhatsApp Web Session Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an opt-in WhatsApp Web route that prepares messages without foregrounding WhatsApp Desktop while preserving the current explicit-confirmation send gate.

**Architecture:** A dedicated QtWebEngine profile/page is separate from the island page and persists only its session under app memory. A GUI-thread QObject owns the page and exposes asynchronous prepare/send operations to the bridge; Web DOM operations are allowlisted, exact-match, and fail closed. Pairing is shown in a dedicated dialog; Desktop UIA remains the default/fallback route until the user selects Web.

**Tech Stack:** Python, PySide6 QtWebEngine/QtCore, existing QWebChannel bridge, pytest.

**Spec:** `docs/superpowers/specs/2026-12-20-whatsapp-web.md`

## Global Constraints
- Preserve user confirmation as the only trigger for sending.
- Use no third-party WhatsApp automation package or official API credentials.
- Keep profile cookies in the app's local memory directory; do not serialize them or message history into app settings.
- Run all QWebEngine methods on the GUI thread; use Qt signals for handoff.
- Never send a real message during tests or implementation.
- Keep Desktop UIA available and never silently switch transport during a pending confirmation.
- Keep `NUL` untracked and out of all commits.

## Review Focus
- Missing or expired login: no contact search or composer changes; show pairing-required status.
- Duplicate/ambiguous contact names: do not select or prepare a draft.
- WhatsApp Web markup changes or wrong origin: fail closed, preserve the pending confirmation as unsent.
- New incoming notices during confirmation: do not change the destination or message that is approved.
- App shutdown while WebEngine operations are outstanding: invalidate callbacks and release the profile cleanly.

---

### Task 1: Pure Web session contract and safety tests

**Files:**
- Create: `pestinha/sense/whatsapp_web.py`
- Modify: `tests/test_whatsapp.py`

**Interfaces:**
- Produces: pure helpers for identifying the trusted `web.whatsapp.com` origin, validating contact/message inputs, and generating deterministic operation results; no Qt dependency in these helpers.

- [ ] Write tests proving non-WhatsApp origins, blank contact/message, control characters, and overlong text are rejected.
- [ ] Run the tests and confirm the expected missing-helper failures.
- [ ] Implement only the pure validation/result helpers in `whatsapp_web.py`.
- [ ] Run `pytest tests/test_whatsapp.py -q` and confirm all focused tests pass.

### Task 2: Persistent QtWebEngine page and visible QR pairing dialog

**Files:**
- Modify: `pestinha/sense/whatsapp_web.py`
- Modify: `pestinha/ui/web_island.py`
- Modify: `tests/test_web_island.py`

**Interfaces:**
- Consumes: Task 1's origin and input validation helpers.
- Produces: `WhatsAppWebSession(parent_widget, profile_dir)` with `connect_requested()`, `is_authenticated(callback)`, and `shutdown()`; no sending methods in this task.

- [ ] Add a local test page/profile test asserting storage/cache paths are under the supplied temporary profile directory and the pairing page URL is fixed to `https://web.whatsapp.com/`.
- [ ] Run the focused test and confirm it fails before implementation.
- [ ] Implement a dedicated persistent QWebEngineProfile and QWebEngineView, plus a dialog that reparents the view for QR pairing and returns it to its hidden owner on close.
- [ ] Add GUI-thread and shutdown handling; prevent the service from sharing the island's default profile.
- [ ] Run the WebEngine test plus `tests/test_web_island.py`'s focused subset.

### Task 3: Fail-closed asynchronous contact/draft operations

**Files:**
- Modify: `pestinha/sense/whatsapp_web.py`
- Modify: `tests/test_web_island.py`

**Interfaces:**
- Produces: asynchronous `prepare(contact, message, callback)` and `send(contact, message, callback)` on the session owner. Callbacks return normalized result dicts (`status`, `contact`, `message`, `text`, optional `options`).

- [ ] Write tests in `tests/test_web_island.py` using its Qt event-loop fixtures and a local QWebEngine fixture DOM for ready/unpaired state, exact contact selection, ambiguity, draft verification, origin rejection, and send-time contact/text mismatch.
- [ ] Run the new tests and confirm they fail for the absent operations.
- [ ] Implement tightly scoped JS using accessible roles/labels and exact displayed-name matching; read no chat history and never invoke the Send button during prepare.
- [ ] Revalidate origin, auth, contact, and exact text immediately before the sole send action.
- [ ] Run the focused tests; ensure every mismatch returns a non-success status and the fixture's Send handler remains untouched except in the explicit-send test.

### Task 4: User selection, pairing action, and confirmation bridge

**Files:**
- Modify: `pestinha/ui/web_island.py`
- Modify: `pestinha/ui/web_bridge.py`
- Modify: `pestinha/ui/web/index.html`
- Modify: `pestinha/ui/web/ilha.js`
- Modify: `tests/test_whatsapp.py`
- Modify: `tests/test_web_island.py`

**Interfaces:**
- Consumes: Task 2's connect dialog and Task 3's async prepare/send methods.
- Produces: an explicit backend choice (`whatsapp_transporte`: `desktop` or `web`), a chat-menu action to pair, and WebEngine callbacks routed to existing confirmation state.

- [ ] Write bridge tests proving a Web request while unpaired opens pairing and does not create a pending send, and proving confirm=false never calls Web send.
- [ ] Run the tests and verify the current bridge has no Web route.
- [ ] Add the opt-in transport setting, pairing action/status, and signal-based GUI-thread handoff.
- [ ] Route prepare and confirmed send to the selected transport only; never silently change transport while a request is pending.
- [ ] Add the experimental/terms warning beside the Web choice and retain Desktop as the default.
- [ ] Run focused bridge/UI tests and the complete WhatsApp and WebEngine suites.

### Task 5: Documentation, verification, commit, and restart

**Files:**
- Create: `CHANGELOG_NOTAS/2026-12-20_whatsapp_web_opcional.md`

- [ ] Run `node --check pestinha/ui/web/ilha.js`.
- [ ] Run focused WhatsApp/WebEngine tests and the full project test suite; record existing unrelated failures by name.
- [ ] Review `git diff --check`, inspect the complete diff, and ensure `NUL` is not staged.
- [ ] Document exact behavior, risks, pairing requirement, unverified live-account state, and test results.
- [ ] Commit locally; do not push without an explicit request.
- [ ] Restart the app only after tests and documentation are complete.
