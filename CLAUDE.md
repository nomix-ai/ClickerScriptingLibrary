# ClickerScriptingLibrary

iOS device automation via Nomix Clicker API. Scripts simulate touch input and use AI screen recognition to navigate apps.

## Packaging

This is a pip-installable package (`nomix-clicker`), src-layout, built with setuptools.

```bash
pip install -e .          # local development (editable)
python3 -m build          # build wheel + sdist into dist/
```

Config is resolved at import time: env vars (`NOMIX_API_KEY`, `NOMIX_DEVICE_ID`, `NOMIX_API_URL`) take precedence, then a `config.json` in the current working directory, next to the entry script or one level above it, or the repo root for editable installs (or an explicit `NOMIX_CONFIG` path), then built-in defaults.

## Running examples

Example scripts live in `examples/` and require the package installed. Run directly:

```bash
python3 examples/notes.py
```

## Project structure

```
pyproject.toml           — package metadata + dependencies (replaces requirements.txt)
src/nomix_clicker/
  __init__.py            — public API exports (Clicker, Agent, parse_screen, check_app, ...)
  clicker.py             — Clicker class (swipe, click, type)
  recognition.py         — Screen, Element, parse_screen(), check_app()
  actions.py             — high-level helpers (open_app, chance_tap, post_comment, etc.)
  agent.py               — Agent class (autonomous AI task runner)
  api_helper.py          — low-level HTTP calls to Nomix API (don't use directly)
  environment.py         — config resolution (env vars > config.json > defaults)
  config_handler.py      — config.json loader with auto-reload every 300s
examples/
  notes.py               — safe reference implementation (open Notes, type a note)
  ai_agent.py            — autonomous AI agent task runner
  upload_media.py        — send a photo/video to the iPhone's Photos
tools/                   — device utilities (restart, wake-up, airplane mode, screen
                           viewing); may drop the device stream — not example material
config.json              — API_URL, API_KEY, DEVICE_ID (found via the config search path, gitignored)
```

## Imports

Import from the top-level package (or from submodules — both work):

```python
from nomix_clicker import (
    Clicker, Agent, Screen, Element, AppCheck, parse_screen, check_app,
    open_app, close_app, swipe_feed, swipe_back, is_ad, chance_tap,
    post_comment, upload_media, random_sleep, find_and_click, DEVICE_ID,
)
```

## Coordinate system

HID absolute coordinates: **0–32767** on both axes. Device-independent, same for all screen sizes.

| Point | Coords |
|---|---|
| Top-left | (0, 0) |
| Center | (16383, 16383) |
| Bottom-right | (32767, 32767) |

- Swipe distance: typically 6000–8000 units
- `Element.center` and `Element.bbox` are already in this coordinate space
- `bbox` format from API: `[y_min, x_min, y_max, x_max]`

## API reference

### Clicker

```python
clicker = Clicker(device_id: str)
clicker.device_id: str                        # stored device ID

clicker.click(coords: tuple[int, int], duration: int = 100, *, randomize: bool = False, screen: bool = False)
# Taps at coords (combined move+click in one call). duration = hold time in ms.

clicker.double_tap(coords: tuple[int, int], duration: int = 50, gap: int = 100, *, randomize: bool = False, screen: bool = False)
# Double-taps at coords in one device-timed action. duration = hold time of
# each tap in ms; gap = pause between taps in ms (0-500).

clicker.swipe(coords: tuple[int, int], up: int = 0, down: int = 0, left: int = 0, right: int = 0, duration: int = 300, *, screen: bool = False)
# Swipe from coords in given direction(s). Distance in HID units.
clicker.swipe(direction: "up" | "down" | "left" | "right", *, distance: "short" | "normal" | None = None, screen: bool = False)
# Randomized server swipe gesture in a direction.

clicker.type(text: str, delay: int = 0, *, screen: bool = False)
# Type text on device keyboard. Max 10000 chars and 180 s of typing; returns once
# all of it is sent. delay = ms between characters (0 = fastest safe pace).

clicker.key_combo(codes: list[str], *, screen: bool = False)
# Press a key combination of up to 4 keys, e.g. ["MetaLeft", "Space"] for Spotlight.
# Keys pressed in order, released in reverse.

clicker.show_keyboard(*, screen: bool = False)
# Toggle the iOS on-screen keyboard (e.g. to tap emoji the hardware keyboard can't type).

clicker.get_screenshot() -> bytes | None
# Latest JPEG frame from the device stream, or None if no frame (stream down).
# Raises requests.HTTPError on 401/403 — an auth problem, not a missing frame.
```

