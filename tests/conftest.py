"""Shared test doubles."""

import pytest


class FakeClicker:
    """Records taps and typed text; every action reports success."""

    def __init__(self):
        self.clicked = []
        self.typed = []
        self.combos = []
        self.switcher_modes = []
        self.dismisses = 0

    def click(self, coords, duration=100):
        self.clicked.append(coords)
        return {"success": True}

    def type(self, text):
        self.typed.append(text)
        return {"success": True}

    def key_combo(self, codes):
        self.combos.append(codes)
        return {"success": True}

    def swipe(self, *args, **kwargs):
        return {"success": True}

    def app_switcher(self, mode="absolute", *, screen=False):
        self.switcher_modes.append(mode)
        return {"success": True}

    def app_dismiss(self, *, screen=False):
        self.dismisses += 1
        return {"success": True}


@pytest.fixture
def fake_clicker():
    return FakeClicker()
