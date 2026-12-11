#!/usr/bin/env python3
"""v2.0 Rev A test station: one command per card (bring-up automation, stage 1).

Runs on the Linux host the dev carrier is plugged into (it needs `esptool`
and `mpremote`, e.g. in a venv). For one card it:

1. waits for the card's USB (Espressif 303a:1001 ROM / 303a:4001 MicroPython);
2. blank card (ROM, 303a:1001): reads the chip, revision, PSRAM, flash and
   MAC with esptool, then erases and writes stock MicroPython;
3. card already on the expected MicroPython: re-test only. --reflash (or a
   wrong version) asks the operator for BOOT+RESET to reach the ROM;
4. copies boot.py + v2_selftest.py, resets, runs the self-test with the
   station's jumper setup (default: dev carrier JP2/JP3 = GND, the 6 J3
   loopback jumpers fitted, JP6 fitted);
5. asks the operator the visual CHECK items when run from a terminal;
6. saves the full report and appends one line to the unit record.

The unit record (board serial <-> MAC) and the reports stay on the station,
outside every repository (docs/v2-test-procedure.md step 5.3). Default:
~/m2-companion-units/.

Station files (copy these next to this script, or pass --fw-dir):
    boot.py, v2_selftest.py      from v2/firmware/
    ESP32_GENERIC_S3-*.bin       stock MicroPython (v2/firmware/README.md)

Usage:
    v2_station.py V2A0004                  # full run
    v2_station.py V2A0004 --reflash        # force a reflash (BOOT+RESET by hand)
    v2_station.py V2A0004 --no-loopback    # J3 loopback jumpers not fitted
"""

import argparse
import csv
import datetime
import glob
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BYID = "/dev/serial/by-id"
ROM_GLOB = BYID + "/usb-Espressif_USB_JTAG_serial_debug_unit_*-if00"
MPY_GLOB = BYID + "/usb-Espressif_Systems_Espressif_Device_*-if00"
MPY_VERSION = "1.29.0"
FIELDS = ["date", "board_serial", "mac", "chip", "chip_rev", "flash", "psram",
          "firmware", "selftest", "notes"]


def log(msg):
    print("[station] " + msg, flush=True)


def tool(name, venv):
    """Find esptool / mpremote: --venv bin dir first, then PATH."""
    if venv:
        p = Path(venv).expanduser() / "bin" / name
        if p.exists():
            return str(p)
    p = shutil.which(name)
    if not p:
        sys.exit("station: '%s' not found (pass --venv <venv dir>)" % name)
    return p


def run(cmd, timeout=120, check=True):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError("%s timed out after %d s (card not answering: press RESET "
                           "on the carrier and re-run)" % (" ".join(cmd[:4]), timeout))
    out = r.stdout + r.stderr
    if check and r.returncode != 0:
        raise RuntimeError("%s failed (%d):\n%s" % (" ".join(cmd[:3]), r.returncode, out[-2000:]))
    return out


def ports():
    """(kind, path, mac) for every Espressif port present."""
    found = []
    for p in glob.glob(ROM_GLOB):
        m = re.search(r"unit_([0-9A-Fa-f:]{17})-if00", p)
        found.append(("rom", p, m.group(1).lower() if m else None))
    for p in glob.glob(MPY_GLOB):
        m = re.search(r"Device_([0-9a-f]{12})", p)
        mac = ":".join(m.group(1)[i:i + 2] for i in range(0, 12, 2)) if m else None
        found.append(("mpy", p, mac))
    return found


def wait_port(kind=None, mac=None, timeout=30):
    """Wait for a port of `kind` ('rom' / 'mpy' / None = any), optionally of `mac`.
    A blank card's ROM reboots every 2-3 s, so its port comes and goes."""
    end = time.time() + timeout
    while time.time() < end:
        for k, p, m in ports():
            if (kind is None or k == kind) and (mac is None or m == mac):
                return k, p, m
        time.sleep(0.2)
    raise RuntimeError("no %s port%s within %d s" % (kind or "Espressif",
                       " for " + mac if mac else "", timeout))


