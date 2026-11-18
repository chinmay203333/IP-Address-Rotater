"""Rotate the Tor exit IP of the Tor Browser that is already running.

Sends SIGNAL NEWNYM to Tor Browser's own tor process on a timer, then checks
the new exit IP through Tor Browser's SOCKS port. Only reads torrc files;
never modifies Tor Browser and never starts a second tor.
"""
import argparse
import collections
import datetime as dt
import os
import re
import sys
import time
import uuid

import requests
from stem import Signal, SocketError
from stem.control import Controller

MIN_INTERVAL = 15
DEFAULT_INTERVAL = 120
RETRY_SECONDS = 10
FAILED_RETRY = 20   # s before retrying after a failed exit check
DEFAULT_CONTROL_PORT = 9151
DEFAULT_SOCKS_PORT = 9150
CHECK_URL = "https://check.torproject.org/api/ip"
CHECK_TIMEOUT = 90  # s; a fresh bridged circuit can take over 45 s to build
RECENT_WINDOW = 50  # a repeat of any of the last 50 exit IPs is rejected
MAX_TRIES = 6       # NEWNYM attempts per rotation before accepting a repeat
NEWNYM_GAP = 11     # Tor accepts one NEWNYM per 10 s

# Relative folders (under a Tor Browser root) that may hold torrc files.
TOR_DIRS = [os.path.join("Browser", "TorBrowser", "Tor"),
            os.path.join("TorBrowser", "Tor")]
TORRC_NAMES = ["torrc-defaults", "torrc"]


def tor_browser_roots(tb_dir=None):
    """Candidate Tor Browser install roots, most specific first."""
    home = os.path.expanduser("~")
    roots = [tb_dir] if tb_dir else []
    roots += [
        os.path.join(home, "Desktop", "Tor Browser"),
        os.path.join(home, "Downloads", "Tor Browser"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Tor Browser"),
        r"C:\Program Files\Tor Browser",
        r"C:\Program Files (x86)\Tor Browser",
    ]
    return [r for r in roots if r]


def torrc_files(tb_dir=None):
    """Existing torrc files, in the order they should be consulted."""
    found = []
    for root in tor_browser_roots(tb_dir):
        for rel in TOR_DIRS:
            for name in TORRC_NAMES:
                path = os.path.join(root, rel, name)
                if os.path.isfile(path):
                    found.append(path)
        data = os.path.join(root, "Browser", "TorBrowser", "Data", "Tor", "torrc")
        if os.path.isfile(data):
            found.append(data)
        if found:
            break  # use the first Tor Browser install that has any torrc
    return found


def port_from_torrc(paths, option, default):
    """Return the port of the first `option` line that has a numeric port."""
    pattern = re.compile(r"^\s*" + option + r"\s+(\S+)", re.M)
    for path in paths:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        for value in pattern.findall(text):
            port = value.rsplit(":", 1)[-1]  # handles "127.0.0.1:9151" too
            if port.isdigit():
                return int(port)
    return default


def connect(control_port):
    """Open and authenticate the control connection (stem cookie auth)."""
    controller = Controller.from_port(address="127.0.0.1", port=control_port)
    try:
        controller.authenticate()
    except Exception:
        controller.close()
        raise
    return controller


def check_exit(socks_port):
    """Fetch the exit IP through Tor Browser's SOCKS port on a fresh circuit."""
    token = uuid.uuid4().hex  # unique SOCKS credentials -> Tor isolates the stream
    proxy = f"socks5h://{token}:{token}@127.0.0.1:{socks_port}"
    r = requests.get(CHECK_URL, proxies={"http": proxy, "https": proxy}, timeout=CHECK_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    return data["IP"], data["IsTor"]


def rotate_once(controller, socks_port, recent):
    """NEWNYM until the exit IP is not in `recent` (or MAX_TRIES). Returns (ip, is_tor, tries)."""
    for tries in range(1, MAX_TRIES + 1):
        if tries > 1:
            time.sleep(NEWNYM_GAP)
        controller.signal(Signal.NEWNYM)
        ip, is_tor = check_exit(socks_port)
        if ip not in recent:
            break
    recent.append(ip)
    return ip, is_tor, tries


def stamp():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("interval", nargs="?", type=int, default=DEFAULT_INTERVAL,
                        help=f"seconds between rotations (default {DEFAULT_INTERVAL}, min {MIN_INTERVAL})")
    parser.add_argument("--tb-dir", help="Tor Browser root folder (optional; auto-detected)")
    parser.add_argument("--control-port", type=int, help="override control port")
    parser.add_argument("--socks-port", type=int, help="override SOCKS port")
    parser.add_argument("--log", help="append output to this file (for hidden background runs)")
    args = parser.parse_args()
    if args.interval < MIN_INTERVAL:
        parser.error(f"interval must be at least {MIN_INTERVAL} seconds (Tor rate-limits NEWNYM)")
    if args.log:
        sys.stdout = open(args.log, "a", buffering=1, encoding="utf-8")
    recent = collections.deque(maxlen=RECENT_WINDOW)

    paths = torrc_files(args.tb_dir)
    control_port = args.control_port or port_from_torrc(paths, "ControlPort", DEFAULT_CONTROL_PORT)
    socks_port = args.socks_port or port_from_torrc(paths, "SocksPort", DEFAULT_SOCKS_PORT)
    print(f"[{stamp()}] torrc read: {paths or 'none found, using defaults'}")
    print(f"[{stamp()}] control port {control_port}, SOCKS port {socks_port}, "
          f"rotating every {args.interval}s. Ctrl+C to stop.")

    controller = None
    try:
        while True:
            started = time.monotonic()
            try:
                if controller is None:
                    controller = connect(control_port)
                    print(f"[{stamp()}] connected to Tor Browser control port")
                ip, is_tor, tries = rotate_once(controller, socks_port, recent)
                note = f" (tries={tries})" if tries > 1 else ""
                print(f"{stamp()} | {ip} | IsTor={is_tor}{note}", flush=True)
                # Period is measured from the start of each rotation, not the end.
                time.sleep(max(0, args.interval - (time.monotonic() - started)))
            except requests.RequestException as e:
                # Control port fine but the exit check failed; keep rotating.
                # (Checked first: RequestException is also an IOError subclass.)
                print(f"[{stamp()}] exit check failed: {e.__class__.__name__}: {e}", flush=True)
                time.sleep(FAILED_RETRY)  # retry soon so one bad check doesn't leave a long gap
            except (SocketError, OSError) as e:
                # Tor Browser not running, or control connection dropped.
                if controller is not None:
                    controller.close()
                controller = None
                print(f"[{stamp()}] Tor Browser not reachable ({e.__class__.__name__}: {e}). "
                      f"Retrying in {RETRY_SECONDS}s. Is Tor Browser running?")
                time.sleep(RETRY_SECONDS)
    except KeyboardInterrupt:
        print(f"\n[{stamp()}] stopped.")
    finally:
        if controller is not None:
            controller.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
