# Tanix TX3 mini (with LED)

Archived configuration files, device tree blobs, uptime databases, and screenshots for the Tanix TX3 mini variant with a front LED indicator (no clock/segment display).

## Contents

- `img/20260921_fastfetch.png` — `fastfetch` output from September 2026 running Armbian OS 26.11.0 (`resolute`, `aarch64`) on kernel `6.18.51-ophub`.
- `boot/` — archived boot configuration from the earlier 2019 Linux setup (kernel 4.19):
  - `armbianEnv.txt` — Armbian U-Boot environment file.
    - *Note:* contains two `rootdev=` lines (`UUID=e4f3cef1-6360-464a-a70d-21cfd96b763c` followed by `LABEL=ROOTFS`); the second line overrides the first.
  - `uEnv.ini` — legacy U-Boot environment file.
    - *Note:* `dtb_name` references `/dtb/meson-gxl-s905x-khadas-vim.dtb` (S905X, rather than S905W).
  - `dtb.img` — archived device tree image (distinct from the two `.dtb` files in `dtb/`).
- `dtb/` — Amlogic S905W device tree blobs:
  - `meson-gxl-s905w-p281.dtb`
  - `meson-gxl-s905w-tx3-mini.dtb`
- `tuptime/` — SQLite uptime database snapshots from 2018–2026:
  - `tuptime.db`, `tuptime.db.backup`, `tuptime_old_format.db`
  - `tuptime_2019-11-15.db`, `tuptime_2019-11-23.db`, `tuptime_2026-09-21.db`
