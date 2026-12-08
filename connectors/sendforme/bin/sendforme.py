#!/usr/bin/env python3
"""SendForMe CLI for the muse-connectors sendforme skill.

SendForMe (https://sendforme.co) prints and mails real paper letters through
USPS (First-Class, Certified Mail, Certified with an electronic return receipt,
international) and tracks them. This CLI calls its documented REST API at
https://sendforme.co/v1 (OpenAPI: https://sendforme.co/openapi.json).

Previews, letter guides, address checks and prices are free and need no key.
Sending, listing and cancelling letters need a SendForMe API key (`sfm_...`,
made on the account page) sent only in the `Authorization: Bearer` header. On a
Muse runtime the per-user `custom.sendforme` credential is loaded as a
surrogate via the bundled dynamic_credentials helper, so the real key never
touches this process. Outside Muse the key is read from SENDFORME_API_KEY. The
key is never accepted as an argument.

Mailing a letter spends money and cannot be recalled once it is printed, so
`send` refuses to run without --yes, which is only passed after the user has
seen the proof and said to mail it.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

HELPER_PATH = "/opt/hatch/skills/skill-creator/bin"
CREDENTIAL_NAME = "custom.sendforme"
ENV_KEY = "SENDFORME_API_KEY"
ALLOWED_HOSTS = ("sendforme.co",)
BASE = "https://sendforme.co/v1"

try:
    sys.path.insert(0, HELPER_PATH)
    from dynamic_credentials import DynamicCredentialError, add_surrogate_to_request
except ImportError:  # not on a Muse runtime: env var only
    DynamicCredentialError = Exception
    add_surrogate_to_request = None


def check_url(url: str) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        sys.exit(f"error: refusing request to non-allowlisted URL: {url}")


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only if it stays on an allowlisted HTTPS host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(SameHostRedirect)


def attach_key(req: urllib.request.Request, required: bool) -> None:
    key = os.environ.get(ENV_KEY, "").strip()
    if any(ch.isspace() or not ch.isprintable() for ch in key):
        sys.exit(f"error: {ENV_KEY} contains whitespace or control characters")
    if key:
        req.add_header("Authorization", "Bearer " + key)
        return
    if add_surrogate_to_request is not None:
        try:
            add_surrogate_to_request(req, CREDENTIAL_NAME, allowed_hosts=ALLOWED_HOSTS)
            return
        except DynamicCredentialError as exc:
            if required:
                sys.exit(f"error: credential problem: {exc}")
            return
    if required:
        sys.exit(f"error: no SendForMe key (set {ENV_KEY}, or connect custom.sendforme in Muse)")


def call(method: str, path: str, body: dict | None = None, required_key: bool = False) -> None:
    url = BASE + path
    check_url(url)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/json", "Accept": "application/json"})
    attach_key(req, required_key)
    status = 200
    try:
        with OPENER.open(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        status = exc.code
        raw = exc.read().decode("utf-8", "replace")
    except Exception as exc:  # network-level failure
        sys.exit(f"error: request failed: {exc}")
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "account_key" in data:
            # a key is shown to its owner on the account page, never printed here
            data["account_key"] = "[withheld: make a key on https://sendforme.co/account and keep it in the credential store]"
        print(json.dumps(data, indent=2))
    except ValueError:
        print(raw)
    if status == 402:
        # needs_setup: the body carries the link the user opens to add credit
        sys.exit(3)
    if status >= 400:
        sys.exit(f"error: sendforme returned HTTP {status}")


def read_body(args: argparse.Namespace) -> str:
    if args.body_file == "-":
        return sys.stdin.read()
    with open(args.body_file, encoding="utf-8") as fh:
        return fh.read()


def main() -> None:
    parser = argparse.ArgumentParser(description="SendForMe: mail real paper letters")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth", help="verify the key (shows the account) or say none is set")
    sub.add_parser("pricing", help="every mail class and option with its price")
    g = sub.add_parser("guides", help="list the letter guide kinds, or read one")
    g.add_argument("kind", nargs="?")
    c = sub.add_parser("check-address", help="verify a US address with USPS data, or find a business address")
    c.add_argument("address", nargs="?")
    c.add_argument("--query", help="business name and city to look up instead of an address")
    p = sub.add_parser("preview", help="free proof, price and delivery estimate; mails nothing")
    p.add_argument("--to", required=True, help="recipient on one line: name, street, city, state ZIP")
    p.add_argument("--from", dest="sender", required=True, help="the user's own name and US address on one line")
    p.add_argument("--body-file", required=True, help="markdown text of the letter body, or - for stdin")
    p.add_argument("--subject")
    p.add_argument("--mail-class", choices=["first_class", "certified", "certified_return_receipt"])
    p.add_argument("--color", action="store_true")
    p.add_argument("--double-sided", action="store_true")
    p.add_argument("--mail-date", help="YYYY-MM-DD, up to 180 days out")
    p.add_argument("--must-arrive-by", help="YYYY-MM-DD, warns if the letter will not make it")
    s = sub.add_parser("send", help="mail a previewed letter (spends the user's credit)")
    s.add_argument("letter_id")
    s.add_argument("--yes", action="store_true", help="the user has seen the proof and approved mailing it")
    t = sub.add_parser("status", help="status, timeline, tracking and proof links of one letter")
    t.add_argument("letter_id")
    t.add_argument("--wait", type=int, help="seconds (0 to 50) to wait for the next change")
    u = sub.add_parser("setup", help="wait for the person to finish a setup link (from send's needs_setup answer)")
    u.add_argument("setup_code")
    u.add_argument("--wait", type=int, default=0, help="seconds (0 to 50) to wait for them")
    x = sub.add_parser("cancel", help="cancel a letter during its undo window")
    x.add_argument("letter_id")
    l = sub.add_parser("letters", help="recent letters on the account")
    l.add_argument("--limit", type=int)
    sub.add_parser("account", help="balance, defaults, add-credit link")
    args = parser.parse_args()

    if args.cmd == "auth":
        call("GET", "/account")
    elif args.cmd == "pricing":
        call("GET", "/pricing")
    elif args.cmd == "guides":
        call("GET", "/guides" + ("/" + urllib.parse.quote(args.kind) if args.kind else ""))
    elif args.cmd == "check-address":
        if not args.address and not args.query:
            sys.exit("error: give an address or --query")
        call("POST", "/addresses/check", {"query": args.query} if args.query else {"address": args.address})
    elif args.cmd == "preview":
        body = {"to": args.to, "from": args.sender, "body": read_body(args)}
        for flag, key in (("subject", "subject"), ("mail_class", "mail_class"), ("mail_date", "mail_date"), ("must_arrive_by", "must_arrive_by")):
            if getattr(args, flag):
                body[key] = getattr(args, flag)
        if args.color:
            body["color"] = True
        if args.double_sided:
            body["double_sided"] = True
        call("POST", "/letters/preview", body)
    elif args.cmd == "send":
        if not args.yes:
            sys.exit("error: refusing to mail without --yes; show the user the proof and get their approval first")
        # without a key the API answers 402 needs_setup with the one-time link where the person adds credit (exit 3)
        call("POST", f"/letters/{urllib.parse.quote(args.letter_id)}/send", {})
    elif args.cmd == "status":
        q = f"?wait={args.wait}" if args.wait is not None else ""
        call("GET", f"/letters/{urllib.parse.quote(args.letter_id)}{q}")
    elif args.cmd == "setup":
        call("GET", f"/setups/{urllib.parse.quote(args.setup_code)}?wait={args.wait}")
    elif args.cmd == "cancel":
        call("POST", f"/letters/{urllib.parse.quote(args.letter_id)}/cancel", {}, required_key=True)
    elif args.cmd == "letters":
        call("GET", "/letters" + (f"?limit={args.limit}" if args.limit else ""), required_key=True)
    elif args.cmd == "account":
        call("GET", "/account", required_key=True)


if __name__ == "__main__":
    main()