Under the hood `Clicker.click` calls `POST /{device_id}/tap` (combined move+click with a device-settle delay), `double_tap` calls `POST /{device_id}/double-tap` (both taps timed locally by the device), and coordinate `swipe` calls `POST /{device_id}/move` (absolute coordinate movement). The server answers an action once it is sent to the device, not when the device finishes it.

Action methods don't raise — they return `{"success": True, "message": str, ...}`, or on failure `{"success": False, "message": str}` plus `status_code` (for any HTTP error response), the server's `code`, and `outcome` when known. `outcome` is `not_sent` (nothing reached the device; safe to retry), `partial` or `unknown` (the device may have run some or all of it; check the screen before retrying). Network errors always carry one: `not_sent` when the connection never opened, `unknown` for a timeout or a connection dropped mid-request. A proxy error page (5xx without JSON) and an AI quota refusal of a `screen=True` action also report `unknown`.

`screen=True` makes the server wait for the action to play out and add a fresh `screen_state` (one AI recognition request, counted against the quota) to the result; it is `None` when no frame arrived in time. `Screen.from_dict(result["screen_state"])` turns it into a `Screen`.

### Screen recognition

```python
screen = parse_screen(device: str | Clicker, retries: int = 3, retry_delay: float = 3.0) -> Screen | None
# Calls POST /{device_id}/screen-state. Timeout: 60s per attempt; transient
# errors are retried up to `retries` times with `retry_delay`s between attempts.
# Uses AI vision to parse the current screen into structured elements.
# Returns None on network/timeout errors (no try/except needed in scripts).
# Auth/quota errors (401/403/429) are not retried — fix the key or quota.

check = check_app(device: str | Clicker, app_name: str, retries: int = 3, retry_delay: float = 3.0) -> AppCheck | None
# Calls POST /{device_id}/app-check. Cheap yes/no: is app_name in the foreground?
# Returns AppCheck(matches, detected_app_name, latency), or None on error.
# Same retry / auth-quota rules as parse_screen.

screen.app_name: str           # e.g. "Calculator"
screen.description: str        # natural language screen description
screen.elements: list[Element] # all detected UI elements
screen.latency: float          # API processing time in seconds

screen.find(*keywords: str, interactive_only: bool = True) -> tuple | None
# Keywords are tried in order — the first keyword matching any element wins
# (case-insensitive substring match), so earlier keywords take priority.
# Returns center coords (x, y) or None.

screen.find_and_click(clicker: Clicker, *keywords: str, interactive_only: bool = True) -> bool
# Find element and tap it. Returns True if found and tapped.

screen.contains(*keywords: str) -> bool
# Check if any keyword appears in description or any element content.
```

### Element

```python
@dataclass(frozen=True)
class Element:
    idx: int              # index in elements list
    type: str             # "icon" | "button" | "text" | "input" | "image" | "toggle" | "tab" | "other"
    content: str          # text/label of the element
    interactivity: bool   # whether it's tappable
    center: tuple[int, int]              # (x, y) in HID coords
    bbox: tuple[int, int, int, int]      # (y_min, x_min, y_max, x_max) in HID coords
    location: str         # "status-bar" | "top-left" | "top-center" | "top-right" |
                          # "center" | "bottom-left" | "bottom-center" | "bottom-right" | "navigation-bar"

    is_interactive: bool  # property, same as interactivity
    x: int                # property, center[0]
    y: int                # property, center[1]
```

### High-level actions

