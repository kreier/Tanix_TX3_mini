#!/usr/bin/env python3
"""
Python driver helper and CLI for the Tanix TX3 mini front LED display (FD628 / OpenVFD).

Backends (selected automatically unless --backend is specified):
  1. pipe   : writes `struct vfd_display_data` to /tmp/openvfd_service (OpenVFDService FIFO)
  2. sysfs  : toggles icons via /sys/class/leds/openvfd/led_{on,off}
  3. dryrun : prints what would be shown (safe for testing on any machine)

Note on `DISPLAY_MODE_*`:
  Check the enum values in your Armbian kernel/OpenVFD headers (`openvfd_drv.h`).
  Override via env var `VFD_MODE_TITLE` if your build uses a different integer value.
"""

from __future__ import annotations

import argparse
import os
import struct
import sys
import time
from pathlib import Path

DEFAULT_SYSFS_DIR = Path(os.environ.get("VFD_SYSFS", "/sys/class/leds/openvfd"))
DEFAULT_SERVICE_PIPE = Path(os.environ.get("VFD_PIPE", "/tmp/openvfd_service"))

# struct vfd_display_data (linux_openvfd):
#   uint16 mode
#   uint8  colon_on
#   uint8  temperature
#   time_date:      uint8 sec, min, hour, dow, day, month; uint16 year
#   time_secondary: uint8 sec, min, hour, _reserved
#   channel_data:   uint16 channel, channel_count
#   char string_main[512]
#   char string_secondary[128]
VFD_STRUCT_FMT = "<HBB6BH4B2H512s128s"

DISPLAY_MODE_NONE = int(os.environ.get("VFD_MODE_NONE", "0"))
DISPLAY_MODE_CLOCK = int(os.environ.get("VFD_MODE_CLOCK", "1"))
DISPLAY_MODE_DATE = int(os.environ.get("VFD_MODE_DATE", "2"))
DISPLAY_MODE_TEMPERATURE = int(os.environ.get("VFD_MODE_TEMPERATURE", "3"))
DISPLAY_MODE_TITLE = int(os.environ.get("VFD_MODE_TITLE", "4"))

KNOWN_ICONS = (
    "alarm",
    "apps",
    "colon",
    "eth",
    "hdmi",
    "pause",
    "play",
    "sd",
    "setup",
    "usb",
    "wifi",
)

# Best-effort substitutions for characters that look awkward on 7-segment LEDs.
SEG7_FRIENDLY = {
    "K": "k",
    "M": "n",
    "Q": "q",
    "V": "U",
    "W": "u",
    "X": "H",
    "Z": "2",
    "m": "n",
    "w": "u",
    "x": "H",
}


def sanitize_7seg(text: str, replace_hard: bool = False) -> str:
    """Normalize text for a 4-digit 7-segment LED panel."""
    if not replace_hard:
        return text
    return "".join(SEG7_FRIENDLY.get(ch, ch) for ch in text)


def pack_vfd_payload(
    mode: int,
    main_text: str = "",
    secondary_text: str = "",
    colon_on: int = 0,
    temperature: int = 0,
    hours: int = 0,
    minutes: int = 0,
    seconds: int = 0,
) -> bytes:
    """Pack a `struct vfd_display_data` buffer for OpenVFDService."""
    main_bytes = main_text.encode("ascii", errors="replace")[:511]
    sec_bytes = secondary_text.encode("ascii", errors="replace")[:127]
    return struct.pack(
        VFD_STRUCT_FMT,
        mode,
        colon_on & 1,
        temperature & 0xFF,
        seconds & 0xFF,
        minutes & 0xFF,
        hours & 0xFF,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        main_bytes,
        sec_bytes,
    )


