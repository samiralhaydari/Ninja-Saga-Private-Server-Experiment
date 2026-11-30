"""Original companion species, training, and support abilities."""

from bisect import bisect_right
from dataclasses import dataclass, field

XP_THRESHOLDS = (0, 4, 10, 18, 30)
RANK_CAPS = {"trainee": 2, "wayfarer": 3, "vanguard": 4, "warden": 5, "luminary": 5}


@dataclass(frozen=True)
class Move:
    name: str
    effect: str
    amount: int
    level: int
    price: int
    cooldown: int

    @property
    def description(self):
        if self.effect == "attack":
            return f"Deals {self.amount} plus companion level damage."
        return f"Restores up to {self.amount} {self.effect.upper()}."


MOVES = {
    "spark": Move("Spark Drop", "attack", 7, 2, 4, 2),
    "warmth": Move("Quiet Warmth", "cp", 5, 3, 6, 2),
    "trill": Move("Soothing Trill", "hp", 9, 2, 4, 2),
    "chime": Move("Meadow Chime", "cp", 6, 3, 6, 2),
}


@dataclass(frozen=True)
class Species:
    name: str
    price: int
    moves: tuple[str, ...]


SPECIES = {
    "local_tinkermoth": Species("Tinkermoth", 5, ("warmth", "spark")),
    "local_moss_finch": Species("Moss Finch", 5, ("trill", "chime")),
}


def rank_cap(rank):
    return RANK_CAPS.get(rank, 1)


def level_for_xp(xp, rank):
    return min(rank_cap(rank), bisect_right(XP_THRESHOLDS, xp))


def villa_price(level):
    return 4 + 2 * level


@dataclass(frozen=True)
class Pet:
    instance_id: int
    species_id: str
    nickname: str | None
    level: int
    xp: int

    @property
    def name(self):
        species = SPECIES.get(self.species_id)
        return self.nickname or (species.name if species else self.species_id)


@dataclass
class Support:
    pet: Pet
    learned: frozenset[str]
    cooldowns: dict[str, int] = field(default_factory=dict)
    turns: int = 0

    def choose_move(self, missing_hp, missing_cp):
        for identifier in SPECIES[self.pet.species_id].moves:
            move = MOVES[identifier]
            if (
                identifier not in self.learned or self.pet.level < move.level
                or self.cooldowns.get(identifier)
            ):
                continue
            if move.effect == "attack" or (
                move.effect == "hp" and missing_hp >= move.amount
            ) or (move.effect == "cp" and missing_cp >= move.amount):
                return identifier
        return None

    def take_turn(self, missing_hp, missing_cp):
        identifier = self.choose_move(missing_hp, missing_cp)
        self.cooldowns = {
            key: turns - 1 for key, turns in self.cooldowns.items() if turns > 1
        }
        self.turns += 1
        if identifier:
            self.cooldowns[identifier] = MOVES[identifier].cooldown
            return MOVES[identifier]
        return None
