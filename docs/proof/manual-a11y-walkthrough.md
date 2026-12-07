# Manual Accessibility & Screen-Reader Walkthrough

- **Execution Status**: **Pending Manual Human Execution** (automated contrast, ICU `+40%` bundle, and Playwright `@axe-core/playwright` specs are in place; manual keyboard-only and live `NVDA` / `VoiceOver` / `TalkBack` vocalization walkthrough has not yet been executed)
- **Target Application**: `app/web-arena-ui/` (`dist/index.html`, `arena.example.com`, `academy.example.com`)
- **Accessibility Baseline**: WCAG 2.2 Level AA (`<= 0` critical/serious `@axe-core/playwright` violations, `>= 4.5:1` text contrast, `>= 3.0:1` UI/focus contrast, visible `:focus-visible` outlines, zero positive `tabindex` keyboard traps)
- **Related Automated Pre-Checks**: `tests/test_replica_a11y_gates.py` (`5 / 5` passed), `app/web-arena-ui/tests/app.test.mjs` (`6 / 6` passed), `replica-design/contrast.py` (`40 / 40` color pairs pass AA), and `tests/e2e/arena-ui.spec.ts` (Playwright + `@axe-core/playwright` wired in `.github/workflows/ci-validate-lint.yml`)

## Purpose

Automated DOM checks, `axe-core` rules, and contrast checks verify semantic landmarks, contrast tokens, and `aria-live` markup, but cannot substitute for human verification of keyboard-only focus choreography, rotor/swipe ergonomics, and screen-reader vocalization cadence across real assistive technologies (`NVDA`, `VoiceOver`, `TalkBack`). This template records the step-by-step protocol and sign-off fields for manual execution.

## Prerequisites

1. Build the static Web Arena UI bundle and verify `dist/index.html` exists:
   ```bash
   cd app/web-arena-ui && node scripts/build-web.mjs
   ```
   Serve locally over HTTP on `127.0.0.1:4173`:
   ```bash
   python3 -m http.server 4173 --directory app/web-arena-ui/dist
   ```
2. Prepare assistive-technology test environments:
   - **Desktop Keyboard + NVDA**: Windows Chromium or Firefox with NVDA active.
   - **Desktop Keyboard + VoiceOver**: macOS Safari with VoiceOver (`Cmd+F5`).
   - **Mobile Touch + Screen Reader**: iOS Safari VoiceOver (`iPhone`) and Android Chrome TalkBack (`Pixel` or emulator).
3. Exercise degraded and governance UI states during walkthrough:
   - Theme toggle (`Dark` `#0d1117` / `Light` `#f5f5f5`) and locale toggle (`en-US` / `pseudo-en` `+40%` expansion).
   - Redis degraded stale banner (`stale_as_of`), Article 50 AI non-advisory disclosure, `< 200 ms` static educational hint notice, HITL moderation queue approval, and operator emergency stop-button (`HALTED`).

## Walkthrough Protocol & Checklist

### 1. Keyboard-Only Navigation (Zero Traps & Visible Focus)

| Check ID | User Action | Expected Result | Observed Result | Pass/Fail |
|---|---|---|---|---|
| `KB-01` | Press `Tab` from initial page load | First focus lands on `#skip-link` ("Skip to main content") with visible `3px solid` focus ring | `_Pending_` | `[ ]` |
| `KB-02` | Press `Enter` on `#skip-link` | Focus moves cleanly to `#main-content` without unexpected scroll jumps | `_Pending_` | `[ ]` |
| `KB-03` | `Tab` through header controls (theme toggle, `en-US` / `pseudo-en` locale toggle) and press `Space` / `Enter` | Theme switches cleanly; `pseudo-en` `+40%` text expansion renders with zero clipped labels or horizontal overflow at `1280x800` and `375x812` | `_Pending_` | `[ ]` |
| `KB-04` | `Tab` through paper order ticket (`VRTX-SIM`, `SOLR-SIM`, `ACME` selector, quantity, limit price, submit button) and leaderboard / historical crash replay controls | Native `<label for>` bindings focus cleanly, `Enter` submits bounded orders, and zero keyboard traps occur | `_Pending_` | `[ ]` |
| `KB-05` | `Tab` and `Shift+Tab` through the AI Literacy Coach drawer (`prompt` field, submit button, static hint notice) | Article 50 non-advisory banner remains legible and focus stays logically ordered across prompt submission and drawer toggle | `_Pending_` | `[ ]` |
| `KB-06` | `Tab` through Instructor HITL Moderation Console (`Approve` / `Reject` buttons, rationale input, Emergency AI Stop-Button) | Focus remains visible (`>= 3:1` ring), destructive/safety actions require explicit activation, and zero traps exist | `_Pending_` | `[ ]` |

### 2. Screen-Reader Landmarks & Live-Region Announcements

| Check ID | Assistive Technology | Action & Verification Target | Expected Announcement | Observed Result | Pass/Fail |
|---|---|---|---|---|---|
| `SR-01` | NVDA / VoiceOver | Open Landmarks / Elements rotor | Announces `<header>`, `<nav>`, `<main>`, and semantic `<section>` headings (`Order Ticket`, `Leaderboard`, `Academy`, `AI Coach`, `HITL Console`) | `_Pending_` | `[ ]` |
| `SR-02` | NVDA / VoiceOver | Trigger degraded Redis cache stale-data banner | `aria-live="polite"` stale region announces cached status and UTC `stale_as_of` timestamp without stealing focus | `_Pending_` | `[ ]` |
| `SR-03` | NVDA / VoiceOver | Trigger Model Armor HITL escalation or `< 200 ms` static hint fallback | `aria-live="polite"` notice announces static educational hint fallback and `Article 50` disclosure clearly | `_Pending_` | `[ ]` |
| `SR-04` | NVDA / VoiceOver | Toggle operator emergency AI stop-button (`HALTED`) | `aria-live="assertive"` safety banner announces cloud AI halt status immediately while paper trading remains operable | `_Pending_` | `[ ]` |
| `SR-05` | iOS VoiceOver | Swipe right/left across Order Ticket, Leaderboard, and AI Coach on mobile viewport | Logical top-to-bottom reading order; all controls announce clear accessible names matching visible labels | `_Pending_` | `[ ]` |
| `SR-06` | Android TalkBack | Swipe right/left across HITL queue, Stop-Button, and DSAR controls | Touch targets remain comfortable (`>= 44x44` CSS px) and `aria-live` state transitions announce without truncation | `_Pending_` | `[ ]` |

## Sign-Off Receipt

- **Human AT Reviewer / QA Operator (`NVDA` / `VoiceOver` / `TalkBack`)**: `_Pending_`
- **Execution Date (UTC)**: `_Pending_`
- **Device / Browser / AT Versions**: `_Pending_`
- **Overall Result**: `Pending Manual Human Walkthrough`
- **Blocking Defects Found**: `_Pending_`
