"""Local profile and character storage for the standalone bootstrap."""

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

from .battle import Battle, TRAINING
from .catalog import ITEMS, RECIPES, TECHNIQUES
from .companions import (
    MOVES, SPECIES, Pet, Support, XP_THRESHOLDS as PET_XP_THRESHOLDS,
    level_for_xp as pet_level_for_xp, rank_cap, villa_price,
)
from .missions import PATROL, MissionRun
from .progression import (
    ATTRIBUTES, DIVISIONS, POINTS_PER_LEVEL, STUDIES, UPGRADE_COSTS,
    XP_THRESHOLDS, has_rank, level_for_xp,
)
from .world import CURRENCIES, DAILY_TASK_ID, DAILY_TASK_REWARD, EXCHANGES, SCRATCH_TICKETS, scratch_reward

DATA = Path(__file__).resolve().parents[1] / "data"
SCHEMA_VERSION = 2
ORIENTATION = "local_orientation"
READY = "local_ready"
CURRENT_COMPANION = object()
PET_FIELDS = "pet_instance_id, pet_id, nickname, level, xp"


class SaveError(ValueError):
    """The save or an input cannot be used by this bootstrap."""


@dataclass(frozen=True)
class Profile:
    profile_id: int
    display_name: str


@dataclass(frozen=True)
class Character:
    character_id: int
    name: str
    level: int
    xp: int
    rank_id: str
    tutorial_step: str | None
    free_attribute_points: int


CHARACTER_FIELDS = "character_id, name, level, xp, rank_id, tutorial_step, free_attribute_points"


def catalog_revision():
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("manifest_version") != 1:
        raise SaveError("Unsupported local catalog manifest.")
    revision = manifest.get("source_revision")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise SaveError("The local catalog manifest has an invalid source revision.")
    return revision


def validate_save(connection, revision):
    try:
        metadata = connection.execute(
            "SELECT schema_version, catalog_revision FROM save_metadata WHERE singleton = 1"
        ).fetchone()
    except sqlite3.Error as error:
        raise SaveError("Cannot read the save metadata. The existing file was preserved.") from error
    if metadata is None:
        raise SaveError("Save metadata is missing. The existing file was preserved.")
    version, saved_revision = metadata
    if version not in (1, SCHEMA_VERSION):
        raise SaveError(f"Save schema {version} is unsupported. Expected 1 or {SCHEMA_VERSION}.")
    if saved_revision != revision:
        raise SaveError("The save uses a different catalog revision. Migration is required.")
    return version


def migrate_save(connection, path, revision):
    with connection:
        connection.execute("BEGIN IMMEDIATE")
        if validate_save(connection, revision) == SCHEMA_VERSION:
            return
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            raise SaveError("The save has invalid ownership references and cannot be migrated.")
        backup = path.with_name(path.name + ".v1.bak")
        if not backup.exists():
            with TemporaryDirectory(dir=path.parent) as directory:
                temporary = Path(directory) / "save.sqlite3"
                with (
                    closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as source,
                    closing(sqlite3.connect(temporary)) as target,
                ):
                    source.backup(target)
                temporary.replace(backup)
        connection.execute((DATA / "save-v2.sql").read_text(encoding="utf-8"))
        connection.execute(
            "UPDATE save_metadata SET schema_version = ? WHERE singleton = 1", (SCHEMA_VERSION,)
        )


def initialize(connection, revision, schema):
    try:
        # executescript() commits any earlier transaction. Start this one within the script.
        with connection:
            connection.executescript("BEGIN IMMEDIATE;\n" + schema)
            connection.execute(
                "INSERT INTO save_metadata VALUES (1, ?, ?)", (SCHEMA_VERSION, revision)
            )
    except sqlite3.OperationalError as error:
        # Another first launch may have created the schema while this connection waited.
        try:
            validate_save(connection, revision)
        except SaveError:
            raise SaveError(f"Cannot initialize the save database: {error}") from error


def clean_name(name):
    name = name.strip()
    if not name or len(name) > 80 or any(ord(character) < 32 for character in name):
        raise SaveError("Enter a name between 1 and 80 characters.")
    return name


