"""Wake, unlock, and restart the screen broadcast on a sleeping/locked device.

Mirrors the backend screen and broadcast recovery sequence.

Usage:
    python3 tools/wake-up-phone.py
    python3 tools/wake-up-phone.py --app-version 1.7.0
"""

import argparse
import re
from time import sleep

from nomix_clicker.clicker import Clicker
from nomix_clicker.environment import DEVICE_ID

HID_MAX = 32767
HID_CENTER = HID_MAX // 2
APP_NAME = "NMX Viewer"
SHORTCUTLESS_APP_VERSION = (1, 5, 2)
VERSION_PATTERN = re.compile(r"\d+(?:\.\d+)*")
SPOTLIGHT_COMBO = ["MetaLeft", "Space"]
KILL_COMBO = ["MetaLeft", "KeyE"]
BROADCAST_COMBO = ["MetaLeft", "KeyB"]
HOME_COMBO = ["MetaLeft", "KeyH"]
START_BROADCAST_OK = (16600, 19300)
STOP_DIALOG_CANCEL = (22586, 18662)
STOPPED_DIALOG_OK = (16384, 18000)
APP_BROADCAST_BUTTON = (HID_CENTER, HID_MAX * 69 // 100)
PICKER_DISMISS = (HID_CENTER, HID_MAX * 15 // 100)


def ensure_sent(result: dict) -> None:
    if not result.get("success"):
        raise RuntimeError(f"Recovery command failed: {result.get('message', 'unknown error')}")


def has_in_app_shortcuts(app_version: str | None) -> bool:
    match = VERSION_PATTERN.match(app_version.strip().lstrip("v")) if app_version else None
    parsed = tuple(int(part) for part in match.group().split(".")) if match else ()
    return not parsed or parsed < SHORTCUTLESS_APP_VERSION


def clear_system_alerts(clicker: Clicker) -> None:
    ensure_sent(clicker.key_combo(SPOTLIGHT_COMBO))
    sleep(1)
    ensure_sent(clicker.click(STOP_DIALOG_CANCEL))
    sleep(1)
    ensure_sent(clicker.key_combo(SPOTLIGHT_COMBO))
    sleep(1)
    ensure_sent(clicker.click(STOPPED_DIALOG_OK))
    sleep(1)
    ensure_sent(clicker.key_combo(["Escape"]))
    sleep(1)
    ensure_sent(clicker.key_combo(["Escape"]))
    sleep(3)


def open_app(clicker: Clicker) -> None:
    ensure_sent(clicker.key_combo(SPOTLIGHT_COMBO))
    sleep(3)
    ensure_sent(clicker.type(APP_NAME))
    sleep(3)
    ensure_sent(clicker.key_combo(["Enter"]))
    sleep(3)


def leave_to_home(clicker: Clicker) -> None:
    sleep(8)
    ensure_sent(clicker.key_combo(HOME_COMBO))
    sleep(1)
    ensure_sent(clicker.key_combo(HOME_COMBO))
    sleep(5)


def deliver_shortcut_sequence(clicker: Clicker) -> None:
    open_app(clicker)
    ensure_sent(clicker.key_combo(KILL_COMBO))
    sleep(3)
    ensure_sent(clicker.key_combo(BROADCAST_COMBO))
    sleep(3)
    ensure_sent(clicker.click(START_BROADCAST_OK))
    leave_to_home(clicker)


def deliver_tap_sequence(clicker: Clicker) -> None:
    open_app(clicker)
    ensure_sent(clicker.click(APP_BROADCAST_BUTTON))
    sleep(3)
    ensure_sent(clicker.click(PICKER_DISMISS))
    sleep(10)
    ensure_sent(clicker.click(APP_BROADCAST_BUTTON))
    sleep(3)
    ensure_sent(clicker.click(START_BROADCAST_OK))
    leave_to_home(clicker)


def wake_up_the_phone(clicker: Clicker, app_version: str | None = None) -> None:
    """Recover a missing stream; unknown app versions use the legacy shortcuts."""
    if clicker.get_screenshot() is not None:
        return

    ensure_sent(clicker.key_combo(HOME_COMBO))
    sleep(2)
    ensure_sent(clicker.key_combo(["Escape"]))
    sleep(2)
    clear_system_alerts(clicker)

    if has_in_app_shortcuts(app_version):
        deliver_shortcut_sequence(clicker)
    else:
        deliver_tap_sequence(clicker)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-version", help="NMX Viewer version; omitted or unknown uses Cmd+E/Cmd+B")
    args = parser.parse_args()
    wake_up_the_phone(Clicker(DEVICE_ID), app_version=args.app_version)


if __name__ == '__main__':
    main()
