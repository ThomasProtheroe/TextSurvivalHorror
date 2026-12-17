import AreasFeatures
import Commands
import Enemies
import StandardFeatures
import StandardItems

from helpers import connect_rooms, make_enemy, outcome


def armed(player, weapon):
    player.addItem(weapon)
    weapon.equip(player)
    return weapon


# --- Player attacks ---------------------------------------------------------------

def test_melee_attack_out_of_reach(player, room):
    armed(player, StandardItems.Axe())
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 2)
    assert Commands.attack(player, "ghoul") == "You are not within striking distance."
    assert ghoul.health == 50


def test_light_melee_hit_deals_weapon_damage(player, room, best_luck):
    armed(player, StandardItems.Axe())
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 1)

    text, passed, _ = Commands.attack(player, "ghoul")

    assert passed is True
    assert ghoul.health == 50 - 22
    assert text == "You swing your axe.\nYou hit the Ghoul! It appears to be injured."


def test_heavy_hit_does_extra_damage_and_can_stun(player, room, best_luck):
    armed(player, StandardItems.Axe())
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 1)

    text, passed, _ = Commands.heavyAttack(player, "ghoul")

    # 22 minimum damage * 1.15, rounded down.
    assert ghoul.health == 50 - 25
    assert ghoul.stunnedTimer == 2
    assert "It is dazed by the strength of your blow." in text
    assert text.endswith("It appears to be severely injured.")


def test_missed_attack(player, room, worst_luck, silent_media):
    armed(player, StandardItems.Axe())
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 1)

    text, passed, sources = Commands.attack(player, "ghoul")

    assert text == "You swing your axe.\nYou miss!"
    assert ghoul.health == 50
    assert [s.path for s in sources] == ["Sounds/Combat/MeleeMiss.mp3"]


def test_killing_an_enemy_leaves_its_corpse(player, room, best_luck):
    armed(player, StandardItems.Axe())
    player.intoxication = 10
    ghoul = make_enemy(stats={"maxHealth": 20})
    room.spawnEnemy(ghoul, 1)

    text, _, _ = Commands.attack(player, "ghoul")

    assert "The Ghoul falls to the ground dead." in text
    assert room.enemies == {}
    assert ghoul.corpse.keywords in room.itemsContained
    # Each kill sobers the player up a little.
    assert player.intoxication == 6


def test_attack_without_a_target_picks_the_closest_enemy(player, room, best_luck):
    armed(player, StandardItems.Axe())
    far = make_enemy("Far Ghoul", "ghoul,enemy")
    near = make_enemy("Near Ghoul", "ghoul,enemy")
    room.spawnEnemy(far, 3)
    room.spawnEnemy(near, 1)

    Commands.attack(player, "")

    assert near.health < near.maxHealth
    assert far.health == far.maxHealth


def test_attack_target_selection_prefers_the_weakest_at_equal_distance(player, room, best_luck):
    armed(player, StandardItems.Axe())
    healthy = make_enemy("Healthy Ghoul", "ghoul,enemy")
    wounded = make_enemy("Wounded Ghoul", "ghoul,enemy")
    room.spawnEnemy(healthy, 1)
    room.spawnEnemy(wounded, 1)
    wounded.health = 40

    Commands.attack(player, "ghoul")

    assert wounded.health == 40 - 22
    assert healthy.health == 50


def test_attacking_with_nothing_there(player, room):
    assert Commands.attack(player, "") == "There is nothing like that here."


# --- Ranged weapons ---------------------------------------------------------------

def test_shooting_uses_ammo_and_an_empty_gun_clicks(player, room, best_luck, silent_media):
    revolver = armed(player, StandardItems.Revolver())
    ghoul = make_enemy(stats={"maxHealth": 500})
    room.spawnEnemy(ghoul, 3)
    assert revolver.ammoRemaining == 4

    for expected_left in (3, 2, 1, 0):
        text, passed, _ = Commands.shoot(player, "ghoul")
        assert revolver.ammoRemaining == expected_left
        assert text.startswith("You open fire with your revolver.\nYou hit the Ghoul!")

    text, passed, sources = Commands.shoot(player, "ghoul")
    assert text == "You pull the trigger but nothing happens. Shit, it's empty..."
    assert [s.path for s in sources] == ["Sounds/Combat/EmptyGun.mp3"]
    assert ghoul.health == 500 - 4 * 35


