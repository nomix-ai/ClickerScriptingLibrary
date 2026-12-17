import time
from dataclasses import dataclass

import requests

from .api_helper import check_app as request_app_check
from .api_helper import get_screen_state
from .clicker import Clicker


@dataclass(frozen=True)
class AppCheck:
    """Result of a cheap foreground-app check."""

    matches: bool
    detected_app_name: str
    latency: float


@dataclass(frozen=True)
class Element:
    """A single UI element on screen."""

    idx: int
    type: str
    content: str
    interactivity: bool
    center: tuple[int, int]
    bbox: tuple[int, int, int, int]
    location: str

    @property
    def is_interactive(self) -> bool:
        return self.interactivity

    @property
    def x(self) -> int:
        return self.center[0]

    @property
    def y(self) -> int:
        return self.center[1]

    def __str__(self) -> str:
        return f"[{self.type}] {self.content} @ {self.center}"

    @classmethod
    def from_dict(cls, d: dict) -> "Element":
        return cls(
            idx=d.get("idx", 0),
            type=d.get("type", ""),
            content=d.get("content") or "",  # content is nullable in the API
            interactivity=bool(d.get("interactivity")),
            center=tuple(d.get("center", (0, 0))),
            bbox=tuple(d.get("bbox", (0, 0, 0, 0))),
            location=d.get("location", ""),
        )


@dataclass
class Screen:
    """Snapshot of the device screen."""

    app_name: str
    description: str
    elements: list[Element]
    latency: float

    def find(self, *keywords: str, interactive_only: bool = True) -> tuple | None:
        """Find an element by keywords; returns its center coords.

        Keywords are tried in order — the first keyword that matches any
        element wins, so earlier keywords take priority.
        """
        for kw in keywords:
            kw_lower = kw.lower()
            if not kw_lower:
                continue  # '' is a substring of everything
            for el in self.elements:
                if kw_lower in el.content.lower():
                    if interactive_only and not el.is_interactive:
                        continue
                    return el.center
        return None

    def find_and_click(self, clicker: Clicker, *keywords: str, interactive_only: bool = True) -> bool:
        """Find element by keywords and click it. Returns True only if the tap succeeded."""
        coords = self.find(*keywords, interactive_only=interactive_only)
        if not coords:
            return False
        return bool(clicker.click(coords).get("success"))

    def contains(self, *keywords: str) -> bool:
        """Check if any keyword appears in description or any element (substring)."""
        for kw in keywords:
            kw_lower = kw.lower()
            if not kw_lower:
                continue  # '' is a substring of everything
            if kw_lower in self.description.lower():
                return True
            if any(kw_lower in el.content.lower() for el in self.elements):
                return True
        return False

    @classmethod
    def from_dict(cls, d: dict) -> "Screen":
        return cls(
            app_name=d.get("app_name", ""),
            description=d.get("screen_description", ""),
            elements=[Element.from_dict(e) for e in d.get("elements", [])],
            latency=d.get("latency", 0.0),
        )


def parse_screen(device: "str | Clicker", retries: int = 3, retry_delay: float = 3.0) -> Screen | None:
    """Get current screen state. Returns None on error.

    Retries up to `retries` times on transient errors (502, timeouts, etc.)
    with `retry_delay` seconds between attempts.
    """
    device_id = device.device_id if isinstance(device, Clicker) else device
    print("Parsing screen...")
    for attempt in range(1, retries + 1):
        try:
            start = time.monotonic()
            screen = Screen.from_dict(get_screen_state(device_id))
            elapsed = time.monotonic() - start
            print(
                f"Parsing done in {elapsed:.1f}s | app={screen.app_name}"
                f" | {screen.description} | {len(screen.elements)} elements"
            )
            return screen
        except requests.RequestException as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status in (401, 403, 429):
                print(f"ERROR: parse_screen failed with HTTP {status} — not retrying (check API key / quota).")
                return None
            if attempt < retries:
                print(f"WARNING: parse_screen attempt {attempt}/{retries} failed: {e} — retrying in {retry_delay:.0f}s...")
                time.sleep(retry_delay)
            else:
                print(f"ERROR: parse_screen failed after {retries} attempts: {e}")
    return None


def check_app(
    device: "str | Clicker",
    app_name: str,
    retries: int = 3,
    retry_delay: float = 3.0,
) -> AppCheck | None:
    """Ask whether app_name is in the foreground. Returns None on error.

    If the server omits the foreground name, detected_app_name is the
    requested name on a match and an empty string otherwise.
    Uses POST /{device_id}/app-check — much cheaper than parse_screen.
    Retries transient errors the same way parse_screen does.
    """
    device_id = device.device_id if isinstance(device, Clicker) else device
    print(f"Checking foreground app == '{app_name}'...")
    for attempt in range(1, retries + 1):
        try:
            start = time.monotonic()
            data = request_app_check(device_id, app_name)
            elapsed = time.monotonic() - start
            matches = bool(data.get("matches"))
            result = AppCheck(
                matches=matches,
                detected_app_name=str(data.get("detected_app_name") or (app_name if matches else "")),
                latency=float(data.get("latency") or elapsed),
            )
            print(
                f"App check done in {elapsed:.1f}s | matches={result.matches}"
                f" | detected={result.detected_app_name or '?'}"
            )
            return result
        except requests.RequestException as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status in (401, 403, 429):
                print(f"ERROR: check_app failed with HTTP {status} — not retrying (check API key / quota).")
                return None
            if attempt < retries:
                print(f"WARNING: check_app attempt {attempt}/{retries} failed: {e} — retrying in {retry_delay:.0f}s...")
                time.sleep(retry_delay)
            else:
                print(f"ERROR: check_app failed after {retries} attempts: {e}")
    return None