```python
open_app(clicker: Clicker, app_name: str, retries: int = 3) -> Screen | None
# From any screen: Home (Cmd+H), Spotlight (Cmd+Space), replaces the query with
# app_name, Enter — the AI agent's sequence. Retries up to `retries` times.
# Confirms with check_app (cheap yes/no), not a full parse_screen. On success
# returns Screen(app_name=..., elements=[]) — call parse_screen when you need UI.

close_app(clicker: Clicker, retries: int = 3) -> bool
# Force-quit: POST app-switcher (absolute) → app-dismiss → home tap — same path as the
# panel close-app rail / agent kill_app. Confirms Home Screen via check_app.

find_and_click(clicker: Clicker, *keywords: str, interactive_only: bool = True) -> bool
# Get screen + find element + tap in one call. Returns False if not found.

swipe_feed(clicker: Clicker) -> None
# Swipe up to the next feed item (vertical scroll).

swipe_back(clicker: Clicker) -> None
# iOS swipe-back gesture (swipe right from left edge).

random_sleep(min_s: float = 0.3, max_s: float = 0.8) -> None
# Sleep for a random duration to simulate human behavior.

is_ad(screen: Screen) -> bool
# Returns True if screen contains ad indicators.

chance_tap(clicker: Clicker, screen: Screen, name: str, chance: float) -> bool
# With probability `chance`, finds button `name` on screen and taps it.
# Returns True if tapped.

post_comment(
    clicker: Clicker,
    text: str,
    input_keywords: str | list[str],       # keyword(s) to find the input field
    submit_keyword: str | list[str],       # keyword(s) to find the submit button
    cached_coords: dict | None = None,  # pass {} to cache across calls
) -> bool
# Finds comment input, types text, submits. Caches coords for repeat use.
# Leaves the comments sheet open — dismissing it is app-specific and up to
# the caller (e.g. swipe_back or a targeted tap).

upload_media(clicker: Clicker, path: str | Path, timeout: float = 300, interval: float = 2.0) -> dict | None
# Sends a photo (JPEG, PNG, HEIC) or video (MP4, MOV, max 500 MB) to the
# iPhone's Photos and waits until the phone saves it (polls every `interval`s).
# NMX Viewer must be broadcasting on the phone — it collects the file.
# Returns the media item ({id, kind, filename, sha256, size, status, ...})
# once saved; the file is then the newest item in Photos, ready to post.
# Returns None if the upload is rejected (413/415/429), the phone fails to
# save it, or the total `timeout` budget expires (upload + polling).
# Best-effort withdrawal can take up to 5 additional seconds; a failed withdrawal
# or a lost upload response can leave the file queued. Zero timeout skips upload.
# A missing local file raises FileNotFoundError.
```

### Agent (autonomous AI)

```python
agent = Agent(device_id: str)

agent.execute(task: str, timezone: str | None = None) -> str
# Start a new autonomous task. Returns task_id. timezone = IANA name the agent
# reads the time in (e.g. "Europe/Moscow"); the server defaults to UTC.
# Only one task per device at a time (409 if already running).

agent.get_active() -> dict | None
# The task running on the device right now (started by any client), or None.

agent.get_status(task_id: str | None = None) -> dict
# Get task status. Uses current_task_id if none provided.

agent.cancel(task_id: str | None = None) -> dict

agent.poll(task_id: str | None = None, interval: float = 1.0) -> str | None
# Poll until completion, printing step events. Blocks until the task leaves
# pending/running, then returns the task result. Tolerates up to 2 consecutive
# transient poll errors, raises on the 3rd. No timeout — cancel externally
# via agent.cancel() if needed.

agent.run(task: str, timezone: str | None = None) -> str | None
# Convenience: execute + poll. On Ctrl-C or any error, cancels the task
# (best effort) and re-raises.
```

Task statuses: `pending` → `running` → `completed` | `failed` | `cancelled` | `interrupted`.
There is no step limit — a stuck task must be cancelled explicitly.

### Environment

```python
DEVICE_ID: str   # from NOMIX_DEVICE_ID env var or config.json
API_URL: str     # default: https://panel.nomixclicker.com/clicker/v1
API_KEY: str     # sent as X-API-Key header
```

These constants are import-time snapshots. API calls resolve the URL and key per
request (`environment.get_api_url()` / `get_api_key()`), so editing config.json
takes effect on the 300s reload cycle without restarting the process.

### Low-level API (nomix_clicker/api_helper.py)

Available but rarely needed directly — most are wrapped by `Clicker`:

