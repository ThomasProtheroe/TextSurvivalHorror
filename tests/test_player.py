import pytest

import Items
import Player
import StandardItems


@pytest.mark.parametrize("health, expected", [
    (100, "Unhurt"),
    (99, "Bruised and Scratched"),
    (85, "Bruised and Scratched"),
    (84, "Injured"),
    (60, "Injured"),
    (59, "Seriously Injured"),
    (35, "Seriously Injured"),
    (34, "Grievously Wounded"),
    (10, "Grievously Wounded"),
    (9, "Dying"),
    (1, "Dying"),
    (0, "Dead"),
])
def test_condition_labels(health, expected):
    p = Player.Player()
    p.health = health
    assert p.getCondition() == expected


@pytest.mark.parametrize("spirit, expected", [
    (100, "Saint Like"),
    (90, "Saint Like"),
    (89, "Good"),
    (70, "Good"),
    (69, "Lukewarm"),
    (50, "Lukewarm"),
    (49, "Corrupt"),
    (30, "Corrupt"),
    (29, "Evil"),
    (1, "Evil"),
    (0, "Satanic"),
])
def test_spirit_labels(spirit, expected):
    p = Player.Player()
    p.spirit = spirit
    assert p.getSpirit() == expected


@pytest.mark.parametrize("intoxication, expected", [
    (0, "Sober"),
    (1, "Buzzed"),
    (19, "Buzzed"),
    (20, "Drunk"),
    (39, "Drunk"),
    (40, "Hammered"),
    (64, "Hammered"),
    (65, "Blacking Out"),
    (89, "Blacking Out"),
    (90, "Near Lethal"),
    (100, "Near Lethal"),
])
def test_intoxication_labels(intoxication, expected):
    p = Player.Player()
    p.intoxication = intoxication
    assert p.getIntoxication() == expected


def test_stats_are_clamped_to_their_range():
    p = Player.Player()
    p.heal(50)
    assert p.health == 100
    p.takeDamage(250)
    assert p.health == 0

    p.increaseIntox(130)
    assert p.intoxication == 100
    p.decreaseIntox(500)
    assert p.intoxication == 0

    p.increaseSpirit(10)
    assert p.spirit == 100
    p.decreaseSpirit(101)
    assert p.spirit == 0


def test_take_damage_marks_the_hit_and_reports_condition():
    p = Player.Player()
    assert p.tookHit is False
    message = p.takeDamage(20)
    assert p.health == 80
    assert p.tookHit is True
    assert message == "You are Injured."


def test_begin_turn_resets_flags_and_recalculates_armor():
    p = Player.Player()
    jacket = StandardItems.LeatherJacket()
    p.addItem(jacket)
    jacket.equip(p)
    p.intoxication = 20
    p.isDefending = True
    p.tookHit = True

    p.beginTurn()

    assert p.isDefending is False
    assert p.tookHit is False
    # 10 from the jacket plus a quarter of the intoxication level.
    assert p.armorRating == 15


def test_armor_rating_without_armor_comes_only_from_intoxication():
    p = Player.Player()
    p.intoxication = 40
    assert p.calcArmorRating() == 10


def test_adding_identical_unstackable_items_increments_quantity():
    p = Player.Player()
    first = StandardItems.Flask()
    second = StandardItems.Flask()
    p.addItem(first)
    p.addItem(second)

    assert list(p.inventory) == [first.keywords]
    assert p.inventory[first.keywords] is first
    assert first.quantity == 2
    assert first.currentLocation is p


def test_adding_stackable_items_adds_their_quantity():
    p = Player.Player()
    ammo = StandardItems.RevolverAmmo()
    more_ammo = StandardItems.RevolverAmmo(**{"quantity": 3})
    p.addItem(ammo)
    p.addItem(more_ammo)
    assert p.inventory[ammo.keywords].quantity == 4


def test_removing_one_of_several_unstackable_items_keeps_the_rest():
    p = Player.Player()
    flask = StandardItems.Flask()
    p.addItem(flask)
    p.addItem(StandardItems.Flask())

    p.removeItem(flask)

    assert p.inventory[flask.keywords].quantity == 1


def test_removing_an_item_unequips_it():
    p = Player.Player()
    axe = StandardItems.Axe()
    jacket = StandardItems.LeatherJacket()
    p.addItem(axe)
    p.addItem(jacket)
    axe.equip(p)
    jacket.equip(p)
    assert p.mainHand is axe and p.offHand is axe and p.armor is jacket

    p.removeItem(axe)
    p.removeItem(jacket)

    assert p.mainHand is None
    assert p.offHand is None
    assert p.armor is None
    assert p.inventory == {}


def test_restricted_player_cannot_fight_or_move():
    p = Player.Player()
    p.restrictPlayer("You are tied to the chair.")
    assert p.attack(object()) == "You are tied to the chair."
    assert p.heavyAttack(object()) == "You are tied to the chair."
    assert p.reload() == "You are tied to the chair."
    assert p.defend() == "You are tied to the chair."

    p.unrestrictPlayer()
    assert p.defend() == ("You take a defensive stance.", True)
    assert p.isDefending is True


def test_heavy_attack_without_a_weapon():
    p = Player.Player()
    assert p.heavyAttack(object()) == "You are not holding a weapon."


def test_reload_requires_a_gun():
    p = Player.Player()
    assert p.reload() == "You are not holding anything."

    knife = StandardItems.KitchenKnife()
    p.addItem(knife)
    knife.equip(p)
    assert p.reload() == "You are not holding a gun."


def test_wait_passes_the_turn():
    assert Player.Player().wait() == ("You wait.", True)


def test_pursuing_enemies_only_includes_chasers_in_adjacent_rooms(room):
    import AreasFeatures
    from helpers import connect_rooms, make_enemy

    hallway = AreasFeatures.Area("Hallway", ["A hallway."])
    connect_rooms(room, hallway)
    chaser = make_enemy("Chaser", "chaser,enemy")
    idler = make_enemy("Idler", "idler,enemy")
    hallway.spawnEnemy(chaser, 2)
    hallway.spawnEnemy(idler, 2)
    chaser.isChasing = True

    p = Player.Player()
    p.currentLocation = room

    assert p.getPursuingEnemies() == [chaser]
    assert p.getActingEnemies() == []


def test_item_quantity_display_in_inventory_command():
    import Commands

    p = Player.Player()
    assert Commands.inventory(p) == "You are not carrying anything."

    p.addItem(StandardItems.Flask())
    p.addItem(StandardItems.Flask())
    p.addItem(Items.Key("Brass Key", "A key.", "A key is here.", "key,brass key"))

    listing = Commands.inventory(p)
    assert listing.startswith("Your current inventory:\n")
    assert "Flask Of Scotch (2)\n" in listing
    assert "Brass Key\n" in listing
