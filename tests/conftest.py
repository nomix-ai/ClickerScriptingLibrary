"""Shared test doubles."""

import pytest


class FakeClicker:
    """Records taps and typed text; every action reports success."""

    def __init__(self):
        self.clicked = []
        self.typed = []
        self.combos = []
        self.swipes = []
        self.app_actions = []

    def app_switcher(self) -> dict:
        self.app_actions.append("app-switcher")
        return {"success": True}

    def dismiss_app(self) -> dict:
        self.app_actions.append("app-dismiss")
        return {"success": True}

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
        self.swipes.append((args, kwargs))
        return {"success": True}


@pytest.fixture
def fake_clicker():
    return FakeClicker()
