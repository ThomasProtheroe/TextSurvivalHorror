import AreasFeatures
import Commands
import Items
import StandardFeatures
import StandardItems

from helpers import connect_rooms, make_enemy, outcome


# --- Picking up, dropping and equipping --------------------------------------

def test_get_moves_item_from_room_to_inventory(player, room, silent_media):
    jacket = StandardItems.LeatherJacket()
    room.addItem(jacket)

    text, passed, sources = outcome(Commands.get(player, "jacket"))

    assert passed is True
    assert text.startswith("One of your favourite articles of clothing")
    assert jacket.keywords in player.inventory
    assert jacket.keywords not in room.itemsContained
    assert [s.path for s in sources] == ["Sounds/Misc/ItemGet.mp3"]


def test_second_pickup_uses_the_plain_description(player, room):
    flask = StandardItems.Flask()
    room.addItem(flask)
    Commands.get(player, "flask")
    Commands.drop(player, "flask")

    text, _, _ = outcome(Commands.get(player, "flask"))
    assert text == "You pick up the Flask of Scotch."


def test_get_edge_cases(player, room):
    room.addItem(StandardItems.Flask())
    assert Commands.get(player, "") == "You pick up the non-specified thing. But not really."
    assert Commands.get(player, "unicorn") == "You do not see any such item here."
    Commands.get(player, "flask")
    assert Commands.get(player, "flask") == "You are already carrying that."


def test_ambiguous_keyword_needs_more_detail(player, room):
    room.addItem(Items.Key("Brass Key", "A brass key.", "A brass key is here.", "key,brass key"))
    room.addItem(Items.Key("Iron Key", "An iron key.", "An iron key is here.", "key,iron key"))
    assert Commands.get(player, "key") == "You need to be more specific"
    text, passed, _ = outcome(Commands.get(player, "iron key"))
    assert passed is True


def test_picking_up_one_of_a_pile_splits_it(player, room):
    room.addItem(StandardItems.Flask())
    room.addItem(StandardItems.Flask())
    pile = room.itemsContained["flask,whiskey,scotch,silver flask,flask of scotch,alcohol,booze"]
    assert pile.quantity == 2

    Commands.get(player, "flask")

    assert pile.quantity == 1
    carried = player.inventory[pile.keywords]
    assert carried is not pile
    assert carried.quantity == 1


def test_first_weapon_picked_up_is_equipped_automatically(player, room):
    knife = StandardItems.KitchenKnife()
    axe = StandardItems.Axe()
    room.addItem(knife)
    room.addItem(axe)

    Commands.get(player, "knife")
    assert player.mainHand is knife
    Commands.get(player, "axe")
    assert player.mainHand is knife


def test_two_handed_weapon_fills_both_hands_and_one_handed_frees_the_other(player):
    axe = StandardItems.Axe()
    knife = StandardItems.KitchenKnife()
    player.addItem(axe)
    player.addItem(knife)

    assert Commands.equip(player, "axe") == ("You equip the Axe", True)
    assert player.mainHand is axe and player.offHand is axe

    assert Commands.equip(player, "knife") == ("You equip the Kitchen Knife", True)
    assert player.mainHand is knife
    assert player.offHand is None

    assert Commands.equip(player, "knife") == "That is already equipped."
    assert Commands.equip(player, "") == "There are lots of things you can equip, 'Nothing' is not one of them"


def test_equipping_something_still_on_the_floor(player, room):
    room.addItem(StandardItems.LeatherJacket())
    assert Commands.wear(player, "jacket") == "I need to pick it up first."


def test_wear_armor(player):
    jacket = StandardItems.LeatherJacket()
    player.addItem(jacket)
    assert Commands.wear(player, "leather jacket") == ("You put on the Leather Jacket.", True)
    assert player.armor is jacket
    assert Commands.wear(player, "jacket") == "You are already wearing that."


def test_drop_puts_item_in_the_room(player, room):
    player.addItem(StandardItems.Axe())
    Commands.equip(player, "axe")

    assert Commands.drop(player, "axe") == ("You drop the Axe", True)
    assert "axe,fire axe,weapon" in room.itemsContained
    assert player.mainHand is None
    assert Commands.drop(player, "axe") == "You do not have any such item."


# --- Consumables ---------------------------------------------------------------

