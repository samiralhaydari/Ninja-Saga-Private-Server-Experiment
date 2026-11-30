# Academy and Gear

Open **Academy and Gear** after orientation. The menus and battle engine use the same original technique and item definitions in `offline_bootstrap/catalog.py`.

- **Academy** teaches Glint at level 1. **Advanced Academy** teaches Afterlight at level 3 and Wayfarer. **Kinjutsu** teaches Pale Flare at level 5 and Warden. Learn a technique, then set it in one of eight numbered slots. A technique can occupy one slot. Pulse and Mend remain innate.
- **Gear** equips owned items in their listed slots. A new item replaces the item occupying that slot. Equipment bonuses apply to the next encounter.
- **Shop** buys and sells single units for gold. Unequip gear before selling it.
- **Crafting** turns two Copper Coils and four gold into one Spring Charm. Buy coils or earn them on new story and daily clears.

Red Draught restores HP and Blue Draught restores CP. Each use consumes one item and a turn. The inventory write commits before the combat effect is applied. The resulting quantity persists after defeat, retreat, or closing the battle.

Linux GUI verification with Internet sockets blocked covered learning, loadout, shop, gear, crafting, battle consumables, and relaunch. Mission and progression regression checks passed. SQLite checks covered failed craft rollback and competing use of the last consumable. Windows execution remains unverified.
