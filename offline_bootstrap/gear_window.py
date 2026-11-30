"""Academy, equipment, shop, and crafting controls."""

import sqlite3
import tkinter as tk
from tkinter import ttk

from .catalog import ITEMS, RECIPES, TECHNIQUES
from .progression import has_rank
from .store import SaveError

SECTIONS = ("Academy", "Gear", "Items", "Shop", "Crafting")


class GearWindow(tk.Toplevel):
    def __init__(self, parent, store, profile_id, character_id, on_close, *, initial="Academy"):
        super().__init__(parent)
        self.store = store
        self.profile_id = profile_id
        self.character_id = character_id
        self.on_close = on_close
        self.title("Academy and Gear")
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())
        self.minsize(615, 430)

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        self.summary = ttk.Label(body, wraplength=565)
        self.summary.pack(anchor="w")
        tabs = ttk.Frame(body)
        tabs.pack(fill="x", pady=(8, 8))
        self.section = tk.StringVar(value=initial)
        for name in SECTIONS:
            ttk.Radiobutton(
                tabs, text=name, value=name, variable=self.section, command=self.change_section,
            ).pack(side="left", padx=(0, 12))

        self.listing = tk.Listbox(body, height=6, exportselection=False)
        self.listing.pack(fill="both", expand=True)
        self.listing.bind("<<ListboxSelect>>", lambda _event: self.show_selection())
        self.details = ttk.Label(body, wraplength=565, justify="left")
        self.details.pack(anchor="w", pady=(8, 6))

        self.slot_controls = ttk.Frame(body)
        self.slot_controls.pack(fill="x")
        ttk.Label(self.slot_controls, text="Skill slot").pack(side="left", padx=(0, 6))
        self.slot_picker = ttk.Combobox(
            self.slot_controls, values=tuple(range(1, 9)), state="readonly", width=4
        )
        self.slot_picker.current(0)
        self.slot_picker.pack(side="left")
        self.slot_picker.bind("<<ComboboxSelected>>", lambda _event: self.show_selection())
        self.slot_summary = ttk.Label(self.slot_controls, wraplength=485, justify="left")
        self.slot_summary.pack(side="left", padx=(8, 0))

        self.controls = ttk.Frame(body)
        self.controls.pack(fill="x", pady=(8, 0))
        self.actions = {}
        self.buttons = {}
        for name in ("Learn", "Set skill", "Clear slot", "Equip", "Unequip", "Buy", "Sell", "Craft"):
            self.buttons[name] = ttk.Button(
                self.controls, text=name, command=lambda name=name: self.execute(name)
            )
        ttk.Button(self.controls, text="Close", command=self.close).pack(side="right")
        self.status = ttk.Label(body, wraplength=565)
        self.status.pack(anchor="w", pady=(8, 0))

        self.entries = []
        self.refresh()
        self.grab_set()

    @property
    def selected(self):
        selected = self.listing.curselection()
        return self.entries[selected[0]] if selected else None

    def change_section(self):
        self.status.configure(text="")
        self.refresh()

    def refresh(self):
        previous = self.selected
        character_id = self.character_id
        self.character = self.store.character(self.profile_id, character_id)
        self.gold = self.store.gold(character_id)
        self.inventory = self.store.inventory(character_id)
        self.equipment = self.store.equipment(character_id)
        self.learned = self.store.learned(character_id)
        self.loadout = self.store.loadout(character_id)
        self.summary.configure(text=f"{self.character.name} · Level {self.character.level} · {self.gold} gold")
        section = self.section.get()
        if section == "Academy":
            self.slot_controls.pack(before=self.controls, fill="x")
            rows = [
                (identifier, f"{technique.track} · {technique.name}")
                for identifier, technique in TECHNIQUES.items() if technique.price
            ]
        else:
            self.slot_controls.pack_forget()
            rows = [
                (identifier, f"{item.name} · Owned {self.inventory.get(identifier, 0)}")
                for identifier, item in ITEMS.items()
                if (section == "Gear" and item.slot and identifier in self.inventory)
                or (section == "Items" and not item.slot and identifier in self.inventory)
                or (section == "Shop" and (item.buy or identifier in self.inventory))
                or (section == "Crafting" and identifier in RECIPES)
            ]
        self.listing.delete(0, tk.END)
        self.entries = [identifier for identifier, _ in rows]
        for _, label in rows:
            self.listing.insert(tk.END, label)
        if self.entries:
            index = self.entries.index(previous) if previous in self.entries else 0
            self.listing.selection_set(index)
            self.listing.see(index)
        self.show_selection()

    def show_selection(self):
        identifier = self.selected
        self.actions.clear()
        details = "No items in this view."
        if self.section.get() == "Academy":
            details = self.show_technique(identifier)
        elif identifier:
            item = ITEMS[identifier]
            equipped = self.equipment.get(item.slot) == identifier
            details = item.description
            if self.section.get() == "Gear" and item.slot:
                action = "Unequip" if equipped else "Equip"
                details += " Equipped." if equipped else ""
                self.actions[action] = (self.store.set_equipment, (identifier, not equipped), True)
            elif self.section.get() == "Shop":
                prices = []
                if item.buy:
                    prices.append(f"Buy for {item.buy} gold")
                    self.actions["Buy"] = (self.store.buy_item, (identifier,), self.gold >= item.buy)
                if item.sell:
                    prices.append(f"Sell for {item.sell} gold")
                    self.actions["Sell"] = (
                        self.store.sell_item, (identifier,), bool(self.inventory.get(identifier)) and not equipped,
                    )
                details += "\n" + " · ".join(prices)
            elif self.section.get() == "Crafting":
                recipe = RECIPES[identifier]
                costs = [f"{quantity} × {ITEMS[material].name}" for material, quantity in recipe.materials]
                details += f"\nRequires {recipe.gold} gold and {', '.join(costs)}."
                available = self.gold >= recipe.gold and all(
                    self.inventory.get(material, 0) >= quantity for material, quantity in recipe.materials
                )
                self.actions["Craft"] = (self.store.craft_item, (identifier,), available)
        self.details.configure(text=details)
        for name, button in self.buttons.items():
            if name in self.actions:
                button.configure(state="normal" if self.actions[name][2] else "disabled")
                button.pack(side="left", padx=(0, 6))
            else:
                button.pack_forget()

    def show_technique(self, identifier):
        slot = int(self.slot_picker.get())
        active = []
        for index, skill_id in self.loadout.items():
            name = TECHNIQUES[skill_id].name if skill_id in TECHNIQUES else skill_id
            active.append(f"{index} · {name}")
        self.slot_summary.configure(text="  |  ".join(active) or "All slots empty")
        self.actions["Clear slot"] = (self.store.set_skill_slot, (slot, None), slot in self.loadout)
        if identifier is None:
            return "Select a technique."
        technique = TECHNIQUES[identifier]
        learned = identifier in self.learned
        eligible = self.character.level >= technique.level and has_rank(self.character.rank_id, technique.rank)
        if learned:
            self.actions["Set skill"] = (
                self.store.set_skill_slot, (slot, identifier),
                identifier not in self.loadout.values(),
            )
            availability = "Learned."
        else:
            self.actions["Learn"] = (self.store.learn_technique, (identifier,), eligible and self.gold >= technique.price)
            availability = f"{technique.price} gold · Requires level {technique.level} and {technique.rank.title()}."
        return f"{technique.label}\n{technique.description}\n{availability}"

    def execute(self, name):
        operation, args, available = self.actions[name]
        if not available:
            return
        try:
            operation(self.profile_id, self.character_id, *args)
            self.refresh()
        except (SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
        else:
            self.status.configure(text="Saved.")

    def close(self):
        self.destroy()
        self.on_close()
