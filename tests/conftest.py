"""Shared fixtures for the game's test suite.

The game modules live in ``Main/`` and import each other by bare module name
(``import Items``), so that folder is put on ``sys.path`` here. Audio playback
and the pause that follows a travel sound are replaced with no-ops so the
tests run quickly and without a sound device.
"""

import os
import sys

import pytest

MAIN_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Main")
if MAIN_DIR not in sys.path:
    sys.path.insert(0, MAIN_DIR)

import pyglet  # noqa: E402
import pyglet.media  # noqa: E402,F401  (pyglet exposes this through a lazy proxy)

import AreasFeatures  # noqa: E402
import Enemies  # noqa: E402
import Items  # noqa: E402
import Parser  # noqa: E402
import Player  # noqa: E402
import StandardFeatures  # noqa: E402
import StateControl  # noqa: E402

from helpers import connect_rooms, make_enemy, outcome, play_turn  # noqa: E402,F401


class FakeSource(object):
    """Stands in for a pyglet media source."""

    def __init__(self, path):
        self.path = path
        self.played = False

    def play(self):
        self.played = True


@pytest.fixture(autouse=True)
def silent_media(monkeypatch):
    """Replace sound loading and the travel-sound delay with no-ops."""
    loaded = []

    def fake_load(path, *args, **kwargs):
        source = FakeSource(path)
        loaded.append(source)
        return source

    monkeypatch.setattr(sys.modules["pyglet.media"], "load", fake_load)
    monkeypatch.setattr(AreasFeatures.time, "sleep", lambda seconds: None)
    return loaded


@pytest.fixture
def best_luck(monkeypatch):
    """Every random roll returns its lowest value: attacks hit, damage is minimal."""
    low = lambda a, b: a  # noqa: E731
    for module in (Items, Enemies, AreasFeatures):
        monkeypatch.setattr(module, "randint", low)


@pytest.fixture
def worst_luck(monkeypatch):
    """Every random roll returns its highest value: attacks miss, damage is maximal."""
    high = lambda a, b: b  # noqa: E731
    for module in (Items, Enemies, AreasFeatures):
        monkeypatch.setattr(module, "randint", high)


@pytest.fixture
def room():
    return AreasFeatures.Area("Test Room", ["A plain test room."], **{"size": 3})


@pytest.fixture
def player(room):
    p = Player.Player()
    p.currentLocation = room
    return p


@pytest.fixture
def simulation():
    """A fresh tutorial (combat simulator) game and a parser bound to it."""
    state = StateControl.newSimulationState()
    parser = Parser.Parser()
    parser.loadState(state)
    return state, parser