class SaveStore:
    def __init__(self, path: Path):
        revision = catalog_revision()
        path = path.resolve()
        uri = path.as_uri()
        try:
            populated = path.stat().st_size > 0
        except FileNotFoundError:
            populated = False
        if populated:
            with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as reader:
                validate_save(reader, revision)
        else:
            schema = (DATA / "save-v1.sql").read_text(encoding="utf-8") + "\n" + (
                DATA / "save-v2.sql"
            ).read_text(encoding="utf-8")
            path.parent.mkdir(parents=True, exist_ok=True)

        mode = "rw" if populated else "rwc"
        self.connection = sqlite3.connect(uri + f"?mode={mode}", uri=True)
        try:
            self.connection.execute("PRAGMA foreign_keys = ON")
            if not populated:
                initialize(self.connection, revision, schema)
            if validate_save(self.connection, revision) < SCHEMA_VERSION:
                migrate_save(self.connection, path, revision)
            self.reconcile_training_clear()
        except Exception:
            self.connection.close()
            raise

    def close(self):
        self.connection.close()

    def profiles(self):
        rows = self.connection.execute(
            "SELECT profile_id, display_name FROM profiles ORDER BY profile_id"
        )
        return [Profile(*row) for row in rows]

    def delete_profile(self, profile_id):
        with self.connection:
            deleted = self.connection.execute("DELETE FROM profiles WHERE profile_id = ?", (profile_id,))
            if deleted.rowcount != 1:
                raise SaveError("This profile no longer exists.")

    def profile_display(self, profile_id):
        row = self.connection.execute(
            "SELECT value_json FROM profile_settings WHERE profile_id = ? AND key = 'desktop_display'",
            (profile_id,),
        ).fetchone()
        if not row:
            return {}
        try:
            value = json.loads(row[0])
        except ValueError:
            return {}
        return value if isinstance(value, dict) else {}

    def save_profile_display(self, profile_id, options):
        with self.connection:
            self.connection.execute(
                """INSERT INTO profile_settings VALUES (?, 'desktop_display', ?)
                   ON CONFLICT (profile_id, key) DO UPDATE SET value_json = excluded.value_json""",
                (profile_id, json.dumps(options)),
            )

    def create_profile(self, name):
        with self.connection:
            result = self.connection.execute(
                "INSERT INTO profiles (display_name) VALUES (?)", (clean_name(name),)
            )
        return result.lastrowid

    def characters(self, profile_id):
        rows = self.connection.execute(
            f"SELECT {CHARACTER_FIELDS} FROM characters WHERE profile_id = ? ORDER BY character_id",
            (profile_id,),
        )
        return [Character(*row) for row in rows]

    def character(self, profile_id, character_id):
        row = self.connection.execute(
            f"SELECT {CHARACTER_FIELDS} FROM characters WHERE profile_id = ? AND character_id = ?",
            (profile_id, character_id),
        ).fetchone()
        if row is None:
            raise SaveError("This character is no longer in the selected profile.")
        return Character(*row)

    def reconcile_training_clear(self):
        """Apply the level and points earned by a pre-progression Training Ring clear."""
        criteria = """WHERE level = 1 AND rank_id = 'trainee' AND xp >= ?
                      AND EXISTS (SELECT 1 FROM mission_progress AS progress
                          WHERE progress.character_id = characters.character_id
                            AND progress.mission_id = ? AND progress.completion_count > 0)"""
        parameters = (XP_THRESHOLDS[1], TRAINING.mission_id)
        if self.connection.execute(
            "SELECT 1 FROM characters " + criteria + " LIMIT 1", parameters
        ).fetchone():
            with self.connection:
                self.connection.execute(
                    "UPDATE characters SET level = 2, free_attribute_points = free_attribute_points + ? "
                    + criteria, (POINTS_PER_LEVEL, *parameters),
                )

    def create_character(self, profile_id, name):
        with self.connection:
            result = self.connection.execute(
                """INSERT INTO characters (profile_id, name, rank_id, tutorial_step)
                   SELECT profile_id, ?, 'trainee', ? FROM profiles WHERE profile_id = ?""",
                (clean_name(name), ORIENTATION, profile_id),
            )
            if result.rowcount != 1:
                raise SaveError("Select an existing profile.")
        return result.lastrowid

    def finish_orientation(self, profile_id, character_id):
        with self.connection:
            result = self.connection.execute(
                """UPDATE characters SET tutorial_step = ?
                   WHERE profile_id = ? AND character_id = ? AND tutorial_step = ?""",
                (READY, profile_id, character_id, ORIENTATION),
            )
            if result.rowcount != 1:
                raise SaveError("This character no longer has a pending orientation.")

    def battle_attributes(self, profile_id, character_id):
        rows = self.connection.execute(
            """SELECT attribute_id, points FROM character_attributes
               JOIN characters USING (character_id)
               WHERE profile_id = ? AND character_id = ?""",
            (profile_id, character_id),
        )
        return dict(rows)

    def division(self, character_id):
        row = self.connection.execute(
            """SELECT selection_id FROM character_specializations
               WHERE character_id = ? AND branch = 'division' ORDER BY selection_id LIMIT 1""",
            (character_id,),
        ).fetchone()
        return row[0] if row else None

    def study_levels(self, character_id):
        rows = self.connection.execute(
            "SELECT branch, skill_id, skill_level FROM character_advanced_skills WHERE character_id = ?",
            (character_id,),
        )
        return {
            identifier: level
            for branch, identifier, level in rows
            if identifier in STUDIES and branch == STUDIES[identifier].branch
        }

    def gold(self, character_id):
        return self.wallet(character_id).get("gold", 0)

    def wallet(self, character_id):
        return dict(self.connection.execute(
            "SELECT currency_id, amount FROM character_currencies WHERE character_id = ?",
            (character_id,),
        ))

    def inventory(self, character_id):
        return dict(self.connection.execute(
            "SELECT item_id, quantity FROM character_items WHERE character_id = ?", (character_id,)
        ))

    def equipment(self, character_id):
        return dict(self.connection.execute(
            "SELECT slot_id, item_id FROM character_equipment WHERE character_id = ?", (character_id,)
        ))

    def learned(self, character_id):
        return {row[0] for row in self.connection.execute(
            "SELECT skill_id FROM character_skills WHERE character_id = ?", (character_id,)
        )}

    def pets(self, character_id):
        return [Pet(*row) for row in self.connection.execute(
            f"SELECT {PET_FIELDS} FROM character_pets WHERE character_id = ? ORDER BY pet_instance_id",
            (character_id,),
        )]

    def pet(self, character_id, instance_id):
        row = self.connection.execute(
            f"SELECT {PET_FIELDS} FROM character_pets WHERE character_id = ? AND pet_instance_id = ?",
            (character_id, instance_id),
        ).fetchone()
        if row is None:
            raise SaveError("This companion belongs to another character.")
        return Pet(*row)

    def active_pet(self, character_id):
        row = self.connection.execute(
            "SELECT pet_instance_id FROM character_active_pets WHERE character_id = ?", (character_id,)
        ).fetchone()
        return self.pet(character_id, row[0]) if row else None

    def pet_moves(self, instance_id):
        return frozenset(row[0] for row in self.connection.execute(
            "SELECT move_id FROM character_pet_moves WHERE pet_instance_id = ?", (instance_id,)
        ))

    def adopt_pet(self, profile_id, character_id, species_id):
        species = SPECIES.get(species_id)
        if species is None:
            raise SaveError("Select a companion from the catalogue.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            if character.tutorial_step == ORIENTATION:
                raise SaveError("Finish orientation before adopting.")
            if any(pet.species_id == species_id for pet in self.pets(character_id)):
                raise SaveError("You already own this species.")
            self.charge_gold(character_id, species.price)
            self.connection.execute(
                "INSERT INTO character_pets (character_id, pet_id) VALUES (?, ?)",
                (character_id, species_id),
            )

    def set_active_pet(self, profile_id, character_id, instance_id):
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.character(profile_id, character_id)
            if instance_id is None:
                self.connection.execute(
                    "DELETE FROM character_active_pets WHERE character_id = ?", (character_id,)
                )
                return
            if self.pet(character_id, instance_id).species_id not in SPECIES:
                raise SaveError("This species has no local battle definition.")
            self.connection.execute(
                """INSERT INTO character_active_pets VALUES (?, ?)
                   ON CONFLICT (character_id) DO UPDATE SET pet_instance_id = excluded.pet_instance_id""",
                (character_id, instance_id),
            )

    def learn_pet_move(self, profile_id, character_id, instance_id, move_id):
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            pet = self.pet(character_id, instance_id)
            species = SPECIES.get(pet.species_id)
            if species is None or move_id not in species.moves:
                raise SaveError("This move is unavailable for this species.")
            move = MOVES[move_id]
            if min(pet.level, rank_cap(character.rank_id)) < move.level:
                raise SaveError(f"Requires companion level {move.level}.")
            if move_id in self.pet_moves(instance_id):
                raise SaveError("This move is already learned.")
            self.charge_gold(character_id, move.price)
            self.connection.execute("INSERT INTO character_pet_moves VALUES (?, ?)", (instance_id, move_id))

    def train_pet(self, profile_id, character_id, instance_id):
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            pet = self.pet(character_id, instance_id)
            active = self.active_pet(character_id)
            if active and active.instance_id == instance_id:
                raise SaveError("Set this companion inactive before Villa training.")
            if pet.species_id not in SPECIES or pet.level >= rank_cap(character.rank_id):
                raise SaveError("This companion cannot train beyond its current rank cap.")
            self.charge_gold(character_id, villa_price(pet.level))
            xp = max(pet.xp, PET_XP_THRESHOLDS[pet.level])
            self.update_pet_progress(pet, xp, character.rank_id)

    def update_pet_progress(self, pet, xp, rank):
        if xp > 2**63 - 1:
            raise SaveError("The companion XP award exceeds the save format's limit.")
        level = pet_level_for_xp(xp, rank)
        if (xp, level) != (pet.xp, pet.level):
            self.connection.execute(
                "UPDATE character_pets SET xp = ?, level = ? WHERE pet_instance_id = ?",
                (xp, level, pet.instance_id),
            )

    def loadout(self, character_id):
        return dict(self.connection.execute(
            "SELECT slot, skill_id FROM character_skill_slots WHERE character_id = ? ORDER BY slot",
            (character_id,),
        ))

    def learn_technique(self, profile_id, character_id, identifier):
        technique = TECHNIQUES.get(identifier)
        if technique is None or technique.price == 0:
            raise SaveError("Select a technique taught at the Academy.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            if character.level < technique.level or not has_rank(character.rank_id, technique.rank):
                raise SaveError(f"Requires level {technique.level} and {technique.rank.title()}.")
            if identifier in self.learned(character_id):
                raise SaveError("This technique is already learned.")
            self.charge_gold(character_id, technique.price)
            self.connection.execute("INSERT INTO character_skills VALUES (?, ?)", (character_id, identifier))

    def set_skill_slot(self, profile_id, character_id, slot, identifier):
        if type(slot) is not int or not 1 <= slot <= 8:
            raise SaveError("Select a skill slot from 1 to 8.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.character(profile_id, character_id)
            if identifier is None:
                self.connection.execute(
                    "DELETE FROM character_skill_slots WHERE character_id = ? AND slot = ?", (character_id, slot)
                )
                return
            technique = TECHNIQUES.get(identifier)
            if technique is None or not technique.price or identifier not in self.learned(character_id):
                raise SaveError("Learn that technique before equipping it.")
            slots = self.loadout(character_id)
            if identifier in slots.values() and slots.get(slot) != identifier:
                raise SaveError("Clear this technique's current slot before moving it.")
            self.connection.execute(
                """INSERT INTO character_skill_slots VALUES (?, ?, ?)
                   ON CONFLICT (character_id, slot) DO UPDATE SET skill_id = excluded.skill_id""",
                (character_id, slot, identifier),
            )

    def buy_item(self, profile_id, character_id, identifier):
        item = ITEMS.get(identifier)
        if item is None or not item.buy:
            raise SaveError("This item is unavailable in the shop.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.character(profile_id, character_id)
            self.charge_gold(character_id, item.buy)
            self.add_item(character_id, identifier, 1)

    def sell_item(self, profile_id, character_id, identifier):
        item = ITEMS.get(identifier)
        if item is None or not item.sell:
            raise SaveError("This item cannot be sold.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.character(profile_id, character_id)
            if self.equipment(character_id).get(item.slot) == identifier:
                raise SaveError("Unequip this item before selling it.")
            self.take_item(character_id, identifier)
            self.add_gold(character_id, item.sell)

    def set_equipment(self, profile_id, character_id, identifier, equipped):
        item = ITEMS.get(identifier)
        if item is None or item.slot is None:
            raise SaveError("Select a piece of equipment.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.character(profile_id, character_id)
            if equipped:
                if identifier not in self.inventory(character_id):
                    raise SaveError("This item is not in your inventory.")
                self.connection.execute(
                    """INSERT INTO character_equipment VALUES (?, ?, ?)
                       ON CONFLICT (character_id, slot_id) DO UPDATE SET item_id = excluded.item_id""",
                    (character_id, item.slot, identifier),
                )
            else:
                self.connection.execute(
                    "DELETE FROM character_equipment WHERE character_id = ? AND item_id = ?",
                    (character_id, identifier),
                )

    def craft_item(self, profile_id, character_id, identifier):
        recipe = RECIPES.get(identifier)
        if recipe is None:
            raise SaveError("Select a crafting recipe.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.character(profile_id, character_id)
            self.charge_gold(character_id, recipe.gold)
            for material, quantity in recipe.materials:
                self.take_item(character_id, material, quantity)
            self.add_item(character_id, identifier, 1)

    def consume_item(self, profile_id, character_id, identifier):
        item = ITEMS.get(identifier)
        if item is None or not item.consumable:
            raise SaveError("Select a consumable.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.character(profile_id, character_id)
            self.take_item(character_id, identifier)

    def charge_gold(self, character_id, cost):
        self.charge_currency(character_id, "gold", cost)

    def charge_currency(self, character_id, currency, cost):
        debit = self.connection.execute(
            """UPDATE character_currencies SET amount = amount - ?
               WHERE character_id = ? AND currency_id = ? AND amount >= ?""",
            (cost, character_id, currency, cost),
        )
        if debit.rowcount != 1:
            raise SaveError(f"There is insufficient {CURRENCIES[currency]}.")

    def add_item(self, character_id, identifier, quantity):
        self.connection.execute(
            """INSERT INTO character_items VALUES (?, ?, ?)
               ON CONFLICT (character_id, item_id) DO UPDATE SET quantity = quantity + excluded.quantity""",
            (character_id, identifier, quantity),
        )

    def take_item(self, character_id, identifier, quantity=1):
        count = self.inventory(character_id).get(identifier, 0)
        if count < quantity:
            raise SaveError(f"Requires {quantity} × {ITEMS[identifier].name}.")
        if count == quantity:
            self.connection.execute(
                "DELETE FROM character_items WHERE character_id = ? AND item_id = ?", (character_id, identifier)
            )
        else:
            self.connection.execute(
                "UPDATE character_items SET quantity = quantity - ? WHERE character_id = ? AND item_id = ?",
                (quantity, character_id, identifier),
            )

    @staticmethod
    def check_encounter(character, encounter):
        if character.tutorial_step == ORIENTATION:
            raise SaveError("Finish orientation before starting an encounter.")
        if character.level < encounter.required_level or (
            encounter.required_rank is not None and character.rank_id != encounter.required_rank
        ):
            raise SaveError("This character does not meet the trial requirements.")

    def start_battle(self, profile_id, character_id, encounter, carry=None, *, support=CURRENT_COMPANION):
        with self.connection:
            self.connection.execute("BEGIN")
            character = self.character(profile_id, character_id)
            self.check_encounter(character, encounter)
            attributes = self.battle_attributes(profile_id, character_id)
            division = self.division(character_id)
            studies = self.study_levels(character_id)
            equipped = self.equipment(character_id)
            loadout = self.loadout(character_id)
            inventory = self.inventory(character_id)
            if support is CURRENT_COMPANION:
                pet = self.active_pet(character_id)
                support = None
                if pet and pet.species_id in SPECIES:
                    pet = Pet(
                        pet.instance_id, pet.species_id, pet.nickname,
                        min(pet.level, rank_cap(character.rank_id)), pet.xp,
                    )
                    support = Support(pet, self.pet_moves(pet.instance_id))

        if division in DIVISIONS:
            attribute, bonus = DIVISIONS[division]
            attributes[attribute] = attributes.get(attribute, 0) + bonus
        for study_id, level in studies.items():
            attribute = STUDIES[study_id].attribute
            attributes[attribute] = attributes.get(attribute, 0) + level
        for slot, identifier in equipped.items():
            item = ITEMS.get(identifier)
            if item and item.slot == slot and item.bonus:
                attribute, bonus = item.bonus
                attributes[attribute] = attributes.get(attribute, 0) + bonus

        skills = tuple(identifier for identifier in loadout.values() if (
            identifier in TECHNIQUES and TECHNIQUES[identifier].price
        ))
        consumables = {
            identifier: inventory[identifier]
            for identifier, item in ITEMS.items()
            if item.consumable and identifier in inventory
        }
        return Battle(
            character.name, character.level, attributes, encounter, carry, skills=skills,
            consumables=consumables,
            consume_item=lambda identifier: self.consume_item(profile_id, character_id, identifier),
            support=support,
        )

    def mission_progress(self, character_id, identifier):
        return self.connection.execute(
            """SELECT completion_count, last_completed_utc FROM mission_progress
               WHERE character_id = ? AND mission_id = ?""",
            (character_id, identifier),
        ).fetchone()

    def mission_completed(self, character_id, identifier):
        row = self.mission_progress(character_id, identifier)
        return row is not None and row[0] > 0

    def completion_day(self, character_id, identifier):
        row = self.mission_progress(character_id, identifier)
        if row and row[0] > 0 and row[1]:
            return datetime.fromisoformat(row[1]).astimezone(timezone.utc).date()
        return None

    def daily_task_status(self, character_id, today):
        claimed = self.completion_day(character_id, DAILY_TASK_ID)
        if claimed and claimed >= today:
            return "Daily task reward already claimed."
        if self.completion_day(character_id, PATROL.identifier) != today:
            return "Clear Lower Walk Patrol today to claim the daily task."
        return None

    def scratch_receipt(self, character_id, today):
        last_draw = None
        for choice, identifier in enumerate(SCRATCH_TICKETS):
            completed = self.completion_day(character_id, identifier)
            if completed and completed >= today and (last_draw is None or completed > last_draw[0]):
                last_draw = completed, choice
        if last_draw is None:
            return None
        day, choice = last_draw
        return choice, scratch_reward(day, character_id, choice)

    def claim_daily_task(self, profile_id, character_id):
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.require_village_access(profile_id, character_id)
            now = datetime.now(timezone.utc)
            reason = self.daily_task_status(character_id, now.date())
            if reason:
                raise SaveError(reason)
            self.record_mission_progress(character_id, DAILY_TASK_ID, now)
            self.grant_goods(character_id, DAILY_TASK_REWARD.currencies, DAILY_TASK_REWARD.items)
        return DAILY_TASK_REWARD

    def claim_scratch(self, profile_id, character_id, choice):
        if type(choice) is not int or not 0 <= choice < len(SCRATCH_TICKETS):
            raise SaveError("Select a scratch ticket.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.require_village_access(profile_id, character_id)
            now = datetime.now(timezone.utc)
            if self.scratch_receipt(character_id, now.date()):
                raise SaveError("A scratch reward has already been claimed today.")
            reward = scratch_reward(now.date(), character_id, choice)
            self.record_mission_progress(character_id, SCRATCH_TICKETS[choice], now)
            self.grant_goods(character_id, reward.currencies, reward.items)
        return reward

    def exchange_supplies(self, profile_id, character_id, identifier):
        exchange = EXCHANGES.get(identifier)
        if exchange is None:
            raise SaveError("Select a supply exchange.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self.require_village_access(profile_id, character_id)
            self.charge_currency(character_id, exchange.currency, exchange.price)
            self.grant_goods(character_id, exchange.reward.currencies, exchange.reward.items)

    def require_village_access(self, profile_id, character_id):
        character = self.character(profile_id, character_id)
        if character.tutorial_step == ORIENTATION:
            raise SaveError("Finish orientation to enter Alder Reach.")
        return character

    def mission_limit_reached(self, character_id, mission, now):
        row = self.mission_progress(character_id, mission.identifier)
        if not row or row[0] == 0:
            return False
        if not mission.daily or row[1] is None:
            return True
        return datetime.fromisoformat(row[1]).astimezone(timezone.utc).date() >= now.date()

    def mission_lock_reason(self, character, mission, now=None):
        if now is None:
            now = datetime.now(timezone.utc)
        if character.tutorial_step == ORIENTATION:
            return "Finish orientation."
        if character.level < mission.required_level:
            return f"Requires level {mission.required_level}."
        prerequisite = mission.prerequisite
        if prerequisite and not self.mission_completed(character.character_id, prerequisite.identifier):
            return f"Complete {prerequisite.title} first."
        if self.mission_limit_reached(character.character_id, mission, now):
            if mission.daily:
                return "Daily clear recorded. Resets at 00:00 UTC."
            return f"{mission.category} complete."
        return None

    def start_mission(self, profile_id, character_id, mission):
        character = self.character(profile_id, character_id)
        reason = self.mission_lock_reason(character, mission)
        if reason:
            raise SaveError(reason)
        solved = bool(mission.puzzle_flag and self.mission_completed(character_id, mission.puzzle_flag))
        return MissionRun(mission, character_id, solved)

    def align_beacon(self, profile_id, character_id, run):
        if run.character_id != character_id:
            raise SaveError("This mission belongs to another character.")
        run.check_puzzle()
        mission = run.mission
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            reason = self.mission_lock_reason(self.character(profile_id, character_id), mission)
            if reason:
                raise SaveError(reason)
            if not self.mission_completed(character_id, mission.puzzle_flag):
                self.record_mission_progress(character_id, mission.puzzle_flag, datetime.now(timezone.utc))
        run.puzzle_solved = True

    def record_mission_progress(self, character_id, identifier, now):
        self.connection.execute(
            """INSERT INTO mission_progress (character_id, mission_id, completion_count, last_completed_utc)
               VALUES (?, ?, 1, ?)
               ON CONFLICT (character_id, mission_id) DO UPDATE
                 SET completion_count = completion_count + 1, last_completed_utc = excluded.last_completed_utc""",
            (character_id, identifier, now.isoformat()),
        )

    def claim_mission(self, profile_id, character_id, run):
        if run.character_id != character_id:
            raise SaveError("This mission belongs to another character.")
        if not run.final_victory:
            raise SaveError("Clear every wave before claiming the mission reward.")
        mission = run.mission
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            now = datetime.now(timezone.utc)
            if self.mission_limit_reached(character_id, mission, now):
                return False
            reason = self.mission_lock_reason(character, mission, now)
            if reason:
                raise SaveError(reason)
            if mission.puzzle_flag and not self.mission_completed(character_id, mission.puzzle_flag):
                raise SaveError("Align the beacon before claiming the mission reward.")
            self.record_mission_progress(character_id, mission.identifier, now)
            self.grant_rewards(character, mission.xp, mission.gold, support=run.battle.support)
            self.grant_goods(character_id, mission.currencies, mission.materials)
        return True

    def spend_attribute(self, profile_id, character_id, attribute):
        if attribute not in ATTRIBUTES:
            raise SaveError("Unknown attribute.")
        with self.connection:
            spent = self.connection.execute(
                """UPDATE characters SET free_attribute_points = free_attribute_points - 1
                   WHERE character_id = ? AND profile_id = ? AND free_attribute_points >= 1""",
                (character_id, profile_id),
            )
            if spent.rowcount != 1:
                raise SaveError("No attribute point is available for this character.")
            self.connection.execute(
                """INSERT INTO character_attributes VALUES (?, ?, 1)
                   ON CONFLICT (character_id, attribute_id) DO UPDATE SET points = points + 1""",
                (character_id, attribute),
            )

    def choose_division(self, profile_id, character_id, division):
        if division not in DIVISIONS:
            raise SaveError("Unknown division.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            if not has_rank(character.rank_id, "wayfarer"):
                raise SaveError("Reach Wayfarer to choose a division.")
            if self.division(character_id) is not None:
                raise SaveError("A division has already been selected.")
            self.connection.execute(
                "INSERT INTO character_specializations VALUES (?, 'division', ?)",
                (character_id, division),
            )

    def upgrade_study(self, profile_id, character_id, study_id):
        study = STUDIES.get(study_id)
        if study is None:
            raise SaveError("Unknown study.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            if not has_rank(character.rank_id, study.rank):
                raise SaveError(f"Reach {study.rank.title()} to unlock {study.title}.")
            level = self.study_levels(character_id).get(study_id, 0)
            if level >= len(UPGRADE_COSTS):
                raise SaveError(f"{study.title} is already at its highest level.")
            spent = self.connection.execute(
                """UPDATE character_currencies SET amount = amount - ?
                   WHERE character_id = ? AND currency_id = 'gold' AND amount >= ?""",
                (UPGRADE_COSTS[level], character_id, UPGRADE_COSTS[level]),
            )
            if spent.rowcount != 1:
                raise SaveError("There is insufficient gold for this upgrade.")
            self.connection.execute(
                """INSERT INTO character_advanced_skills VALUES (?, ?, ?, 1)
                   ON CONFLICT (character_id, branch, skill_id)
                   DO UPDATE SET skill_level = skill_level + 1""",
                (character_id, study.branch, study_id),
            )

    def claim_training_victory(self, profile_id, character_id, *, support=None):
        return self.claim_victory(profile_id, character_id, TRAINING, support=support)

    def claim_victory(self, profile_id, character_id, encounter, *, support=None):
        """Claim a first clear. Every write succeeds or rolls back together."""
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            if self.connection.execute(
                """SELECT 1 FROM mission_progress
                   WHERE character_id = ? AND mission_id = ? AND completion_count > 0""",
                (character_id, encounter.mission_id),
            ).fetchone():
                return False
            self.check_encounter(character, encounter)
            self.connection.execute(
                """INSERT INTO mission_progress
                       (character_id, mission_id, completion_count, last_completed_utc)
                   VALUES (?, ?, 1, ?)
                   ON CONFLICT (character_id, mission_id) DO UPDATE
                     SET completion_count = 1, last_completed_utc = excluded.last_completed_utc
                   WHERE mission_progress.completion_count = 0""",
                (character_id, encounter.mission_id, datetime.now(timezone.utc).isoformat()),
            )
            self.grant_rewards(character, encounter.xp, encounter.gold, encounter.promoted_rank, support=support)
        return True

    def grant_rewards(self, character, xp_award, gold, promoted_rank=None, *, support=None):
        xp = character.xp + xp_award
        if xp > 2**63 - 1:
            raise SaveError("The experience award exceeds the save format's limit.")
        level = max(character.level, level_for_xp(xp))
        earned_points = (level - character.level) * POINTS_PER_LEVEL
        rank = promoted_rank or character.rank_id
        self.connection.execute(
            """UPDATE characters SET xp = ?, level = ?, rank_id = ?,
                   free_attribute_points = free_attribute_points + ? WHERE character_id = ?""",
            (xp, level, rank, earned_points, character.character_id),
        )
        self.add_gold(character.character_id, gold)
        if support or promoted_rank:
            for pet in self.pets(character.character_id):
                if pet.species_id not in SPECIES:
                    continue
                gain = xp_award // 5 if support and pet.instance_id == support.pet.instance_id else 0
                if gain or promoted_rank:
                    self.update_pet_progress(pet, pet.xp + gain, rank)

    def add_gold(self, character_id, gold):
        self.add_currency(character_id, "gold", gold)

    def add_currency(self, character_id, currency, amount):
        self.connection.execute(
            """INSERT INTO character_currencies (character_id, currency_id, amount)
               VALUES (?, ?, ?)
               ON CONFLICT (character_id, currency_id) DO UPDATE
                 SET amount = character_currencies.amount + excluded.amount""",
            (character_id, currency, amount),
        )

    def grant_goods(self, character_id, currencies, items):
        for currency, amount in currencies:
            self.add_currency(character_id, currency, amount)
        for identifier, count in items:
            self.add_item(character_id, identifier, count)
