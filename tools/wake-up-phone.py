"""Wake the phone and recover its broadcast through the shared server sequence.

Usage:
    python3 tools/wake-up-phone.py
"""

from nomix_clicker import Clicker, DEVICE_ID


def wake_up_the_phone(clicker: Clicker) -> None:
    result = clicker.wake_up()
    if not result.get("success"):
        raise RuntimeError(f"Wake-up failed: {result.get('message', 'unknown error')}")


def main() -> None:
    wake_up_the_phone(Clicker(DEVICE_ID))


if __name__ == '__main__':
    main()
