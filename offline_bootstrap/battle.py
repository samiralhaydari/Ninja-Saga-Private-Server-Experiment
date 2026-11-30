"""Rules for the standalone prototype's original training encounter."""

from dataclasses import dataclass, field
from enum import Enum

from .catalog import ITEMS, TECHNIQUES

MISSION_ID = "local_training_ring"
REWARD_XP = 20
REWARD_GOLD = 10


class Action(Enum):
    ATTACK = "Attack"
    DODGE = "Dodge"
    CHARGE = "Charge"
    PULSE = TECHNIQUES["pulse"].label
    MEND = TECHNIQUES["mend"].label
    RUN = "Run"


class Outcome(Enum):
    WON = "Victory"
    LOST = "Defeat"
    FLED = "Retreated"


class BattleError(ValueError):
    """The requested action is unavailable."""


@dataclass(frozen=True)
class Stats:
    hp: int
    cp: int
    power: int
    agility: int


@dataclass(frozen=True)
class Encounter:
    mission_id: str
    title: str
    enemy: str
    stats: Stats
    xp: int
    gold: int
    required_level: int = 1
    required_rank: str | None = None
    promoted_rank: str | None = None


TRAINING = Encounter(
    MISSION_ID, "Training Ring", "Glass Sentinel", Stats(44, 10, 5, 8), REWARD_XP, REWARD_GOLD
)


@dataclass
class Combatant:
    name: str
    stats: Stats
    hp: int = field(init=False)
    cp: int = field(init=False)
    next_turn: int = field(init=False)
    guarding: bool = False
    pulse_turns: int = 0

    @property
    def turn_delay(self):
        return (100 + self.stats.agility - 1) // self.stats.agility

    def __post_init__(self):
        self.hp = self.stats.hp
        self.cp = self.stats.cp
        self.next_turn = self.turn_delay


INNATE = {Action.PULSE: "pulse", Action.MEND: "mend"}


def player_stats(level, attributes):
    return Stats(
        hp=40 + 3 * (level - 1) + 3 * attributes.get("vitality", 0),
        cp=14 + attributes.get("focus", 0),
        power=7 + level - 1 + attributes.get("power", 0),
        agility=10 + attributes.get("agility", 0),
    )


