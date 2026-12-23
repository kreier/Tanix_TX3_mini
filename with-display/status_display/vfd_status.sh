#!/usr/bin/env bash
# Tanix TX3 mini (Amlogic S905W, FD628 / OpenVFD) status display helper.
#
# Usage:
#   ./vfd_status.sh boot              # show "boot"
#   ./vfd_status.sh PLAY              # show "PLAY" and turn on play icon
#   ./vfd_status.sh icon wifi on      # toggle icon (on|off)
#   ./vfd_status.sh state sync        # preset state (boot|play|idle|sync|err|off|ready)
#
# Environment overrides:
#   VFD_SYSFS=/sys/class/leds/openvfd
#   VFD_STATUS_FILE=/run/tx3-status.txt
#   VFD_PY=./vfd_display.py
#   VFD_DRY_RUN=1

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VFD_SYSFS="${VFD_SYSFS:-/sys/class/leds/openvfd}"
VFD_STATUS_FILE="${VFD_STATUS_FILE:-/run/tx3-status.txt}"
VFD_PY="${VFD_PY:-${SCRIPT_DIR}/vfd_display.py}"
VFD_DRY_RUN="${VFD_DRY_RUN:-0}"

vfd_icon() {
    local name="$1"
    local action="$2" # on | off
    local target="${VFD_SYSFS}/led_${action}"

    if [[ "${VFD_DRY_RUN}" == "1" || ! -e "${target}" ]]; then
        echo "[VFD ICON] ${name} -> ${action}"
        return 0
    fi
    printf '%s\n' "${name}" > "${target}"
}

vfd_text() {
    local msg="$1"
    if [[ -n "${VFD_STATUS_FILE}" ]] && [[ -w "$(dirname "${VFD_STATUS_FILE}")" ]]; then
        printf '%s\n' "${msg}" > "${VFD_STATUS_FILE}" 2>/dev/null || true
    fi

    if [[ "${VFD_DRY_RUN}" == "1" ]]; then
        echo "[VFD TEXT] '${msg:0:4}'"
        return 0
    fi

    if [[ -f "${VFD_PY}" ]] && command -v python3 >/dev/null 2>&1; then
        python3 "${VFD_PY}" text "${msg}"
    else
        echo "[VFD TEXT] '${msg:0:4}' (no python3/vfd_display.py found)"
    fi
}

vfd_clear_state_icons() {
    for icon in play pause alarm; do
        vfd_icon "${icon}" off
    done
}

usage() {
    cat <<EOF
Usage: $(basename "$0") <command> [args]

Commands:
  boot | PLAY | <text>   Display a 4-char status string (scrolls if >4 chars)
  icon <name> <on|off>   Toggle an icon (play, pause, wifi, eth, usb, sd, alarm, setup, apps, hdmi, colon)
  state <preset>         Apply text + icon preset:
                           boot   -> "boot", state icons off
                           ready  -> "rdy ", play off, pause off
                           play   -> "PLAY", play on
                           idle   -> "IDLE", pause on
                           sync   -> "SYNC", play on
                           busy   -> "bUSY", play on
                           err    -> "Err ", alarm on
                           off    -> "OFF ", state icons off
  clear                  Clear state icons and display spaces
EOF
}

if [[ $# -lt 1 ]]; then
    usage
    exit 1
fi

case "$1" in
    -h|--help|help)
        usage
        ;;
    icon)
        if [[ $# -ne 3 ]]; then
            echo "Error: icon requires <name> <on|off>" >&2
            exit 1
        fi
        vfd_icon "$2" "$3"
        ;;
    clear)
        vfd_clear_state_icons
        vfd_text "    "
        ;;
    state)
        if [[ $# -ne 2 ]]; then
            echo "Error: state requires a preset name" >&2
            exit 1
        fi
        vfd_clear_state_icons
        case "$2" in
            boot)  vfd_text "boot" ;;
            ready) vfd_text "rdy " ;;
            play)  vfd_text "PLAY"; vfd_icon play on ;;
            idle)  vfd_text "IDLE"; vfd_icon pause on ;;
            sync)  vfd_text "SYNC"; vfd_icon play on ;;
            busy)  vfd_text "bUSY"; vfd_icon play on ;;
            err)   vfd_text "Err "; vfd_icon alarm on ;;
            off)   vfd_text "OFF " ;;
            *)
                echo "Error: unknown preset '$2'" >&2
                usage
                exit 1
                ;;
        esac
        ;;
    boot)
        vfd_clear_state_icons
        vfd_text "boot"
        ;;
    PLAY)
        vfd_clear_state_icons
        vfd_text "PLAY"
        vfd_icon play on
        ;;
    *)
        vfd_text "$*"
        ;;
esac
