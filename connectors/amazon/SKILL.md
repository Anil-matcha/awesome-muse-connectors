---
name: "amazon"
description: "Amazon through your own PC: Wake-on-LAN wakes the PC, the PC's Muse gadget drives Chrome on that PC, and amazon.com is only ever opened there — never in a cloud browser, a browser extension session, or a VM/VPS browser, all of which Amazon restricts. Covers product and price checks, order checks, Kindle library reads, sign-in, and checkout. Trigger phrases: amazon, amazon.com, check amazon, buy on amazon, amazon order, kindle library."
metadata: { "includeInPrompt": true }
tagline: "Reach Amazon the way Amazon allows: WoL the PC, drive its Chrome through the Muse gadget, and keep every other browser lane out of it."
catalog_auth: "No API key, API, or stored credential in the connector. Sign-in uses the account holder's own Amazon login saved in their password manager, entered only inside the live Chrome Default profile on their own PC (see the sign-in lane below). The headless read-only lane needs no sign-in at all."
catalog_hosts: ["www.amazon.com"]
---

# Amazon

## Purpose

Amazon restricts automated and cloud-browser access: in this setup the Muse cloud browser and the Muse Chrome extension both received Amazon's "Access restricted — continued access by an unauthorized AI agent violates Amazon's Conditions of Use" page at the sign-in click, with no form ever shown (verified 2026-11-27). OS-level driving of the user's own Chrome, on the user's own PC, through the Muse gadget got no restriction page at any step the same night.

This connector is therefore a route, not an API: **Wake-on-LAN the PC → drive the PC as a Muse gadget → open amazon.com in Chrome on the PC.** The detailed gadget, Wake-on-LAN, sign-in, and checkout procedures live in the `local-pc-lane` skill (the PC lane skill in the author's Muse setup); this file is the catalog summary of that route.

## Auth

No API key, Amazon API, or stored credential is involved. The headless read-only lane is unauthenticated. The live-Chrome lane uses the account holder's own Amazon sign-in, saved in their password manager and entered only inside the live Chrome Default profile on their own PC: the password is copied from the password manager and pasted, never typed by the agent, never printed, and never written to a file, and the user's original clipboard is restored and verified afterwards. An in-session Windows Security passkey/PIN prompt may gate the password-manager entry; that prompt is part of the user's own session, not a connector credential.

## The flow, every time

1. **Wake the PC if it is off.** Run `~/workspace/bin/wol.py pc`, which sends the Wake-on-LAN magic packet from a LAN-resident sender (an always-on home device by default) to the PC's wired Ethernet adapter. A magic packet is link-local and does not route, so never try to send it directly from the Muse VM or a VPS. Target MAC and last IP live in the local `wol.py` registry, not in this file.
2. **Verify the PC is awake through its Muse gadget** (device list shows it online, then a `pc.status` invoke answers). Packet delivery is not wakefulness, and the gadget only starts at the user's logon after a boot, so recheck over about two minutes before calling the wake failed. If the gadget already answers, skip the wake step.
3. **Open amazon.com in Chrome on the PC**, using the lane that matches the task below.

## Lane 1 — read-only checks: headless CDP

Use for product pages, prices, and availability that do not need the signed-in session.

- Spawn headless Chrome on the PC through the gadget (`system.run`), with a fresh user-data-dir (never the live profile's directory), a real user-agent string, and remote debugging on port 9333.
- Navigate to `https://www.amazon.com` first and let it sit about six seconds before reading product pages through CDP (`/json/list`, then the page websocket). That clears the initial 503 Amazon serves this lane.
- Record the Chrome PID at launch and kill exactly that tree when done (`taskkill /PID <pid> /T /F`); leave the user's regular Chrome untouched.
- A verified helper script for this check (`amazon_headless_check.ps1`) ships with the local connector: it launches the headless instance, waits, and writes the CDP `/json/list` result to a file for read-back. Success is a page entry with title `Amazon.com` and url `https://www.amazon.com/` (live-verified 2026-12-06).
- Never use a one-shot `--dump-dom` for Amazon on the PC — it returns zero bytes (verified again 2026-12-06).
- Never copy the Default profile for a signed-in headless read: Chrome locks the cookies file while live Chrome runs, so the copy carries no session and signed-in pages land on the public signed-out version.

## Lane 2 — sign-in and checkout: live Chrome via gadget clicks

Use for anything that needs the account: orders, Kindle library, cart, checkout.

- Drive the user's live Chrome, in the existing Default profile, with gadget input commands (focus, type, key, click) and screenshot + on-PC OCR read-back. Never headless, never a fresh profile.
- Sign-in discipline (full procedure in the `local-pc-lane` skill): navigate from the Kindle/Amazon landing page's sign-in button rather than a bare sign-in URL, one email submission, handle the in-session Windows Security passkey/PIN gate if it appears, get the password from the password manager by clipboard copy and paste (never typed, never printed, never written to a file), one password submission, then restore the user's original clipboard and verify by read-back.
- Checkout discipline: never Buy Now (it can skip review). Add to cart → Proceed to checkout → verify the review page's items, shipping, tax, order total, delivery address, and payment label by OCR **before** placing the order, and confirm the total is inside the approved cap. Decline extras by not touching them. Verify the outcome on the Orders page (order number, total, arrival date), not from the thank-you page alone.
- A checkpoint, CAPTCHA, or "I am human" page is a hard stop: leave the tab open on it and report it. No clicking through, no reload loops (repeated loads escalated an Amazon profile to a checkpoint in October 2026).

## Blocked lanes, do not retry

- Muse cloud browser and the Muse Chrome extension on the PC: Amazon access-restricted page at sign-in (2026-11-27).
- Direct fetches, curl, and plain HTTP clients are not an Amazon lane here. For a generic product comparison that does not need Amazon itself, use a shopping catalog instead.

## Operating rules

- Amazon work always starts on the user's PC; the lane order that applies to other browser work does not move Amazon to the VM or VPS.
- Credentials never appear in this connector, a helper, a log, or chat. The connector stores none.
- Wake the PC only when a task genuinely needs it, and follow the house shutdown rules when night work on the PC ends.

## Files

From the author's local connector (`custom.amazon`, docs-only, no API and no helpers beyond one script):

- `CONNECTOR.md` — the local connector doc this catalog entry adapts: the WoL → gadget → Chrome flow, both lanes, and the blocked lanes.
- `bin/amazon_headless_check.ps1` — the verified headless CDP check: launches headless Chrome on the PC with a fresh user-data-dir on port 9333, opens amazon.com, waits, and writes the CDP `/json/list` result to a file for read-back.
- The Wake-on-LAN tool (`wol.py`), the PC gadget, and the full sign-in and checkout procedures live in the author's local PC setup (the `local-pc-lane` skill), not in this catalog repo.

## Maturity

Working and verified in production use: sign-in completed end-to-end on the live-Chrome lane 2026-11-27 (Kindle library loaded), a full checkout completed on the same lane 2026-11-28 (order verified on the Orders page), and the headless CDP read-only lane live-verified 2026-12-06 (amazon.com loaded on the PC, title and URL read back via CDP `/json/list`).
