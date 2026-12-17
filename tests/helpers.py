"""Helpers shared by the test modules (building enemies and rooms, running turns)."""

import AreasFeatures  # noqa: F401
import Enemies
import Items
import StandardFeatures


def make_enemy(name="Ghoul", keywords="ghoul,enemy", **kwargs):
    corpse = Items.Corpse(
        name + " Corpse",
        "A dead " + name.lower() + ".",
        "The " + name.lower() + " corpse lies on the floor.",
        "corpse,body," + name.lower() + " corpse",
    )
    options = dict(maxHealth=50, minDamage=9, maxDamage=12, accuracy=50)
    options.update(kwargs.pop("stats", {}))
    return Enemies.Enemy(
        name,
        ["A hunched, grey-skinned " + name.lower() + "."],
        "A " + name.lower() + " is here.",
        keywords,
        options["maxHealth"],
        options["minDamage"],
        options["maxDamage"],
        options["accuracy"],
        corpse,
        **kwargs
    )


def connect_rooms(room_a, room_b, door_class=StandardFeatures.StandardOpenDoor, a_to_b_keywords="north,door",
                  b_to_a_keywords="south,door"):
    """Connect two areas with a pair of sibling doors and return (a_to_b, b_to_a)."""
    a_to_b = door_class(["A door leading onwards."], a_to_b_keywords)
    b_to_a = door_class(["A door leading back."], b_to_a_keywords)
    a_to_b.makeSibling(b_to_a)
    room_a.connect(room_b, a_to_b)
    room_b.connect(room_a, b_to_a)
    return a_to_b, b_to_a


def outcome(result):
    """Normalise a command result to (text, turnPassed, sources), as the GUI does."""
    if isinstance(result, tuple):
        if len(result) == 3:
            return result
        text, passed = result
        return text, passed, []
    return result, False, []


def play_turn(state, parser, command):
    """Run one player command and the enemy response, mirroring GUI.Window.parsePlayerInput."""
    p = state.player
    p.beginTurn()
    acting = p.getActingEnemies()
    pursuing = p.getPursuingEnemies()
    destination = p.currentLocation

    text, passed, _ = outcome(parser.parse(command))
    text = text or ""
    if passed:
        enemy_text, _ = Enemies.enemyAction(p, acting)
        text += "\n\n" + enemy_text
        if pursuing:
            text += Enemies.enemyMovement(pursuing, destination, p)
    return text
