---
name: "google-authenticator"
description: "Google Authenticator through a docked Android device: the signed-in Authenticator app on a spare phone or tablet USB-docked to a Windows PC, reached over adb by a small PC-side helper. Status checks, one named account's current 6-digit code for a sign-in that is actually waiting on it, typing that code straight into the focused PC window so it never passes through chat or a log, and Play Store install plus sign-in. Trigger phrases: google authenticator, authenticator code, totp, 2fa code, verification code app."
metadata: { "includeInPrompt": true }
tagline: "Authenticator has no API, so the connector is the signed-in app itself, on a docked spare device, driven over adb with one-code-at-a-time guardrails."
catalog_auth: "No API key, API, or stored credential in the connector. The app on the docked device is signed in to the user's own Google Account through its normal Continue as flow, so codes sync from that account. The helper never sees a password and never exports secrets."
catalog_hosts: []
---

# Google Authenticator

## Purpose

Google Authenticator has no API and no web surface, so there is nothing to call. The connector is a route instead: **a spare Android device docked to a Windows PC, signed in to Google Authenticator, driven over adb by one PC-side helper.** The helper launches the app, parses its accessibility tree in memory on the PC, and answers narrow questions about it.

Capabilities:

- `status`: installed version, whether the main screen carries the expected signed-in account, and whether an unlock is needed. Never outputs a code.
- `code --match TEXT --verify-only`: health check. Confirms the one matched account is present and a code is readable, reporting only its length and seconds remaining. Never prints the code.
- `code --match TEXT --type-focused [--press-enter]`: types the matched account's current code into the PC window that has focus, without printing it. Prefer this when the sign-in field is on the PC.
- `code --match TEXT`: prints the one matched code as JSON with `seconds_remaining`, for a sign-in step the PC cannot type into. Enter it immediately, never repeat it in chat, never save it.
- `ensure-installed`: installs the app from the Play Store if missing, then completes the Get started / Continue as sign-in only when the configured account is the one offered. Any other account on screen stops the run.

## Auth

- No credential is registered, requested, or stored. Sign-in happens inside the app, as the account holder, through Google Authenticator's own Continue as flow.
- Allowed hosts: none. The helper makes no network requests. The app itself talks to Google for account sync, on the device, under the user's own account.
- Configuration is environment variables on the PC: `GA_ADB` (path to adb, default `adb` on PATH), `GA_SERIAL` (adb serial of the docked device, required when more than one device is attached), and `GA_ACCOUNT` (the Google account the app must be signed in as; required for `ensure-installed`, used by `status`).
- Status-check command:

```text
python google_authenticator_pc.py status
```

## Commands

```text
python google_authenticator_pc.py status
python google_authenticator_pc.py code --match GitHub --verify-only
python google_authenticator_pc.py code --match GitHub --type-focused
python google_authenticator_pc.py code --match GitHub
python google_authenticator_pc.py ensure-installed
```

The helper scrolls the account list to find the match, refuses ambiguous matches, and waits for a fresh 30-second window when fewer than 8 seconds remain. Exit codes: 0 ok, 2 bad args or missing `GA_ACCOUNT`, 3 device or app unavailable, 4 not found or ambiguous, 5 unlock needed. Every run deletes its UI dump from the device and turns the device display off at the end.

## Read versus write

Reads: status, verify-only, and one named account's current code. Writes: typing digits into the focused PC window (`--type-focused`), and the install/sign-in taps in `ensure-installed`, which runs only when the user explicitly asks to install or sign in. The helper never adds, removes, transfers, or exports Authenticator accounts, and never opens the transfer or export flow. Exporting codes is equivalent to handing out the secrets.

## Operating rules

- Retrieve a code only when a sign-in the user authorized is actually waiting on that account's authenticator step, or when the user explicitly asks for that account's code. One named account per run.
- Never bulk-read the account list, list the user's accounts, screenshot the codes, or dump the full UI tree into chat, a file, or a log.
- Never store, log, or relay a code in chat or memory. A code that passes through a tool result is used at once and then dropped.
- Never use this connector to override an account rule that the user types the code themselves. Where that rule stands for an account, the user types it and this connector stays out.
- If the app asks for a fingerprint, PIN, or privacy-screen unlock, stop and ask the user. Do not work around an unlock.
- `not_found` means no visible account label contained the match text after scrolling. Confirm the label spelling with the user or check status; do not widen the match until it could hit a different account. A missing account can also mean Authenticator sync is off or the signed-in account differs from the user's phone, which is a sync question for the user, not a reason to enroll anything new.

## Files

- `SKILL.md`: this document.
- `bin/google_authenticator_pc.py`: the PC-side helper. Python 3 standard library only; `--type-focused` uses Windows SendInput through ctypes, so that one path is Windows-only. Everything else needs only adb and a docked, adb-authorized Android device.

## Maturity

Live-tested 2026-12-15 against the real app (Google Authenticator 7.2 on a docked Surface Duo): Play Store install and Continue as sign-in completed and verified without reading any code, `status` verified installed version and signed-in account, and a `code --verify-only` lookup found the matched account with a readable 6-digit code without printing it. The plain print form is intentionally untested, because testing it would expose a real code for no reason, and the `--type-focused` typing path is parser-tested but not yet live-tested. The first real sign-in that needs either is its live test.