class Battle:
    def __init__(
        self, player_name, level, attributes, encounter=TRAINING, carry=None, *,
        skills=(), consumables=None, consume_item=None, support=None,
    ):
        self.encounter = encounter
        self.player = Combatant(player_name, player_stats(level, attributes))
        if carry is not None:
            hp, cp = carry
            self.player.hp = min(hp, self.player.stats.hp)
            self.player.cp = min(cp, self.player.stats.cp)
        self.enemy = Combatant(encounter.enemy, encounter.stats)
        self.enemy_turns = 0
        self.outcome = None
        self.skills = tuple(skills)
        self.consumables = dict(consumables or {})
        self.consume_item = consume_item
        self.support = support
        self.support_effect = None
        self.log = [f"{encounter.title} · Defeat {encounter.enemy}."]
        self.advance()

    def can_use(self, action):
        if self.outcome is not None:
            return False
        if isinstance(action, Action):
            identifier = INNATE.get(action)
            return identifier is None or self.player.cp >= TECHNIQUES[identifier].cp
        if action in self.skills:
            return self.player.cp >= TECHNIQUES[action].cp
        if not isinstance(action, str) or not self.consumables.get(action):
            return False
        item = ITEMS[action]
        player = self.player
        return (item.hp > 0 and player.hp < player.stats.hp) or (
            item.cp > 0 and player.cp < player.stats.cp
        )

    def action_labels(self):
        labels = {action: action.value for action in Action}
        labels.update((identifier, TECHNIQUES[identifier].label) for identifier in self.skills)
        labels.update(
            (identifier, f"{ITEMS[identifier].name} · ×{quantity}")
            for identifier, quantity in self.consumables.items()
        )
        return labels

    def act(self, action):
        if not self.can_use(action):
            raise BattleError("That action is unavailable.")
        if action is Action.RUN:
            self.outcome = Outcome.FLED
            self.log.append(f"{self.player.name} left the encounter.")
            return

        if isinstance(action, str) and action in self.consumables:
            self.use_item(action)
        else:
            self.perform(self.player, self.enemy, action)
        if self.support and self.outcome is None:
            self.companion_turn()
        self.player.next_turn += self.player.turn_delay
        self.advance()

    def companion_turn(self):
        name = self.support.pet.name
        level = self.support.pet.level
        player = self.player
        move = self.support.take_turn(player.stats.hp - player.hp, player.stats.cp - player.cp)
        if move is None:
            self.support_effect = "attack"
            self.hit(self.enemy, 2 + level, f"{name}'s nudge")
        elif move.effect == "attack":
            self.support_effect = move.effect
            self.hit(self.enemy, move.amount + level, f"{name}'s {move.name}")
        else:
            self.support_effect = move.effect
            resource = move.effect
            current = getattr(player, resource)
            amount = min(move.amount, getattr(player.stats, resource) - current)
            setattr(player, resource, current + amount)
            self.log.append(f"{name} used {move.name} and restored {amount} {resource.upper()}.")

    def advance(self):
        """Resolve enemy turns and start the next player turn."""
        while self.outcome is None and self.enemy.next_turn < self.player.next_turn:
            if not self.start_turn(self.enemy):
                return
            self.enemy_turns += 1
            if self.enemy_turns % 3 == 0:
                action = Action.DODGE
            elif self.enemy.cp >= TECHNIQUES["pulse"].cp:
                action = Action.PULSE
            elif self.enemy.cp <= 2:
                action = Action.CHARGE
            else:
                action = Action.ATTACK
            self.perform(self.enemy, self.player, action)
            self.enemy.next_turn += self.enemy.turn_delay
        if self.outcome is None:
            self.start_turn(self.player)

    def start_turn(self, actor):
        actor.guarding = False
        if actor.pulse_turns:
            actor.pulse_turns -= 1
            self.damage(actor, 3, "Lingering pulse")
        return self.outcome is None

    def perform(self, actor, target, action):
        if action is Action.CHARGE:
            recovery = min(actor.stats.cp - actor.cp, 6)
            actor.cp += recovery
            self.log.append(f"{actor.name} restored {recovery} CP.")
        elif action is Action.DODGE:
            actor.guarding = True
            self.log.append(f"{actor.name} prepared to dodge the next hit.")
        elif action is Action.ATTACK:
            self.hit(target, actor.stats.power, f"{actor.name}'s attack")
        else:
            identifier = INNATE[action] if isinstance(action, Action) else action
            skill = TECHNIQUES[identifier]
            actor.cp -= skill.cp
            if skill.healing:
                recovered = min(actor.stats.hp - actor.hp, skill.healing)
                actor.hp += recovered
                self.log.append(f"{actor.name} spent {skill.cp} CP and recovered {recovered} HP.")
            else:
                self.log.append(f"{actor.name} spent {skill.cp} CP.")
                landed = self.hit(target, actor.stats.power + skill.damage, f"{actor.name}'s {skill.name.lower()}")
                if landed and target.hp and skill.pulse_turns:
                    target.pulse_turns = skill.pulse_turns
                    self.log.append(f"{target.name} has lingering pulse for {skill.pulse_turns} turns.")

    def use_item(self, identifier):
        item = ITEMS[identifier]
        if self.consume_item is None:
            raise BattleError("A local inventory is required to use that item.")
        self.consume_item(identifier)
        self.consumables[identifier] -= 1
        player = self.player
        hp = min(item.hp, player.stats.hp - player.hp)
        cp = min(item.cp, player.stats.cp - player.cp)
        player.hp += hp
        player.cp += cp
        unit, recovered = ("HP", hp) if item.hp else ("CP", cp)
        self.log.append(f"{player.name} used {item.name} and recovered {recovered} {unit}.")

    def hit(self, target, amount, source):
        if target.guarding:
            target.guarding = False
            self.log.append(f"{target.name} dodged {source}.")
            return False
        self.damage(target, amount, source)
        return True

    def damage(self, target, amount, source):
        lost = min(amount, target.hp)
        target.hp -= lost
        self.log.append(f"{source} dealt {lost} damage to {target.name}.")
        if target.hp == 0:
            self.outcome = Outcome.LOST if target is self.player else Outcome.WON
