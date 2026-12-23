#!/usr/bin/env python3
"""
Status display daemon for Tanix TX3 mini running Armbian + future second-brain workloads.

Behavior:
  - Displays "boot" briefly on startup.
  - Switches to "PLAY" once ready (or whatever is written to STATUS_FILE).
  - Periodically rotates between:
      1. Current status text from /run/tx3-status.txt (default: "PLAY")
      2. CPU temperature (e.g. "53c ")
      3. Local clock (HH:MM)
  - Updates hardware icons for network (eth/wifi) and high-temperature alarm.

Any script or app (including kreier/second-brain) can update the displayed state with:
    echo "SYNC" > /run/tx3-status.txt
    echo "IDLE" > /run/tx3-status.txt
    echo "Err " > /run/tx3-status.txt
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import time
from pathlib import Path

from vfd_display import VfdDisplay

DEFAULT_STATUS_FILE = Path(os.environ.get("VFD_STATUS_FILE", "/run/tx3-status.txt"))
THERMAL_PATH = Path("/sys/class/thermal/thermal_zone0/temp")
NET_DIR = Path("/sys/class/net")
TEMP_ALARM_C = 75

running = True


def _handle_stop(signum: int, _frame: object) -> None:
    global running
    running = False


def read_cpu_temp_c() -> int | None:
    try:
        raw = THERMAL_PATH.read_text(encoding="ascii").strip()
        return int(raw) // 1000
    except (OSError, ValueError):
        return None


def interface_is_up(prefix: str) -> bool:
    if not NET_DIR.exists():
        return False
    for iface in NET_DIR.iterdir():
        if not iface.name.startswith(prefix):
            continue
        operstate = iface / "operstate"
        try:
            if operstate.read_text(encoding="ascii").strip() == "up":
                return True
        except OSError:
            continue
    return False


def read_status(status_file: Path, default: str = "PLAY") -> str:
    try:
        value = status_file.read_text(encoding="ascii").strip()
        return value if value else default
    except OSError:
        return default


def update_icons(vfd: VfdDisplay, cpu_temp: int | None) -> None:
    vfd.set_icon("eth", interface_is_up("eth") or interface_is_up("end"))
    vfd.set_icon("wifi", interface_is_up("wlan"))
    vfd.set_icon("alarm", cpu_temp is not None and cpu_temp >= TEMP_ALARM_C)


def main() -> int:
    parser = argparse.ArgumentParser(description="Tanix TX3 mini VFD status monitor daemon")
    parser.add_argument("--status-file", type=Path, default=DEFAULT_STATUS_FILE)
    parser.add_argument("--interval", type=float, default=4.0, help="Seconds per display page")
    parser.add_argument("--boot-hold", type=float, default=3.0, help='Seconds to show "boot" at startup')
    parser.add_argument("--once", action="store_true", help="Run a single status cycle and exit")
    parser.add_argument("--dry-run", action="store_true", help="Preview output without touching hardware")
    args = parser.parse_args()

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    vfd = VfdDisplay(dry_run=args.dry_run, friendly_chars=True)

    vfd.show_text("boot")
    if not args.once:
        time.sleep(args.boot_hold)

    page = 0
    while running:
        temp_c = read_cpu_temp_c()
        update_icons(vfd, temp_c)
        state = read_status(args.status_file, default="PLAY")

        if page == 0:
            vfd.set_icon("play", state.upper() in {"PLAY", "SYNC", "BUSY"})
            vfd.set_icon("pause", state.upper() in {"IDLE", "HOLD", "PAUS"})
            if len(state) > 4:
                vfd.scroll(state, step_delay=0.35, loops=1)
            else:
                vfd.show_text(state)
        elif page == 1 and temp_c is not None:
            vfd.show_temp(temp_c)
        else:
            now = time.localtime()
            vfd.show_clock(now.tm_hour, now.tm_min, colon=True)

        if args.once:
            break

        page = (page + 1) % 3
        time.sleep(args.interval)

    vfd.set_icon("play", False)
    vfd.set_icon("pause", False)
    vfd.show_text("OFF ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