class VfdDisplay:
    """High-level controller for the Tanix TX3 mini OpenVFD front display."""

    def __init__(
        self,
        sysfs_dir: Path = DEFAULT_SYSFS_DIR,
        service_pipe: Path = DEFAULT_SERVICE_PIPE,
        dry_run: bool = False,
        friendly_chars: bool = False,
    ) -> None:
        self.sysfs_dir = sysfs_dir
        self.service_pipe = service_pipe
        self.dry_run = dry_run
        self.friendly_chars = friendly_chars

    @property
    def has_sysfs(self) -> bool:
        return not self.dry_run and self.sysfs_dir.exists()

    @property
    def has_pipe(self) -> bool:
        return not self.dry_run and self.service_pipe.exists()

    def _write_pipe(self, payload: bytes) -> bool:
        if not self.has_pipe:
            return False
        # Open non-blocking so we never hang if OpenVFDService isn't reading.
        try:
            fd = os.open(str(self.service_pipe), os.O_WRONLY | os.O_NONBLOCK)
            try:
                os.write(fd, payload)
            finally:
                os.close(fd)
            return True
        except OSError as exc:
            print(f"[VFD WARN] Failed to write to {self.service_pipe}: {exc}", file=sys.stderr)
            return False

    def show_text(self, text: str, colon: bool = False) -> None:
        """Display up to 4 characters (padded right with spaces)."""
        cleaned = sanitize_7seg(text, replace_hard=self.friendly_chars)
        display_str = cleaned[:4].ljust(4)
        payload = pack_vfd_payload(
            mode=DISPLAY_MODE_TITLE,
            main_text=display_str,
            colon_on=1 if colon else 0,
        )
        if not self._write_pipe(payload):
            print(f"[VFD TEXT] |{display_str}|{' :' if colon else ''}")

    def show_clock(self, hours: int, minutes: int, colon: bool = True) -> None:
        """Display HH:MM in clock mode."""
        payload = pack_vfd_payload(
            mode=DISPLAY_MODE_CLOCK,
            main_text=f"{hours:02d}{minutes:02d}",
            hours=hours,
            minutes=minutes,
            colon_on=1 if colon else 0,
        )
        if not self._write_pipe(payload):
            sep = ":" if colon else " "
            print(f"[VFD CLOCK] |{hours:02d}{sep}{minutes:02d}|")

    def show_temp(self, celsius: int) -> None:
        """Display temperature in Celsius (e.g. `53c `)."""
        payload = pack_vfd_payload(
            mode=DISPLAY_MODE_TEMPERATURE,
            main_text=f"{celsius:2d}c ",
            temperature=max(0, min(255, int(celsius))),
        )
        if not self._write_pipe(payload):
            print(f"[VFD TEMP] |{celsius:2d}c |")

    def scroll(self, message: str, step_delay: float = 0.35, loops: int = 1) -> None:
        """Scroll a message longer than 4 characters across the display."""
        cleaned = sanitize_7seg(message, replace_hard=self.friendly_chars)
        if len(cleaned) <= 4:
            self.show_text(cleaned)
            return
        padded = f"    {cleaned}    "
        for _ in range(max(1, loops)):
            for i in range(len(padded) - 3):
                self.show_text(padded[i : i + 4])
                time.sleep(step_delay)

    def set_icon(self, icon: str, enabled: bool) -> None:
        """Turn a front-panel status icon on or off."""
        node = self.sysfs_dir / ("led_on" if enabled else "led_off")
        if self.has_sysfs and node.exists():
            try:
                node.write_text(f"{icon}\n", encoding="ascii")
                return
            except OSError as exc:
                print(f"[VFD WARN] Failed to write {node}: {exc}", file=sys.stderr)
        state = "ON" if enabled else "OFF"
        print(f"[VFD ICON] {icon} -> {state}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Control the Tanix TX3 mini OpenVFD front LED display."
    )
    parser.add_argument("--dry-run", action="store_true", help="Print actions instead of writing to hardware")
    parser.add_argument("--friendly-chars", action="store_true", help="Map hard-to-read letters for 7-segment LEDs")

    sub = parser.add_subparsers(dest="command", required=True)

    p_text = sub.add_parser("text", help="Show a short text string (max 4 chars)")
    p_text.add_argument("value", help='Text to display, e.g. "boot" or "PLAY"')
    p_text.add_argument("--colon", action="store_true", help="Turn colon on")

    p_scroll = sub.add_parser("scroll", help="Scroll a longer message across the 4-digit panel")
    p_scroll.add_argument("value", help="Message to scroll")
    p_scroll.add_argument("--delay", type=float, default=0.35, help="Seconds per character step")
    p_scroll.add_argument("--loops", type=int, default=1, help="Number of scroll passes")

    p_icon = sub.add_parser("icon", help="Toggle a front-panel icon")
    p_icon.add_argument("name", help=f"Icon name (e.g. {', '.join(KNOWN_ICONS)})")
    p_icon.add_argument("state", choices=("on", "off"), help="Desired state")

    p_temp = sub.add_parser("temp", help="Display CPU temperature in Celsius")
    p_temp.add_argument("celsius", type=int, help="Temperature value")

    sub.add_parser("clock", help="Show the current local time")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    vfd = VfdDisplay(dry_run=args.dry_run, friendly_chars=args.friendly_chars)

    if args.command == "text":
        vfd.show_text(args.value, colon=args.colon)
    elif args.command == "scroll":
        vfd.scroll(args.value, step_delay=args.delay, loops=args.loops)
    elif args.command == "icon":
        vfd.set_icon(args.name, args.state == "on")
    elif args.command == "temp":
        vfd.show_temp(args.celsius)
    elif args.command == "clock":
        now = time.localtime()
        vfd.show_clock(now.tm_hour, now.tm_min, colon=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