def esptool_cmd(esptool, port, *args, attempts=15):
    """Retry while the port flaps (blank card ROM boot loop)."""
    last = ""
    for _ in range(attempts):
        if not os.path.exists(port):
            time.sleep(0.3)
            continue
        r = subprocess.run([esptool, "--chip", "esp32s3", "--port", port,
                            "--connect-attempts", "3", *args],
                           capture_output=True, text=True, timeout=300)
        last = r.stdout + r.stderr
        if r.returncode == 0:
            return last
        time.sleep(0.3)
    raise RuntimeError("esptool %s failed:\n%s" % (args[0], last[-2000:]))


def chip_info(text):
    def grab(rx):
        m = re.search(rx, text)
        return m.group(1).strip() if m else ""
    return {
        "chip": grab(r"Chip type:\s*([^\n(]+)").strip() + " " + grab(r"Chip type:.*\((QFN\d+)\)"),
        "chip_rev": grab(r"\(revision (v[\d.]+)\)"),
        "psram": grab(r"Embedded PSRAM ([^,\n]+)"),
        "flash": grab(r"Detected flash size:\s*(\S+)") + " " + grab(r"Flash type set in eFuse:\s*(\w+)"),
        "mac": grab(r"MAC:\s*([0-9a-f:]{17})"),
    }


def mpy(mpremote, port, *args, timeout=120, check=True):
    return run([mpremote, "connect", port, *args], timeout=timeout, check=check)


