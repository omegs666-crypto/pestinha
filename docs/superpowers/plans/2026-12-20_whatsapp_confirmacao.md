# WhatsApp Confirmed Send Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let Núcleo select one unambiguous WhatsApp contact, stage an exact message, and send it only after the user confirms the displayed recipient and message.

**Architecture:** Keep Windows UI Automation in a small WhatsApp adapter. The bridge stages a pending request, displays its exact recipient and message in the existing confirmation UI, and only calls the adapter's send method after confirmation; ambiguity or UI mismatch fails closed.

**Tech Stack:** Python 3.14, PySide6 signals/slots, existing `comtypes` Windows UI Automation, pytest.

**Spec:** `docs/superpowers/specs/2026-12-20_whatsapp_confirmacao.md`

## Global Constraints

- Reuse existing Windows UI Automation (`comtypes`); add no dependency.
- Tests never launch WhatsApp or send a message.
- Sending requires a fresh user click on Confirmar for the exact recipient and full message.
- Do not log contact identifiers or message bodies.
- Never include untracked `NUL` in a commit; never push.

## Review Focus

- Contact search returns zero or multiple matches: must not stage a send.
- WhatsApp window changes after preview: confirm step must re-check it and the recipient.
- Draft field contains text before preparation: do not overwrite it.
- Draft differs from the text approved: do not click Send.
- User cancels or takes too long: pending send is discarded.

---

### Task 1: WhatsApp UI Automation adapter

**Files:**
- Create: `pestinha/sense/whatsapp.py`
- Test: `tests/test_whatsapp.py`

**Interfaces:**
- Produces `preparar(contato: str, mensagem: str, ui=None) -> dict` with explicit `status`, resolved `contato`, exact `mensagem`, and safe user-facing `texto`.
- Produces `enviar(contato: str, mensagem: str, ui=None) -> dict`, which revalidates the WhatsApp window, conversation header, and exact draft before invoking Send.

- [x] **Step 1: Write failing adapter tests** for exact single match, no match, ambiguous match, occupied draft, and draft/header mismatch; inject a fake UIA backend.
- [x] **Step 2: Run** `py -3.14 -m pytest tests/test_whatsapp.py -q`; confirm expected missing-interface failures.
- [x] **Step 3: Implement** a Windows-only adapter using role/name UIA queries and an injectable backend; never use screen coordinates.
- [x] **Step 4: Run** the adapter tests; verify no real app process was started by tests.

### Task 2: Confirmation-gated bridge flow

**Files:**
- Modify: `pestinha/ui/web_bridge.py`
- Modify: `pestinha/ui/web/ilha.js`
- Modify: `pestinha/ui/web/index.html`
- Test: `tests/test_whatsapp.py`
- Test: `tests/test_jorge_voz.py`

**Interfaces:**
- Consumes adapter interface from Task 1.
- Stores pending WhatsApp `(contact, message, expiry)` separately from generic app actions.

- [x] **Step 1: Write failing tests** proving an exact preview is shown, no send occurs before `confirmar_voz(True)`, confirmation sends once, cancel sends zero times, and expired confirmation sends zero times.
- [x] **Step 2: Run** the targeted tests and verify they fail because no confirmation-gated send exists.
- [x] **Step 3: Implement** chat/voice command routing, staged contact/message preview, explicit confirmation, expiration, and safe handling of ambiguous/error results.
- [x] **Step 4: Run** `py -3.14 -m pytest tests/test_whatsapp.py tests/test_pc.py tests/test_jorge_voz.py tests/test_comando_voz.py -q`.

### Task 3: Full verification and delivery

**Files:**
- Create: `CHANGELOG_NOTAS/2026-12-20_whatsapp_confirmacao.md`

- [x] **Step 1: Run** the relevant agent, bridge, and UI suites; report unrelated full-suite failures.
- [x] **Step 2: Review** the diff to ensure tests cannot invoke a real WhatsApp send and message content is not logged.
- [x] **Step 3: Write** the project changelog note.
- [x] **Step 4: Commit locally**; do not push.
