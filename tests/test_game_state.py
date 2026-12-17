import os

import pytest

import AreasFeatures
import Parser
import StateControl

from helpers import play_turn


def reachable_areas(start):
    """Every area reachable from ``start`` through links that have a destination."""
    seen = []
    pending = [start]
    while pending:
        area = pending.pop()
        if area in seen:
            continue
        seen.append(area)
        for link in area.connectedAreas.values():
            if link.destination is not None and link.destination not in seen:
                pending.append(link.destination)
    return seen


# --- Building the worlds --------------------------------------------------------

def test_new_game_starts_in_the_prologue():
    state = StateControl.newGameState()
    assert state.player.currentLocation.name == "Bedroom"
    assert state.areaList == [state.player.currentLocation]
    assert state.introText
    assert state.returnOnEnter is False


def test_training_starts_in_the_armory_with_intro_text():
    state = StateControl.newSimulationState()
    assert state.player.currentLocation.name == "Armory"
    assert state.introText.startswith("Welcome to the tutorial!")
    assert state.backgroundMusic is None


def test_tutorial_map_is_fully_connected():
    state = StateControl.newSimulationState()
    names = sorted(area.name for area in reachable_areas(state.player.currentLocation))
    assert names == sorted([
        "Armory", "Arena", "Library Foyer", "Library - East Wing", "Archives",
        "Library - West Wing", "Basement Entrance", "Generator Room", "Utilities Room",
        "Maintenance Closet", " ",
    ])


@pytest.mark.parametrize("factory", [StateControl.newGameState, StateControl.newSimulationState])
def test_every_door_pair_is_linked_back_to_its_sibling(factory):
    state = factory()
    for area in reachable_areas(state.player.currentLocation):
        for link in area.connectedAreas.values():
            if isinstance(link, AreasFeatures.Door) and link.siblingLink is not None:
                assert link.siblingLink.siblingLink is link
                assert link.siblingLink.destination is area or link.siblingLink.destination is None


def test_load_zone_replaces_the_area_list():
    state = StateControl.newSimulationState()
    new_area = AreasFeatures.Area("Elsewhere", ["Somewhere else."])
    state.loadZone(new_area)
    assert state.areaList == [new_area]
    assert state.player.currentLocation is new_area


# --- Playing through the tutorial ----------------------------------------------------

def test_tutorial_opening_moves(simulation):
    state, parser = simulation
    player = state.player

    play_turn(state, parser, "get axe")
    play_turn(state, parser, "get jacket")
    play_turn(state, parser, "wear jacket")
    play_turn(state, parser, "get key")
    assert player.mainHand.name == "Axe"
    assert player.armor.name == "Leather Jacket"

    text = play_turn(state, parser, "go north")
    assert player.currentLocation.name == "Arena"
    assert text.startswith("You open the door and step through.")

    assert play_turn(state, parser, "go south") == "It's locked. It won't budge."
    assert play_turn(state, parser, "go west") == "It's locked. It won't budge."

    play_turn(state, parser, "unlock west door")
    play_turn(state, parser, "go west")
    assert player.currentLocation.name == "Library Foyer"


def test_armory_sign_can_be_read(simulation):
    state, parser = simulation
    assert parser.parse("read sign").startswith("Tips for Newbies")


def test_gun_cages_stay_locked(simulation):
    state, parser = simulation
    assert parser.parse("open cages") == "The doors are locked and won't budge. There's no way to get in without a key."


def test_fighting_in_the_generator_room_with_fixed_dice(simulation, best_luck):
    state, parser = simulation
    for command in ("get axe", "get jacket", "wear jacket", "go north", "go east", "go south"):
        play_turn(state, parser, command)
    assert state.player.currentLocation.name == "Generator Room"
    room = state.player.currentLocation
    assert len(room.enemies) == 1

    for _ in range(10):
        if not room.enemies:
            break
        play_turn(state, parser, "attack")

    assert room.enemies == {}
    assert state.player.health > 0


# --- Saving and loading ----------------------------------------------------------

def test_save_and_load_round_trip(simulation, tmp_path, monkeypatch):
    monkeypatch.setattr(StateControl, "SAVEGAME_FILENAME", str(tmp_path / "save.json"))
    state, parser = simulation
    for command in ("get axe", "get flask", "drink flask", "go north"):
        parser.parse(command)

    assert parser.parse("save") == "Game saved."
    assert os.path.getsize(StateControl.SAVEGAME_FILENAME) > 0

    loaded = StateControl.loadState()

    assert loaded is not state
    assert loaded.introText == "Game Loaded"
    assert loaded.player.currentLocation.name == "Arena"
    assert loaded.player.intoxication == 10
    assert list(loaded.player.inventory) == ["axe,fire axe,weapon"]
    # Object identity is preserved inside the saved graph.
    assert loaded.player.mainHand is loaded.player.inventory["axe,fire axe,weapon"]

    new_parser = Parser.Parser()
    new_parser.loadState(loaded)
    assert new_parser.parse("go west") == "It's locked. It won't budge."


def test_loading_without_a_save_file_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(StateControl, "SAVEGAME_FILENAME", str(tmp_path / "missing.json"))
    with pytest.raises(FileNotFoundError):
        StateControl.loadState()