def ask(question):
    if not sys.stdin.isatty():
        return None
    a = input("  >>> %s [y/n] " % question).strip().lower()
    return a.startswith("y")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("serial", help="board serial printed on the card, e.g. V2A0004")
    ap.add_argument("--fw-dir", default=str(HERE), help="boot.py, v2_selftest.py and the MicroPython .bin")
    ap.add_argument("--venv", default=os.environ.get("M2_STATION_VENV"),
                    help="venv with esptool + mpremote (default: $M2_STATION_VENV, then PATH)")
    ap.add_argument("--records", default="~/m2-companion-units", help="unit record + reports (outside any repo)")
    ap.add_argument("--reflash", action="store_true",
                    help="reflash a card that already runs MicroPython %s (needs BOOT+RESET by hand)" % MPY_VERSION)
    ap.add_argument("--no-loopback", action="store_true", help="J3 loopback jumpers not fitted")
    ap.add_argument("--no-signature", action="store_true", help="JP2/JP3 not on GND")
    ap.add_argument("--no-wifi", action="store_true", help="skip the WiFi scan")
    a = ap.parse_args()

    if not re.fullmatch(r"V\d[A-Z]\d{4}", a.serial):
        sys.exit("station: board serial looks wrong: %r (want e.g. V2A0004)" % a.serial)
    fw = Path(a.fw_dir).expanduser()
    bins = sorted(fw.glob("ESP32_GENERIC_S3-*-v%s.bin" % MPY_VERSION))
    for f in ("boot.py", "v2_selftest.py"):
        if not (fw / f).exists():
            sys.exit("station: %s missing in %s" % (f, fw))
    rec = Path(a.records).expanduser()
    (rec / "reports").mkdir(parents=True, exist_ok=True)
    esptool, mpremote = tool("esptool", a.venv), tool("mpremote", a.venv)
    t0 = time.time()
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    report = [("# %s  %s" % (a.serial, stamp))]

    # 1. find the card
    log("waiting for the card on USB ...")
    kind, port, mac = wait_port(timeout=60)
    others = [p for p in ports() if p[2] != mac]
    if others:
        sys.exit("station: more than one Espressif device connected: %s" % [o[1] for o in ports()])
    log("found %s (%s), MAC %s" % (kind, "ROM / blank" if kind == "rom" else "MicroPython", mac))

    # 2. a card that already runs the right MicroPython is only re-tested;
    # a blank card (ROM port) is flashed. Getting from MicroPython back to
    # the ROM needs BOOT+RESET by hand: machine.bootloader() does a CPU-only
    # reset with the USB PHY still on TinyUSB, and the card goes silent
    # until RESET (seen on V2A0004, 2026-12-11).
    need_flash = kind == "rom" or a.reflash
    if kind == "mpy":
        v = mpy(mpremote, port, "exec", "import sys; print(sys.implementation.version)",
                check=False, timeout=20)
        if "(%s, " % MPY_VERSION.replace(".", ", ") not in v:
            need_flash = True
        if not need_flash:
            log("MicroPython %s already on the card: re-test only (--reflash to flash)" % MPY_VERSION)

    info = {"mac": mac}
    if need_flash:
        if not bins:
            sys.exit("station: no ESP32_GENERIC_S3-*-v%s.bin in %s" % (MPY_VERSION, fw))
        if kind == "mpy":
            log("OPERATOR: hold BOOT (SW2), tap RESET (SW1), release BOOT  - waiting 120 s ...")
            kind, port, _ = wait_port("rom", mac, timeout=120)
        log("reading chip / flash / PSRAM ...")
        out = esptool_cmd(esptool, port, "flash-id")
        info = chip_info(out)
        report += ["", "## esptool flash-id", out.strip()]
        log("%s rev %s, flash %s, PSRAM %s" % (info["chip"], info["chip_rev"], info["flash"], info["psram"]))
        log("erasing + writing %s ..." % bins[-1].name)
        esptool_cmd(esptool, port, "erase-flash")
        time.sleep(1)
        out = esptool_cmd(esptool, port, "write-flash", "-z", "0", str(bins[-1]))
        if "Hash of data verified" not in out:
            sys.exit("station: flash verify not reported:\n" + out[-1500:])
        kind, port, _ = wait_port("mpy", mac, timeout=30)
        time.sleep(1)

    # 3. bring-up files + self-test
    log("copying boot.py + v2_selftest.py, reset")
    mpy(mpremote, port, "cp", str(fw / "boot.py"), ":", "+", "cp", str(fw / "v2_selftest.py"), ":",
        "+", "reset", check=True)
    kind, port, _ = wait_port("mpy", mac, timeout=20)
    time.sleep(2)
    args = "signature=%s, loopback=%s, loop01=%s, wifi=%s" % (
        not a.no_signature, not a.no_loopback, not a.no_loopback, not a.no_wifi)
    log("self-test: main(%s) - watch the LEDs now:" % args)
    log("  card: red D4 blinks 5x, green D3 on; carrier: D5 blinks 5x, D6 3 short + 1 long")
    out = mpy(mpremote, port, "exec", "import v2_selftest as t; t.main(%s)" % args, timeout=240, check=False)
    print(out, flush=True)
    report += ["", "## self-test main(%s)" % args, out.strip()]
    m = re.search(r"SUMMARY\s+PASS (\d+)\s+FAIL (\d+)\s+SKIP (\d+)\s+CHECK (\d+)", out)
    result = re.search(r"RESULT\s+(\w+)", out)
    summary = ("PASS %s FAIL %s SKIP %s CHECK %s" % m.groups()) if m else "NO SUMMARY"
    verdict = result.group(1) if result else "ERROR"

    # 4. operator CHECK items (terminal only)
    notes = []
    answers = [("card LEDs: red D4 blinked 5x and green D3 on", "LEDs"),
               ("carrier D5 blinked 5x (LED_1#)", "D5"),
               ("carrier D6 gave 3 short + 1 long (WAKE#, JP6 fitted)", "D6")]
    for q, tag in answers:
        r = ask(q)
        if r is None:
            notes.append("%s unconfirmed" % tag)
        elif not r:
            notes.append("%s NOT OK" % tag)
            verdict = "FAIL"
    if all(n.endswith("unconfirmed") for n in notes) and notes:
        notes = ["visual CHECKs not confirmed (no terminal)"]
    notes.append("W_DISABLE2/JP5 toggle not run")

    # 5. record
    row = {"date": datetime.date.today().isoformat(), "board_serial": a.serial,
           "mac": info.get("mac") or mac, "chip": info.get("chip", ""),
           "chip_rev": info.get("chip_rev", ""), "flash": info.get("flash", ""),
           "psram": info.get("psram", ""),
           "firmware": "MicroPython %s" % MPY_VERSION,
           "selftest": "%s (%s)" % (verdict, summary),
           "notes": "; ".join(notes) + ("; reflashed" if need_flash else "; firmware kept")}
    units = rec / "units.csv"
    new = not units.exists()
    with open(units, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    rp = rec / "reports" / ("%s-%s.txt" % (a.serial, stamp))
    rp.write_text("\n".join(report) + "\n")

    print()
    print("=" * 64)
    print("  %s   %s   %s" % (a.serial, verdict, summary))
    print("  MAC %s   chip %s %s   %d s" % (row["mac"], row["chip"], row["chip_rev"], time.time() - t0))
    print("  record: %s" % units)
    print("  report: %s" % rp)
    print("=" * 64)
    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()
