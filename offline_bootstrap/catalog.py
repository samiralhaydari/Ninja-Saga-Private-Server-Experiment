"""Original techniques, goods and recipes shared by menus and combat."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Technique:
    name: str
    cp: int
    damage: int = 0
    healing: int = 0
    pulse_turns: int = 0
    track: str = "Innate"
    price: int = 0
    level: int = 1
    rank: str = "trainee"

    @property
    def label(self):
        return f"{self.name} · {self.cp} CP"

    @property
    def description(self):
        if self.healing:
            return f"Restores up to {self.healing} HP."
        text = f"Deals power + {self.damage} damage."
        if self.pulse_turns:
            text += f" Applies 3 lingering damage for {self.pulse_turns} turns."
        return text


TECHNIQUES = {
    "pulse": Technique("Pulse", 7, damage=4, pulse_turns=2),
    "mend": Technique("Mend", 5, healing=12),
    "local_glint": Technique("Glint", 4, damage=3, track="Academy", price=5),
    "local_afterlight": Technique(
        "Afterlight", 8, damage=7, pulse_turns=2, track="Advanced Academy",
        price=12, level=3, rank="wayfarer",
    ),
    "local_pale_flare": Technique(
        "Pale Flare", 11, damage=14, track="Kinjutsu", price=18, level=5, rank="warden",
    ),
}


@dataclass(frozen=True)
class Item:
    name: str
    buy: int = 0
    sell: int = 0
    slot: str | None = None
    bonus: tuple[str, int] | None = None
    hp: int = 0
    cp: int = 0

    @property
    def consumable(self):
        return self.hp > 0 or self.cp > 0

    @property
    def description(self):
        if self.bonus:
            attribute, amount = self.bonus
            return f"{self.slot.title()} · +{amount} {attribute.title()} in battle."
        if self.hp:
            return f"Restores up to {self.hp} HP and uses a turn."
        if self.cp:
            return f"Restores up to {self.cp} CP and uses a turn."
        return "Crafting material."


COIL = "local_copper_coil"
SPRING_CHARM = "local_spring_charm"
ITEMS = {
    "local_copper_charm": Item("Copper Charm", buy=6, sell=3, slot="charm", bonus=("power", 2)),
    "local_quilt_vest": Item("Quilt Vest", buy=8, sell=4, slot="armor", bonus=("vitality", 2)),
    SPRING_CHARM: Item("Spring Charm", sell=5, slot="charm", bonus=("agility", 3)),
    "local_red_draught": Item("Red Draught", buy=4, sell=2, hp=14),
    "local_blue_draught": Item("Blue Draught", buy=4, sell=2, cp=8),
    COIL: Item("Copper Coil", buy=3, sell=1),
}


@dataclass(frozen=True)
class Recipe:
    gold: int
    materials: tuple[tuple[str, int], ...]


RECIPES = {SPRING_CHARM: Recipe(4, ((COIL, 2),))}