def test_reload_consumes_matching_ammo(player):
    revolver = armed(player, StandardItems.Revolver())
    revolver.ammoRemaining = 0
    assert Commands.reload(player) == "You don't have any ammo."

    player.addItem(StandardItems.CrossbowBolt())
    assert Commands.reload(player) == "You don't have any ammo."

    ammo = StandardItems.RevolverAmmo()
    player.addItem(ammo)
    text, passed, sources = Commands.reload(player)

    assert text == "You reload the Revolver."
    assert revolver.ammoRemaining == 6
    assert ammo.keywords not in player.inventory


def test_heavy_attack_with_a_gun(player, room):
    armed(player, StandardItems.Revolver())
    room.spawnEnemy(make_enemy(), 1)
    assert Commands.heavyAttack(player, "ghoul") == "You are not holding a melee weapon."


def test_melee_weapon_cannot_shoot(player, room):
    knife = armed(player, StandardItems.KitchenKnife())
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 1)
    assert knife.shoot(ghoul, player) == "Try as you might, you can't find a good way to use your Kitchen Knife as a gun."


# --- Enemy behaviour ----------------------------------------------------------------

def test_enemy_advances_until_adjacent_then_attacks(player, room, best_luck):
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 3)

    text, _ = ghoul.takeAction(player)
    assert ghoul.distanceToPlayer == 2
    assert ghoul.isChasing is True
    assert text == "The Ghoul moves towards you.\n\nIt is a few meters away."

    ghoul.takeAction(player)
    assert ghoul.distanceToPlayer == 1

    player.beginTurn()
    text, _ = ghoul.takeAction(player)
    # Lowest roll always hits for minDamage + 1 = 10.
    assert text == "The Ghoul attacks you.\n It hits you! You are Bruised and Scratched."
    assert player.health == 90


def test_armor_and_intoxication_reduce_damage_taken(player, room, best_luck):
    jacket = StandardItems.LeatherJacket()
    player.addItem(jacket)
    jacket.equip(player)
    player.intoxication = 40
    ghoul = make_enemy(stats={"minDamage": 19, "maxDamage": 25})
    room.spawnEnemy(ghoul, 1)

    player.beginTurn()
    ghoul.takeAction(player)

    # Armor rating 10 + 40 * 0.25 = 20, so a 20 point hit is reduced by 20%.
    assert player.health == 100 - 16


def test_defending_and_weapon_defense_bonus_lower_enemy_accuracy(player, room):
    ghoul = make_enemy(stats={"accuracy": 50})
    room.spawnEnemy(ghoul, 1)
    assert ghoul.calcAttackAccuracy(player, "melee") == 50

    player.isDefending = True
    assert ghoul.calcAttackAccuracy(player, "melee") == 30

    armed(player, StandardItems.Axe())
    assert ghoul.calcAttackAccuracy(player, "melee") == 20
    assert ghoul.calcAttackAccuracy(player, "ranged") == 30


def test_stunned_enemy_loses_turns_then_recovers(player, room, best_luck):
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 1)
    ghoul.makeStunned(2, "The Ghoul is dazed.\n", "The Ghoul shakes it off.")

    assert ghoul.takeAction(player) == "The Ghoul is dazed.\n"
    assert ghoul.takeAction(player) == "The Ghoul is dazed.\n"
    assert ghoul.recovering is True

    text, _ = ghoul.takeAction(player)
    assert text.startswith("The Ghoul attacks you.")
    assert ghoul.recovering is False


def test_player_advance_and_retreat_change_distance(player, room):
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 2)

    assert Commands.advance(player, "ghoul") == ("You advance on the Ghoul", True)
    assert ghoul.distanceToPlayer == 1
    assert Commands.advance(player, "ghoul") == "You are already right in front of it!"

    Commands.retreat(player, "ghoul")
    Commands.retreat(player, "ghoul")
    assert ghoul.distanceToPlayer == 3
    assert Commands.retreat(player, "ghoul") == "Your back is to the wall."


def test_spawn_distance_is_clamped_to_the_room(room):
    close = make_enemy("Close Ghoul", "close")
    far = make_enemy("Far Ghoul", "far")
    room.spawnEnemy(close, 0)
    room.spawnEnemy(far, 10)
    assert close.distanceToPlayer == 1
    assert far.distanceToPlayer == room.size


