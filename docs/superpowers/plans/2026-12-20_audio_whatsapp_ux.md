# Audio and WhatsApp UX Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep the island's listening animation legible around its centered nucleus and let the user choose among ambiguous WhatsApp contacts safely.

**Architecture:** Keep microphone level processing in the bridge and move only the island's CSS/DOM rendering. For WhatsApp, return candidate names from the adapter, render safe choice buttons in the chat, and route a selected option back through a fresh exact-match preparation before the existing confirmation gate.

**Tech Stack:** Python 3.14, PySide6 slots, UI Automation, existing HTML/CSS/JavaScript.

**Specs:** `docs/superpowers/specs/2026-12-20_onda_audio_lateral.md`; `docs/superpowers/specs/2026-12-20_whatsapp_escolha_contato.md`

## Global Constraints

- No new dependency, paid service, screen-coordinate clicking, or real WhatsApp send in tests.
- Preserve exact preview and explicit click on Confirmar before invoking Send.
- Do not log message bodies, contact identifiers, or phone numbers.
- Restart the app only after all requested changes and verification are complete.

## Review Focus

- The centered orbe must remain visible and clickable while speaking.
- Quiet/noisy microphone levels must not pin the side waveform on.
- Distinct contacts with different names remain selectable; identical names remain unresolved.
- Stale choice buttons cannot prepare or send a message.
- The selected contact still requires a fresh exact-match lookup and later send confirmation.

---

### Task 1: Lateral microphone waveform

**Files:**
- Modify: `pestinha/ui/web/index.html`
- Modify: `pestinha/ui/web/ilha.css`
- Test: `tests/test_animacao_escuta.py`

- [x] Write a regression assertion that the waveform is a narrow side element and does not use a full-pill overlay.
- [x] Run `py -3.14 -m pytest tests/test_animacao_escuta.py -q`; observe the expected failure.
- [x] Move the level bars to the right rail and remove the opaque full-width overlay, keeping existing RMS updates.
- [x] Run the test and `node --check pestinha/ui/web/ilha.js`.

### Task 2: WhatsApp contact choice cards

**Files:**
- Modify: `pestinha/sense/whatsapp.py`
- Modify: `pestinha/ui/web_bridge.py`
- Modify: `pestinha/ui/web/ilha.js`
- Modify: `pestinha/ui/web/ilha.css`
- Test: `tests/test_whatsapp.py`

- [x] Write failing tests for ambiguous candidate lists, selecting an option, and stale choice rejection.
- [x] Run the focused tests and confirm they fail before implementation.
- [x] Return safe candidate display names; render accessible choice buttons; selection launches a fresh exact-match preparation.
- [x] Run focused WhatsApp, bridge, and voice tests; assert no send until explicit confirmation.

### Task 3: Delivery

**Files:**
- Create: `CHANGELOG_NOTAS/2026-12-20_onda_audio_whatsapp_ux.md`

- [x] Run the full test suite and report unrelated/flaky failures.
- [x] Review diff for UIA safety, stale buttons, logs, and confirmation gating.
- [x] Commit locally without staging `NUL`.
- [x] Restart the app only after commit and all verification are complete.
