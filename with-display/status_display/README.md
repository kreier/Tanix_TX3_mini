# Tanix TX3 mini Status Display Scripts

Helper shell and Python scripts to drive the front 4-digit 7-segment LED display (FD628 controller via OpenVFD) on a **Tanix TX3 mini** running Armbian (`ophub/amlogic-s9xxx-armbian`).

## Files

- `vfd_status.sh` — shell wrapper for quick state changes (`boot`, `PLAY`, presets, icons).
- `vfd_display.py` — Python 3 library & CLI supporting 4-char text, scrolling text, clock, temperature, and status icons.
- `status_daemon.py` — lightweight daemon that shows `boot` on startup, reads `/run/tx3-status.txt`, rotates between status / CPU temp / clock, and updates network/alarm icons.
- `tx3-vfd-status.service` — `systemd` unit file to start it automatically on boot and show `OFF ` on shutdown.

## 1. Enable OpenVFD on Armbian

On `ophub` Armbian images, enable the `tx3-mini` profile:

```bash
sudo armbian-openvfd 18
```

Verify that `/sys/class/leds/openvfd/` exists and check if your `OpenVFDService` FIFO `/tmp/openvfd_service` is running.

> **Note:** Exact `DISPLAY_MODE_*` enum numbers can vary between forks of `linux_openvfd`. Check `openvfd_drv.h` on your system and override `VFD_MODE_TITLE` if needed.

## 2. Quick Test (with dry-run fallback)

```bash
chmod +x vfd_status.sh vfd_display.py status_daemon.py

# Safe preview on any machine
VFD_DRY_RUN=1 ./vfd_status.sh boot
VFD_DRY_RUN=1 ./vfd_status.sh PLAY
VFD_DRY_RUN=1 ./vfd_status.sh state sync
python3 vfd_display.py --dry-run scroll "SECOND BRAIN READY"

# Real hardware (on the TX3 mini)
./vfd_status.sh boot
./vfd_status.sh PLAY
./vfd_status.sh icon wifi on
```

## 3. Install as a Boot Service

```bash
sudo mkdir -p /opt/tx3-status
sudo cp vfd_status.sh vfd_display.py status_daemon.py /opt/tx3-status/
sudo chmod +x /opt/tx3-status/vfd_status.sh /opt/tx3-status/vfd_display.py /opt/tx3-status/status_daemon.py
sudo cp tx3-vfd-status.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tx3-vfd-status.service
```

## 4. Suggested Status Codes for `kreier/second-brain`

Since the TX3 mini only has a **4-digit 7-segment display**, keep codes short and uppercase/lowercase-friendly:

| Display | Meaning | Icon |
| --- | --- | --- |
| `boot` | Linux / service starting | — |
| `rdy ` | Ready, waiting for requests | — |
| `PLAY` | Active / healthy service running | `play` ON |
| `IDLE` | Idle / sleeping between jobs | `pause` ON |
| `SYNC` | Syncing notes / git pull / push | `play` ON |
| `IndH` / `bUSY` | Indexing / embedding / processing | `play` ON |
| `bAcP` | Running backup | `usb` or `sd` ON |
| `Err ` | Error / failed health check | `alarm` ON |
| `OFF ` | Shutting down cleanly | all state icons OFF |

Any script, cron job, or hook in `second-brain` can update the screen in one line:

```bash
echo "SYNC" > /run/tx3-status.txt
```

Or from Python:

```python
from vfd_display import VfdDisplay

vfd = VfdDisplay(friendly_chars=True)
vfd.show_text("PLAY")
vfd.set_icon("play", True)
```