def test_drinking_raises_intoxication_and_lowers_spirit_by_half_the_strength(player, room):
    whiskey = StandardItems.Whiskey()
    room.addItem(whiskey)

    text, passed, _ = outcome(Commands.drink(player, "whiskey bottle"))

    assert passed is True
    assert player.intoxication == 15
    # Spirit drops by alcoholAmount // 2, i.e. 7 (integer division, as in the original game).
    assert player.spirit == 93
    assert whiskey.keywords not in room.itemsContained


def test_drinking_never_pushes_spirit_below_49(player, room):
    player.spirit = 52
    room.addItem(StandardItems.Whiskey())
    Commands.drink(player, "whiskey")
    assert player.spirit == 49

    room.addItem(StandardItems.Whiskey())
    Commands.drink(player, "whiskey")
    assert player.spirit == 49
    assert player.intoxication == 30


def test_eating_sobers_the_player_up(player, room):
    player.intoxication = 20
    pizza = StandardItems.PizzaSlice()
    player.addItem(pizza)

    assert Commands.eat(player, "pizza") == ("Mmmm, pepperoni.", True, [])
    assert player.intoxication == 8
    assert pizza.keywords not in player.inventory


def test_cannot_eat_or_drink_the_wrong_things(player, room):
    player.addItem(StandardItems.Axe())
    assert Commands.eat(player, "axe") == "That isn't edible."
    assert Commands.drink(player, "axe") == "You can't drink that."


def test_first_aid_kit(player, room):
    kit = StandardItems.FirstAidKit()
    player.addItem(kit)

    assert Commands.use(player, "medkit") == "You don't have any wounds that need attention."

    player.health = 30
    ghoul = make_enemy()
    room.spawnEnemy(ghoul, 3)
    assert Commands.use(player, "medkit") == "You can't perform first aid when an enemy is nearby."

    room.removeEnemy(ghoul)
    Commands.use(player, "medkit")
    assert player.health == 70
    assert kit.keywords not in player.inventory


# --- Containers ------------------------------------------------------------------

def make_crate(room):
    crate = AreasFeatures.Container(["A wooden crate."], "crate,box,wooden crate")
    crate.addItem(StandardItems.RevolverAmmo())
    room.addFeature(crate)
    return crate


def test_items_in_a_closed_container_are_hidden(player, room):
    make_crate(room)
    assert Commands.get(player, "ammo") == "You do not see any such item here."
    assert Commands.look(player, "crate") == "A wooden crate. It is closed."


def test_opening_a_container_reveals_and_allows_taking_its_contents(player, room):
    crate = make_crate(room)

    text, passed = Commands.openThing(player, "crate")
    assert passed is True
    assert text == "You open it.\nA speed-loader is on the ground."
    assert Commands.openThing(player, "crate") == "It is already open."

    outcome(Commands.get(player, "ammo"))
    assert "ammo,revolver ammo,magnum ammo,ammunition,revolver ammunition,speed-loader,speed loader,bullets,speedloader" in player.inventory
    assert crate.itemsContained == {}
    assert Commands.look(player, "crate").endswith("There doesn't appear to be anything interesting inside.")

    assert Commands.closeThing(player, "crate") == ("You close it.", True)
    assert Commands.closeThing(player, "crate") == "It is already closed."


def test_locked_container_needs_its_key(player, room):
    key = Items.Key("Cage Key", "A key.", "A key is here.", "key,cage key")
    cage = StandardFeatures.LockingContainer(["A steel cage."], "cage", True, key)
    room.addFeature(cage)

    assert Commands.openThing(player, "cage") == "It's locked."
    assert Commands.unlock(player, "cage") == "You aren't carrying a key that fits this lock."

    player.addItem(key)
    assert Commands.unlock(player, "cage") == ("You unlock it.", True)
    assert Commands.unlock(player, "cage") == "It isn't locked."
    text, passed = Commands.openThing(player, "cage")
    assert text.startswith("You open it.")


# --- Doors and travel -----------------------------------------------------------

def test_travel_moves_player_and_describes_the_new_room(player, room):
    hallway = AreasFeatures.Area("Hallway", ["A long hallway."])
    connect_rooms(room, hallway)

    text, passed = Commands.go(player, "north")

    assert passed is True
    assert player.currentLocation is hallway
    assert hallway.visited is True
    assert text == "You open the door and step through.\n\nHallway\nA long hallway.\n"
    assert Commands.go(player, "north") == "You can't go that way."


