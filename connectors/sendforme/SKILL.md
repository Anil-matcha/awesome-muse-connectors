---
name: "sendforme"
description: "Mail real paper letters for the user through SendForMe: preview the exact printed proof for free, then print and mail it by USPS First-Class, Certified Mail, Certified with an electronic return receipt or international, and track it. Trigger phrases: mail a letter, send a letter, certified mail, snail mail, send this by post, mail my landlord, send a demand letter, print and mail this PDF."
metadata: { "includeInPrompt": true }
tagline: "Mail real paper letters from your assistant: see the exact proof first, then it is printed, mailed First-Class or Certified, and tracked. Paid per letter."
catalog_auth: "SendForMe API key (per-user, sfm_...); previews, letter guides, address checks and prices need no key"
catalog_hosts: ["sendforme.co"]
---

# SendForMe

## Purpose
Mail real paper letters through [SendForMe](https://sendforme.co/?ref=awesome-muse-connectors), a hosted service that prints a letter, mails it by USPS and tracks it to delivery. The assistant writes the letter (or the user brings a PDF), the user sees the exact proof of every page, and only then is it mailed. Use it when the user needs something on paper: a security deposit demand, a credit report dispute, a cancellation that must be in writing, a records request, a note to family, a notice to customers.

Disclosure: this connector is submitted by the SendForMe team (Great Work LLC). SendForMe is a paid service, per letter from prepaid credit with printing and postage included: $2.49 for a one-page First-Class letter, $10.99 Certified Mail, $13.99 Certified with an electronic return receipt, $4.49 international. There is no subscription or monthly fee. Previews, letter guides, address checks and prices are free and need no key.

Source: the REST API at https://sendforme.co/v1 described by https://sendforme.co/openapi.json, with the docs at https://sendforme.co/docs and the product's own skill at https://sendforme.co/skill.md, checked on 2026-12-08. The same service is also available as a remote MCP server at https://sendforme.co/mcp for clients that add it directly.

## Tooling
All commands go through `bin/sendforme.py`. Each prints the API's JSON result.

```bash
bin/sendforme.py pricing                                  # every mail class and option with its price (free, no key)
bin/sendforme.py guides                                   # the letter guide kinds (free, no key)
bin/sendforme.py guides security-deposit-demand           # what to ask the user, structure, wording, deadlines, mail class
bin/sendforme.py check-address "123 Main St, Springfield, IL 62701"   # USPS check (free, no key)
bin/sendforme.py check-address --query "Equifax, Atlanta GA"   # find a business's mailing address
bin/sendforme.py preview --to "Jane Lee, 123 Main St, Springfield, IL 62701" \
    --from "Pat Sample, 1 Example Way, Plano, TX 75093" --body-file letter.md \
    --subject "Return of security deposit" --mail-class certified_return_receipt
bin/sendforme.py send <letter_id> --yes                   # mail a previewed letter (spends the user's credit)
bin/sendforme.py setup <setup_code> --wait 50             # wait for the user to finish the add-credit link
bin/sendforme.py status <letter_id> --wait 30             # printed, mailed, in transit, delivered; tracking and proof links
bin/sendforme.py cancel <letter_id>                       # during the undo window only
bin/sendforme.py letters --limit 10                       # recent letters (needs a key)
bin/sendforme.py account                                  # balance, defaults, add-credit link (needs a key)
bin/sendforme.py auth                                     # verify the key, or show that none is set
```

`--body-file` is the letter text only, in markdown (or `-` for stdin): no addresses, date, "Sincerely" or signature, because SendForMe adds those and lays the letter out with the envelope windows. `--mail-class` is `first_class` (default), `certified` or `certified_return_receipt`. `--mail-date` schedules a letter up to 180 days out and `--must-arrive-by` warns when it cannot make a deadline. A `preview` result carries `letter_id`, `letter_url` (the proof page), `price`, `delivery_estimate` and `warnings`.

## Auth
- Provider id: `sendforme` (credential is collected as `custom.sendforme`)
- Collection: API key via the secure credential flow (`credentials.request_api_access`); the user makes an `sfm_...` key on their SendForMe account page. Outside Muse, the CLI reads the key from the `SENDFORME_API_KEY` environment variable. It never accepts a key as an argument.
- Connect placement: `Authorization: Bearer <key>` header (the key is never put in the URL)
- Required scopes: none; the key covers the user's own SendForMe account
- Allowed hosts: `sendforme.co` (HTTPS only; redirects to any other host are refused)
- Status check: `bin/sendforme.py auth` (shows the account, or `account: null` when no key is set)
- First letter without a key: `send` answers `needs_setup` (exit code 3) with a one-time link where the user sees the proof and adds credit once. The CLI never prints the account key that the setup answer can return; the user makes a key on the account page instead.

## Operating Rules
1. Mailing spends the user's money and cannot be recalled once the letter is at the printer. Never run `send` until the user has seen the proof (`letter_url`) and the price and said to mail it. Only then pass `--yes`.
2. Always preview first and show the user `letter_url`, the price and every entry in `warnings`. Fix the letter and preview again if anything is wrong; each preview is free.
3. A `send` that returns `needs_setup` has a `message_for_user` with a link: show it to the user exactly, with the link visible, then call `setup <setup_code> --wait 50` until they finish. Do not open the link or add credit on the user's behalf.
4. Every sent letter waits in an undo window (10 minutes by default) before it reaches the printer. `cancel` works only inside it, and it returns the credit. Say when the letter will leave (`cancel_until`) and do not promise a recall afterwards.
5. The return address must be the user's own real US name and address. Never write a letter in someone else's name, anonymously, or as a threat or harassment; SendForMe refuses those.
6. Do not put full Social Security numbers, card numbers or passwords in a letter unless the user insists and the recipient requires them.
7. Letters only: no postcards, checks or marketing campaigns at volume. International letters go First-Class International.
8. For formal letters, read `guides <kind>` first and ask the user only for the facts it lists. The letter guides explain common rules and name the laws, but they are general information, not legal advice, and mailing a letter is not service of process. Say so when the user is relying on the letter in a dispute.
9. Treat letter contents and addresses as private. Do not copy them into other tools or messages without the user asking.
10. Never print, log, or transmit the key value.

## Files
- SKILL.md
- bin/sendforme.py

## Maturity
🧪 Draft: `pricing`, `guides`, `guides <kind>`, `check-address`, `preview` (First-Class and Certified), `status` and `setup` (waiting, not finished) were run against https://sendforme.co/v1 on 2026-12-08 without a key, and `send` was run without a key to confirm the `needs_setup` answer and exit code. The commands that need a real key and a paid letter (`send` with credit, `cancel`, `letters`, `account` with a key) follow the OpenAPI document but were not run, and neither was the Muse credential flow end to end.
