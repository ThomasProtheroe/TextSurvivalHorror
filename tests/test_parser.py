import pytest

import Commands
import Parser


class RecordingCommands(object):
    """Records which command function the parser dispatched to, and with what."""

    def __init__(self, monkeypatch):
        self.calls = []
        for name in ("go", "use", "useOn", "get", "drop", "attack", "heavyAttack", "shoot", "reload",
                     "defend", "exorcise", "advance", "retreat", "equip", "wear", "openThing",
                     "closeThing", "unlock", "lock", "search", "drink", "eat", "wait", "read", "talk",
                     "ask", "push", "pull", "cut", "sleep", "look", "inventory", "displayHelp", "stats",
                     "devCommand"):
            monkeypatch.setattr(Commands, name, self._recorder(name))

    def _recorder(self, name):
        def record(*args):
            self.calls.append((name, args[1:] if args else ()))
            return "called " + name
        return record

    @property
    def last(self):
        return self.calls[-1]


@pytest.fixture
def recorder(monkeypatch):
    return RecordingCommands(monkeypatch)


@pytest.fixture
def parser(simulation):
    return simulation[1]


@pytest.mark.parametrize("text, expected_target", [
    ("go north", "north"),
    ("travel north", "north"),
    ("walk to door", "door"),
    ("run through gate", "gate"),
    ("move towards stairs", "stairs"),
])
def test_movement_verbs_dispatch_to_go(parser, recorder, text, expected_target):
    assert parser.parse(text) == "called go"
    assert recorder.last == ("go", (expected_target,))
    assert parser.command == "go"


@pytest.mark.parametrize("text, direction", [
    ("n", "north"), ("s", "south"), ("e", "east"), ("w", "west"),
    ("north", "north"), ("West", "west"),
])
def test_bare_directions_and_abbreviations(parser, recorder, text, direction):
    parser.parse(text)
    assert recorder.last == ("go", (direction,))
    assert parser.command == "go"


@pytest.mark.parametrize("verb", ["get", "take", "acquire", "grab", "fetch", "procure", "attain"])
def test_get_synonyms(parser, recorder, verb):
    parser.parse(verb + " fire axe")
    assert recorder.last == ("get", ("fire axe",))


@pytest.mark.parametrize("verb", ["search", "check", "scrutinize", "analyze", "inspect", "examine"])
def test_search_synonyms(parser, recorder, verb):
    parser.parse(verb + " desk")
    assert recorder.last == ("search", ("desk",))


@pytest.mark.parametrize("verb", ["inventory", "inv", "i", "items", "stuff"])
def test_inventory_synonyms(parser, recorder, verb):
    parser.parse(verb)
    assert recorder.last[0] == "inventory"


def test_input_is_case_insensitive(parser, recorder):
    parser.parse("GET The Fire AXE")
    assert recorder.last == ("get", ("fire axe",))


def test_single_preposition_is_dropped_from_target(parser, recorder):
    parser.parse("look at sign")
    assert recorder.last == ("look", ("sign",))


def test_use_on_splits_target_and_recipient(parser, recorder):
    parser.parse("use bent key on archives door")
    assert recorder.last == ("useOn", ("bent key", "archives door"))
    assert parser.command == "use on"
    assert parser.target == "bent key"
    assert parser.recipient == "archives door"


def test_ask_about_splits_person_and_topic(parser, recorder):
    parser.parse("ask priest about holy water")
    assert recorder.last == ("ask", ("priest", "holy water"))
    assert parser.command == "ask about"


def test_heavy_attack_is_a_two_word_command(parser, recorder):
    parser.parse("heavy attack demon")
    assert recorder.last == ("heavyAttack", ("demon",))
    assert parser.command == "heavy attack"


def test_advance_on_and_retreat_from_drop_the_preposition(parser, recorder):
    parser.parse("advance on hellhound")
    assert recorder.last == ("advance", ("hellhound",))
    parser.parse("retreat from hellhound")
    assert recorder.last == ("retreat", ("hellhound",))


def test_empty_input_returns_none(parser, recorder):
    assert parser.parse("") is None
    assert parser.parse("   ") is None
    assert recorder.calls == []


def test_unknown_command(parser, recorder):
    assert parser.parse("dance wildly") == "I don't understand that."
    assert recorder.calls == []


def test_last_action_is_recorded_on_the_player(simulation, recorder):
    state, parser = simulation
    parser.parse("n")
    assert state.player.lastAction == "go"
    parser.parse("defend")
    assert state.player.lastAction == "defend"
    parser.parse("gibberish")
    assert state.player.lastAction == "gibberish"


def test_parse_uses_real_commands_end_to_end(simulation):
    state, parser = simulation
    text, passed, sources = parser.parse("get axe")
    assert passed is True
    assert text.startswith("You lift the axe from the table.")
    assert state.player.mainHand.name == "Axe"
    assert len(sources) == 1

    assert parser.parse("look at nothing-here") == "There is nothing like that here."


def test_help_and_stats_need_no_target(simulation):
    state, parser = simulation
    assert parser.parse("help").startswith("List of common commands.")
    assert parser.parse("?").startswith("List of common commands.")
    stats = parser.parse("stats")
    assert "Condition: Unhurt" in stats
    assert "Main hand: Nothing" in stats


def test_dev_commands(simulation):
    state, parser = simulation
    assert parser.parse("/dev barneyismyhero") == "Hammered"
    assert state.player.intoxication == 100
    assert parser.parse("/dev cleanasawhistle") == "Sober"
    assert state.player.intoxication == 0
    assert parser.parse("/dev walkindude") == "The Antichrist"
    assert state.player.spirit == 0
    assert parser.parse("/dev dylanwantsagun") == "Now I just feel sorry for the demons."
    assert any(item.name == "Wesker's Revolver" or "revolver" in key
               for key, item in state.player.inventory.items())