def test_ambiguous_exits(player, room):
    hallway = AreasFeatures.Area("Hallway", ["A long hallway."])
    cellar = AreasFeatures.Area("Cellar", ["A damp cellar."])
    connect_rooms(room, hallway, a_to_b_keywords="north,door", b_to_a_keywords="south,door")
    connect_rooms(room, cellar, a_to_b_keywords="down,door", b_to_a_keywords="up,door")
    assert Commands.go(player, "door") == "You need to be more specific"


def test_locked_door_with_key_unlocks_both_sides(player, room):
    vault = AreasFeatures.Area("Vault", ["A vault."])
    key = Items.Key("Vault Key", "A key.", "A key is here.", "key,vault key")
    door_in = StandardFeatures.StandardLockingDoor(["A vault door."], "vault door,door", False, True, key)
    door_out = StandardFeatures.StandardLockingDoor(["A vault door."], "exit,door", False, True, key)
    door_in.makeSibling(door_out)
    room.connect(vault, door_in)
    vault.connect(room, door_out)

    assert Commands.go(player, "vault door") == "It's locked. It won't budge."

    wrong_key = Items.Key("Bent Key", "A key.", "A key is here.", "bent key")
    player.addItem(wrong_key)
    player.addItem(key)
    assert Commands.useOn(player, "bent key", "vault door") == "The key does not appear to work for this door."
    assert Commands.useOn(player, "vault key", "vault door") == ("You unlock the door.", True)
    assert door_out.isAccessible is True

    Commands.go(player, "vault door")
    assert player.currentLocation is vault
    assert Commands.lock(player, "exit") == ("You lock the door.", True)
    assert door_in.isAccessible is False


def test_using_a_key_on_something_without_a_lock(player, room):
    key = Items.Key("Brass Key", "A key.", "A key is here.", "key,brass key")
    player.addItem(key)
    room.addFeature(AreasFeatures.Feature(["A table."], "table"))
    assert Commands.useOn(player, "key", "table") == "It doesn't have a lock to put the key in..."
    assert Commands.useOn(player, "key", "nothing") == "You do not see anything like that here."
    assert Commands.useOn(player, "spoon", "table") == "You do not have any such item."


def test_breakable_door_takes_damage_on_both_sides(player, room, best_luck):
    hallway = AreasFeatures.Area("Hallway", ["A long hallway."])
    door, sibling = connect_rooms(room, hallway)
    axe = StandardItems.Axe()

    message = door.takeHit(player, axe, "light")

    assert message == "You swing your axe.You hit the door.\nIt's cracked and one of the hinges is coming off."
    assert door.health == 50 - 22
    assert sibling.health == 50 - 22


def test_breaking_a_locked_door_opens_it(player, room):
    hallway = AreasFeatures.Area("Hallway", ["A long hallway."])
    door, sibling = connect_rooms(room, hallway)
    door.isAccessible = sibling.isAccessible = False

    message = door.takeDamage(500, "heavy")

    assert message == "\nThe door shatters and swings open, barely hanging off it's hinges."
    assert door.isAccessible and sibling.isAccessible
    assert door.getCondition() == "It's destroyed and doesn't close properly anymore."


def test_room_description_lists_items_enemies_and_drunk_text(player, room, silent_media):
    room.drunkDesc = ["The room is spinning."]
    flask = StandardItems.Flask(**{"initSeenDesc": "A flask glints on the shelf."})
    room.addItem(flask)
    ghoul = make_enemy(**{"firstSeenSound": "Sounds/Monsters/HellhoundGrowl.mp3"})
    room.spawnEnemy(ghoul, 2)

    first = room.lookAt(player)
    assert first == ("Test Room\nA plain test room.\n\nA flask glints on the shelf.\nA ghoul is here.\n")
    assert silent_media[-1].played is True

    player.intoxication = 60
    second = room.lookAt(player)
    assert second == ("Test Room\nThe room is spinning.\n\nThere is a small silver flask on the floor.\n"
                      "A ghoul is here. It is a few meters away.\n")


def test_corpse_search_moves_loot_into_the_room(player, room):
    corpse = Items.Corpse("Corpse", "A body.", "A body lies here.", "corpse,body")
    bolt = StandardItems.CrossbowBolt()
    corpse.addItem(bolt)
    room.addItem(corpse)

    text, passed = Commands.search(player, "body")

    assert text == "You look the body over.\nA crossbow bolt is on the ground."
    assert bolt.keywords in room.itemsContained
    assert corpse.itemsContained == {}
    assert Commands.get(player, "corpse") == "I've no desire to carry around a corpse."
