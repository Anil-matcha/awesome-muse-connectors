#!/usr/bin/env python3
"""Google Authenticator connector helper. Runs on a Windows PC.

Talks over adb to an Android device docked to the PC (a spare phone
or tablet signed in to Google Authenticator works well). Google
Authenticator has no API, so this helper drives the signed-in app on
that device and parses its accessibility tree in memory on the PC.

Configuration, all through environment variables:
  GA_ADB      Path to adb.exe (default: adb on PATH).
  GA_SERIAL   adb serial of the docked device. Required when more
              than one device is attached; with exactly one device
              attached it may be left unset.
  GA_ACCOUNT  The Google account the app must be signed in as.
              Required for ensure-installed, and used by status to
              report signed_in_expected_account.

Commands:
  status            Installed version and signed-in profile check.
                    Never outputs a code.
  ensure-installed  Install from the Play Store if missing, then
                    complete the Continue as sign-in if the GA_ACCOUNT
                    account is the one offered. Only run when the
                    user asks to install or sign in.
  code --match TEXT Current code for the one account whose issuer or
                    account label contains TEXT. Prints the code as
                    JSON for immediate use in an authorized sign-in.
  code --match TEXT --type-focused [--press-enter]
                    Same lookup, but types the digits into the PC
                    window that currently has focus and never prints
                    the code. Prefer this when the sign-in field is
                    on the PC.
  code --match TEXT --verify-only
                    Health check. Confirms the matched account is
                    present and a code is readable, reporting only
                    its length. Never prints the code.

Safety rules baked in:
  - One named account per run. No list-all, no bulk dump output.
  - The UI dump is parsed in memory, deleted from the device, and
    the device display is turned off at the end of every run.
  - Ambiguous matches and unlock screens are errors, never guesses.
  - Codes are never written to a file or a log by this helper.

Exit codes: 0 ok, 2 bad args, 3 device or app unavailable,
4 not found or ambiguous, 5 unlock needed.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB = os.environ.get("GA_ADB", "adb")
SERIAL = os.environ.get("GA_SERIAL", "")
PACKAGE = "com.google.android.apps.authenticator2"
EXPECTED_ACCOUNT = os.environ.get("GA_ACCOUNT", "")
DUMP_PATH = "/sdcard/ga_window_dump.xml"
CODE_RE = re.compile(r"^\d{3}[ ]?\d{3}$|^\d{6,8}$")
BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
UNLOCK_WORDS = ("privacy screen", "use fingerprint", "enter pin",
                "unlock to see", "verify it's you")


def adb(*args, timeout=60):
    cmd = [ADB] + (["-s", SERIAL] if SERIAL else []) + list(args)
    return subprocess.run(cmd, capture_output=True, text=True,
                          timeout=timeout)


def adb_shell(*args, timeout=60):
    return adb("shell", *args, timeout=timeout)


def fail(code, error, **extra):
    out = {"ok": False, "error": error}
    out.update(extra)
    print(json.dumps(out))
    return code


def duo_present():
    r = subprocess.run([ADB, "devices"], capture_output=True,
                       text=True, timeout=30)
    devices = [line.split()[0] for line in r.stdout.splitlines()
               if len(line.split()) >= 2
               and line.split()[1] == "device"]
    if SERIAL:
        return SERIAL in devices
    return len(devices) == 1


def package_version():
    r = adb_shell("dumpsys", "package", PACKAGE)
    name = re.search(r"versionName=(\S+)", r.stdout)
    code = re.search(r"versionCode=(\d+)", r.stdout)
    if not name:
        return None
    return {"version_name": name.group(1),
            "version_code": int(code.group(1)) if code else None}


def wake_and_launch():
    adb_shell("input", "keyevent", "224")
    adb_shell("monkey", "-p", PACKAGE, "-c",
              "android.intent.category.LAUNCHER", "1")
    time.sleep(2.5)


def top_activity():
    r = adb_shell("dumpsys", "activity", "activities")
    m = re.search(r"topResumedActivity=ActivityRecord\{[^}]*\s(\S+/\S+)",
                  r.stdout)
    return m.group(1) if m else None


def dump_tree():
    adb_shell("uiautomator", "dump", DUMP_PATH)
    r = adb_shell("cat", DUMP_PATH)
    if not r.stdout.strip().startswith("<?xml"):
        return None, ""
    try:
        return ET.fromstring(r.stdout), r.stdout
    except ET.ParseError:
        return None, ""


def node_texts(node):
    texts = []
    for el in node.iter():
        for attr in ("text", "content-desc"):
            value = (el.get(attr) or "").strip()
            if value:
                texts.append(value)
    return texts


def node_codes(node):
    codes = set()
    for el in node.iter():
        for attr in ("text", "content-desc"):
            value = (el.get(attr) or "").strip()
            if CODE_RE.match(value):
                codes.add(value.replace(" ", ""))
    return codes


def bounds_center(value):
    m = BOUNDS_RE.match(value or "")
    if not m:
        return None
    x1, y1, x2, y2 = (int(v) for v in m.groups())
    return (x1 + x2) // 2, (y1 + y2) // 2, (x2 - x1) * (y2 - y1)


def find_button(root, predicate):
    """Smallest clickable node whose texts satisfy predicate(texts)."""
    best = None
    for node in root.iter():
        if node.get("clickable") != "true":
            continue
        texts = node_texts(node)
        if not predicate(texts):
            continue
        center = bounds_center(node.get("bounds"))
        if not center:
            continue
        size = sum(1 for _ in node.iter())
        if best is None or size < best[0]:
            best = (size, center[0], center[1])
    return best[1:] if best else None


def unlock_needed(root, activity):
    if activity and PACKAGE not in activity:
        return True
    joined = " ".join(node_texts(root)).lower()
    return any(word in joined for word in UNLOCK_WORDS)


def find_code_in_tree(root, match):
    """Return (code, None) or (None, 'not_found'|'ambiguous')."""
    needle = match.lower()
    candidates = []
    for node in root.iter():
        codes = node_codes(node)
        if len(codes) != 1:
            continue
        texts = [t for t in node_texts(node)
                  if not CODE_RE.match(t.strip())]
        if needle not in " ".join(texts).lower():
            continue
        size = sum(1 for _ in node.iter())
        center = bounds_center(node.get("bounds"))
        area = center[2] if center else 10 ** 12
        candidates.append((size, area, next(iter(codes))))
    if not candidates:
        return None, "not_found"
    candidates.sort()
    best_size, _, best_code = candidates[0]
    rivals = {c for size, _, c in candidates if size == best_size}
    if len(rivals) > 1:
        return None, "ambiguous"
    return best_code, None


def swipe_up():
    r = adb_shell("wm", "size")
    m = re.search(r"(\d+)x(\d+)", r.stdout)
    width, height = (int(m.group(1)), int(m.group(2))) if m else (1080, 2400)
    x = str(width // 2)
    adb_shell("input", "swipe", x, str(int(height * 0.72)), x,
              str(int(height * 0.32)), "400")
    time.sleep(1.2)


def lookup_code(match):
    """Scroll the account list until the matched code is visible."""
    seen_hashes = set()
    for _ in range(7):
        root, raw = dump_tree()
        if root is None:
            return None, "dump_failed"
        if unlock_needed(root, top_activity()):
            return None, "unlock_needed"
        code, err = find_code_in_tree(root, match)
        if code:
            return code, None
        if err == "ambiguous":
            return None, err
        digest = hashlib.sha256(raw.encode()).hexdigest()
        if digest in seen_hashes:
            break
        seen_hashes.add(digest)
        swipe_up()
    return None, "not_found"


def seconds_remaining():
    return 30 - (time.time() % 30)


def type_into_focused(text, press_enter):
    """Type digits into the focused PC window. Windows only."""
    import ctypes
    from ctypes import wintypes

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                    ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class INPUT(ctypes.Structure):
        class _U(ctypes.Union):
            _fields_ = [("ki", KEYBDINPUT),
                        ("padding", ctypes.c_ubyte * 32)]
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]

    KEYEVENTF_KEYUP = 0x0002
    KEYEVENTF_UNICODE = 0x0004
    user32 = ctypes.windll.user32

    def send(scan, flags):
        inp = INPUT()
        inp.type = 1  # INPUT_KEYBOARD
        inp.ki.wVk = 0
        inp.ki.wScan = scan
        inp.ki.dwFlags = flags
        inp.ki.time = 0
        inp.ki.dwExtraInfo = None
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    for ch in text:
        send(ord(ch), KEYEVENTF_UNICODE)
        send(ord(ch), KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)
        time.sleep(0.03)
    if press_enter:
        send(0x0D, 0)
        send(0x0D, KEYEVENTF_KEYUP)


def cleanup():
    try:
        adb_shell("rm", DUMP_PATH, timeout=15)
    except Exception:
        pass
    try:
        adb_shell("input", "keyevent", "223", timeout=15)
    except Exception:
        pass


def cmd_status():
    if not duo_present():
        return fail(3, "device_not_reachable_over_adb")
    version = package_version()
    if not version:
        print(json.dumps({"ok": True, "installed": False}))
        return 0
    wake_and_launch()
    root, _ = dump_tree()
    activity = top_activity()
    signed_in = bool(root is not None and EXPECTED_ACCOUNT
                     and EXPECTED_ACCOUNT in " ".join(node_texts(root)))
    print(json.dumps({
        "ok": True,
        "installed": True,
        "version_name": version["version_name"],
        "version_code": version["version_code"],
        "activity": activity,
        "signed_in_expected_account": signed_in,
        "unlock_needed": bool(root is not None
                              and unlock_needed(root, activity)),
    }))
    return 0


def cmd_ensure_installed():
    if not EXPECTED_ACCOUNT:
        return fail(2, "ga_account_not_set")
    if not duo_present():
        return fail(3, "device_not_reachable_over_adb")
    if not package_version():
        adb_shell("input", "keyevent", "224")
        adb_shell("am", "start", "-a", "android.intent.action.VIEW",
                  "-d", "market://details?id=" + PACKAGE)
        time.sleep(4)
        root, _ = dump_tree()
        if root is None:
            return fail(3, "play_store_dump_failed")
        spot = find_button(
            root, lambda texts: any(t == "Install" for t in texts))
        if not spot:
            return fail(3, "install_button_not_found")
        # The Install split button carries Install on more devices on
        # its right edge, so tap left of center.
        adb_shell("input", "tap", str(max(spot[0] - 60, 1)), str(spot[1]))
        for _ in range(30):
            time.sleep(2)
            if package_version():
                break
        else:
            return fail(3, "install_did_not_complete")
    wake_and_launch()
    for _ in range(4):
        root, _ = dump_tree()
        if root is None:
            return fail(3, "app_dump_failed")
        activity = top_activity()
        texts = node_texts(root)
        if EXPECTED_ACCOUNT in " ".join(texts) and activity \
                and activity.endswith("MainActivity"):
            print(json.dumps({"ok": True, "installed": True,
                              "signed_in_expected_account": True}))
            return 0
        spot = find_button(
            root, lambda ts: any(t == "Get started" for t in ts))
        if spot:
            adb_shell("input", "tap", str(spot[0]), str(spot[1]))
            time.sleep(3)
            continue
        if EXPECTED_ACCOUNT in " ".join(texts):
            spot = find_button(
                root,
                lambda ts: any(t.startswith("Continue as") for t in ts))
            if spot:
                adb_shell("input", "tap", str(spot[0]), str(spot[1]))
                time.sleep(4)
                continue
        return fail(5, "sign_in_screen_not_recognized",
                    activity=activity)
    return fail(3, "sign_in_did_not_complete")


def cmd_code(match, type_focused, press_enter, verify_only=False):
    if not duo_present():
        return fail(3, "device_not_reachable_over_adb")
    if not package_version():
        return fail(3, "not_installed")
    wake_and_launch()
    code, err = lookup_code(match)
    if err == "unlock_needed":
        return fail(5, "unlock_needed")
    if err:
        return fail(4, err, match=match)
    if seconds_remaining() < 8:
        time.sleep(seconds_remaining() + 1.2)
        root, _ = dump_tree()
        fresh, err = (find_code_in_tree(root, match)
                      if root is not None else (None, "dump_failed"))
        if not fresh:
            return fail(4, "code_rotated_and_refetch_failed",
                        match=match)
        code = fresh
    remaining = int(seconds_remaining())
    if verify_only:
        print(json.dumps({"ok": True, "found": True, "match": match,
                          "code_length": len(code),
                          "seconds_remaining": remaining}))
    elif type_focused:
        type_into_focused(code, press_enter)
        print(json.dumps({"ok": True, "typed": True, "match": match,
                          "seconds_remaining": remaining}))
    else:
        print(json.dumps({"ok": True, "match": match, "code": code,
                          "seconds_remaining": remaining}))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    sub.add_parser("ensure-installed")
    code_parser = sub.add_parser("code")
    code_parser.add_argument("--match", required=True,
                             help="issuer or account label substring")
    code_parser.add_argument("--type-focused", action="store_true",
                             help="type into the focused PC window "
                                  "instead of printing the code")
    code_parser.add_argument("--press-enter", action="store_true")
    code_parser.add_argument("--verify-only", action="store_true",
                             help="confirm the matched code is "
                                  "readable without printing it")
    args = parser.parse_args(argv)
    try:
        if args.command == "status":
            return cmd_status()
        if args.command == "ensure-installed":
            return cmd_ensure_installed()
        return cmd_code(args.match, args.type_focused, args.press_enter,
                        args.verify_only)
    finally:
        if duo_present():
            cleanup()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