def test_enemy_ids_and_keywords_are_unique():
    first = make_enemy()
    second = make_enemy()
    assert first.idNum != second.idNum
    assert first.keywords == str(first.idNum) + ",ghoul,enemy"


def test_enemy_condition_descriptions():
    ghoul = make_enemy(stats={"maxHealth": 100})
    expected = {100: "It looks unharmed.", 80: "It appears to be slightly injured.",
                60: "It appears to be injured.", 30: "It appears to be severely injured.",
                5: "It appears to be nearly dead."}
    for health, text in expected.items():
        ghoul.health = health
        assert ghoul.getCondition() == text


# --- Exorcism -------------------------------------------------------------------------

def test_successful_exorcism_leaves_the_enemy_helpless(player, room, best_luck):
    ghoul = make_enemy(**{"exorciseDesc": ["You pray."]})
    room.spawnEnemy(ghoul, 2)

    text, passed, _ = Commands.exorcise(player, "ghoul")

    assert passed is True
    assert text.startswith("You pray.\nIt works!")
    assert ghoul.helpless is True
    assert ghoul.stunnedTimer == 2


def test_failed_exorcism(player, room, worst_luck):
    ghoul = make_enemy(**{"exorciseDesc": ["You pray."]})
    room.spawnEnemy(ghoul, 2)

    text, passed, _ = Commands.exorcise(player, "ghoul")

    assert text == "You pray.\nIt doesn't seem to have any effect."
    assert ghoul.helpless is False


def test_exorcising_something_that_is_not_a_demon(player, room):
    room.addFeature(AreasFeatures.Feature(["A table."], "table"))
    assert Commands.exorcise(player, "table") == "You can only exorcise demonic creatures."


def test_heavy_attack_on_a_helpless_demon_is_an_execution(player, room, best_luck):
    axe = armed(player, StandardItems.Axe())
    demon = Enemies.TestDemon()
    room.spawnEnemy(demon, 1)
    demon.takeExorcise()

    text, _, _ = Commands.heavyAttack(player, "demon")

    assert text.startswith("You throw yourself into the demon hard")
    assert demon.health == 0
    assert room.enemies == {}
    assert axe.name == "Axe"


# --- Turn resolution helpers in Enemies ----------------------------------------------

def test_enemy_action_collects_text_from_every_enemy(player, room, worst_luck):
    first = make_enemy("First Ghoul", "first")
    second = make_enemy("Second Ghoul", "second")
    room.spawnEnemy(first, 1)
    room.spawnEnemy(second, 3)

    text, sources = Enemies.enemyAction(player, player.getActingEnemies())

    assert "The First Ghoul attacks you.\n It misses!" in text
    assert "The Second Ghoul moves towards you." in text
    assert sources == []


def test_chasing_enemies_follow_the_player_and_group_their_message(player, room):
    hallway = AreasFeatures.Area("Hallway", ["A long hallway."], **{"size": 2})
    connect_rooms(room, hallway)
    ghouls = [make_enemy("Ghoul", "ghoul,enemy") for _ in range(2)]
    for ghoul in ghouls:
        room.spawnEnemy(ghoul, 3)

    Commands.go(player, "north")
    message = Enemies.enemyMovement(ghouls, hallway, player)

    assert message == "The Ghoul's have caught up with you. They move to attack.\n"
    assert all(g.currentLocation is hallway for g in ghouls)
    assert all(g.distanceToPlayer == 2 for g in ghouls)


def test_single_chaser_gets_the_individual_message(player, room):
    hallway = AreasFeatures.Area("Hallway", ["A long hallway."])
    connect_rooms(room, hallway)
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 1)

    Commands.go(player, "north")
    assert Enemies.enemyMovement([ghoul], hallway, player) == "The Ghoul has caught up with you. It moves to attack.\n"


def test_locked_door_blocks_a_chasing_enemy(player, room):
    hallway = AreasFeatures.Area("Hallway", ["A long hallway."])
    connect_rooms(room, hallway, door_class=StandardFeatures.StandardOpenMetalDoor)
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 1)

    Commands.go(player, "north")
    for link in list(room.connectedAreas.values()) + list(hallway.connectedAreas.values()):
        link.isAccessible = False

    assert Enemies.enemyMovement([ghoul], hallway, player) == "You hear something pounding on the door.\n"
    assert ghoul.currentLocation is room
