"""Local village reward and exchange definitions."""

from dataclasses import dataclass

from .catalog import COIL, ITEMS

CURRENCIES = {"gold": "gold", "tp": "TP", "ss": "SS"}
DAILY_TASK_ID = "local_daily_task"
SCRATCH_TICKETS = ("local_scratch_1", "local_scratch_2", "local_scratch_3")


def describe_goods(currencies, items):
    return [
        *[f"{amount} {CURRENCIES[currency]}" for currency, amount in currencies],
        *[f"{quantity} × {ITEMS[identifier].name}" for identifier, quantity in items],
    ]


@dataclass(frozen=True)
class Goods:
    currencies: tuple[tuple[str, int], ...] = ()
    items: tuple[tuple[str, int], ...] = ()

    @property
    def label(self):
        return " · ".join(describe_goods(self.currencies, self.items))


DAILY_TASK_REWARD = Goods((("gold", 4), ("tp", 1)))
SCRATCH_REWARDS = (
    Goods((("gold", 6),)),
    Goods((("tp", 1),)),
    Goods((("ss", 1),)),
    Goods(items=((COIL, 1),)),
)


def scratch_reward(day, character_id, choice):
    return SCRATCH_REWARDS[(day.toordinal() + character_id + choice) % len(SCRATCH_REWARDS)]


@dataclass(frozen=True)
class Exchange:
    currency: str
    price: int
    reward: Goods

    @property
    def label(self):
        return f"{self.reward.label} for {self.price} {CURRENCIES[self.currency]}"


EXCHANGES = {
    "workshop": Exchange("tp", 2, Goods(items=((COIL, 2),))),
    "trail": Exchange("ss", 2, Goods(items=(("local_red_draught", 1), ("local_blue_draught", 1)))),
}