```python
tap(device_id, coords, duration=100)                        # POST /{id}/tap
double_tap(device_id, coords, duration=50, gap=100)         # POST /{id}/double-tap
click(device_id, duration=300)                              # POST /{id}/click
move(device_id, start, end, is_pressed=False, duration=300) # POST /{id}/move
type_text(device_id, text, delay=0)                         # POST /{id}/keyboard/type
key_combo(device_id, codes)                                 # POST /{id}/keyboard/combo
show_keyboard(device_id)                                    # POST /{id}/keyboard/show
scroll(device_id, direction, distance=300, duration=500)    # POST /{id}/scroll (distance 1-1000, at cursor position)
# every action above also takes screen=True (adds ?screen=true)
airplane_mode_pulse(device_id, coords)                      # POST /{id}/airplane-mode/pulse (two taps 10 s apart, timed on the Clicker)
# actions wait up to 250 s: the server queues a command for up to 240 s
get_screen_state(device_id)                                 # POST /{id}/screen-state
check_app(device_id, app_name)                              # POST /{id}/app-check
app_switcher(device_id, mode="absolute")                    # POST /{id}/app-switcher
app_dismiss(device_id)                                      # POST /{id}/app-dismiss
get_stream(device_id)                                       # POST /{id}/stream (LiveKit url + subscribe-only token)
get_screenshot(device_id)                                   # GET /{id}/screenshot
send_media(device_id, path)                                 # POST /{id}/media (multipart, raises on HTTP errors)
list_media(device_id)                                       # GET /{id}/media (latest files, newest first)
delete_media(device_id, media_id)                           # DELETE /{id}/media/{media_id} (withdraw a queued file)
get_devices()                                               # GET /devices
get_status(device_id)                                       # GET /{id}/status
restart(device_id)                                          # POST /{id}/restart
run_agent(device_id, task, timezone=None)                   # POST /{id}/agent/run
get_active_agent_task(device_id)                            # GET /{id}/agent (None when no task runs)
```

## HTTP API error codes

| Code | Meaning |
|---|---|
| 200 | Success |
| 400 | Command: parameters can't be executed on the device |
| 401 | Invalid API key |
| 403 | Device belongs to another user; command: control permission denied |
| 404 | Device does not exist; agent: no active task; screenshot/screen-state: no frame |
| 409 | Agent: device already has a running task; command: interrupted |
| 413 | Media: file is over 500 MB |
| 415 | Media: file is not JPEG, PNG, HEIC, MP4 or MOV |
| 421 | Media: sent to a node instead of `https://panel.nomixclicker.com` |
| 422 | Invalid request payload (e.g. out-of-range values) |
| 429 | AI request quota exceeded; command: control capacity exceeded; media: device queue already holds 2048 MB |
| 502 | Vision API unavailable / no frame |
| 503 | Command: device offline or delivery uncertain; device node or stream backend unreachable |
| 504 | Command: expired before it was sent |
| 507 | Media: server is low on disk space |

## Script template

```python
from time import sleep

from nomix_clicker import (
    Clicker, parse_screen, DEVICE_ID,
    open_app, swipe_feed, swipe_back, is_ad, chance_tap, random_sleep, find_and_click,
)


def main():
    clicker = Clicker(DEVICE_ID)

    if not open_app(clicker, "app_name"):
        return

    sleep(2)

    for _ in range(20):
        screen = parse_screen(clicker)
        if not screen:
            continue

        # screen.find("button_name") -> (x, y) or None
        # screen.contains("keyword") -> bool
        # is_ad(screen) -> bool
        # chance_tap(clicker, screen, "like", 0.25) -> bool
        # find_and_click(clicker, "button") -> bool
        # swipe_back(clicker)

        random_sleep(0.5, 2.0)


if __name__ == "__main__":
    main()
```

## Conventions

- **No `raise_for_status()`** on action endpoints (click, swipe, type) — `_post_action` turns refusals into `success: False` dicts. Only use on read/query endpoints (parse_screen, get_status, get_devices) and the media endpoints — `upload_media()` turns those errors into `None`.
- **Error handling**: `parse_screen()` returns `None` on error — just check `if not screen:`.
- **Timing**: always add `random_sleep()` between interactions for human-like variance.
- **Screen reuse**: fetch once with `screen = parse_screen(clicker)`, then call `screen.find()`, `screen.contains()`, `screen.find_and_click()` multiple times. Use the standalone `find_and_click(clicker, ...)` only when you need a fresh screen capture.
- **Reference implementation**: `examples/notes.py` (safe, offline). Examples must not toggle Wi-Fi, airplane mode, or the screen broadcast — that can drop the device stream the automation runs over. Scripts that do (device utilities) live in `tools/` instead.
