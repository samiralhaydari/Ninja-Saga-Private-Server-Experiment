"""Companion catalogue, Villa, and move training controls."""

import sqlite3
import tkinter as tk
from tkinter import ttk

from .companions import MOVES, SPECIES, rank_cap, villa_price
from .store import SaveError


class CompanionWindow(tk.Toplevel):
    def __init__(self, parent, store, profile_id, character_id, on_close):
        super().__init__(parent)
        self.store = store
        self.profile_id = profile_id
        self.character_id = character_id
        self.on_close = on_close
        self.title("Companions and Villa")
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())
        self.minsize(605, 390)

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        self.gold_label = ttk.Label(body)
        self.gold_label.pack(anchor="w")
        self.roster = tk.Listbox(body, height=4, exportselection=False)
        self.roster.pack(fill="x", pady=(8, 8))
        self.roster.bind("<<ListboxSelect>>", lambda _event: self.show_selection())
        self.details = ttk.Label(body, wraplength=555)
        self.details.pack(anchor="w")

        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=(8, 0))
        self.buttons = {}
        for index, name in enumerate(("Adopt", "Set active", "Set inactive", "Train at Villa")):
            button = ttk.Button(controls, text=name, command=lambda key=name: self.execute(key))
            button.grid(row=0, column=index, padx=(0, 6))
            self.buttons[name] = button

        moves = ttk.LabelFrame(body, text="Move training", padding=8)
        moves.pack(fill="x", pady=(10, 0))
        moves.columnconfigure(0, weight=1)
        self.move_labels = []
        for row in range(2):
            label = ttk.Label(moves, wraplength=415, justify="left")
            label.grid(row=row, column=0, sticky="w", pady=2)
            name = f"Learn {row + 1}"
            button = ttk.Button(moves, text="Learn", command=lambda key=name: self.execute(key))
            button.grid(row=row, column=1, sticky="e")
            self.move_labels.append(label)
            self.buttons[name] = button

        self.status = ttk.Label(body, wraplength=555)
        self.status.pack(anchor="w", pady=(8, 0))
        ttk.Button(body, text="Close", command=self.close).pack(anchor="e")
        self.rows = []
        self.refresh()
        self.grab_set()

    @property
    def selected(self):
        indices = self.roster.curselection()
        return self.rows[indices[0]] if indices else (None, None)

    def refresh(self):
        previous_species, previous_pet = self.selected
        character = self.store.character(self.profile_id, self.character_id)
        self.gold = self.store.gold(self.character_id)
        self.cap = rank_cap(character.rank_id)
        self.active = self.store.active_pet(self.character_id)
        owned = self.store.pets(self.character_id)
        species_owned = {pet.species_id for pet in owned}
        self.rows = [(pet.species_id, pet) for pet in owned] + [
            (species_id, None) for species_id in SPECIES if species_id not in species_owned
        ]
        self.gold_label.configure(text=f"{self.gold} gold · Current rank allows companion level {self.cap}")
        self.roster.delete(0, tk.END)
        selected_index = 0
        for index, (species_id, pet) in enumerate(self.rows):
            if pet:
                description = "Active" if self.active == pet else "Owned"
                self.roster.insert(tk.END, f"{pet.name} · {description}")
            else:
                self.roster.insert(tk.END, f"{SPECIES[species_id].name} · Available to adopt")
            if species_id == previous_species and (
                previous_pet is None or (pet and pet.instance_id == previous_pet.instance_id)
            ):
                selected_index = index
        self.roster.selection_set(selected_index)
        self.roster.see(selected_index)
        self.show_selection()

    def show_selection(self):
        species_id, pet = self.selected
        species = SPECIES.get(species_id)
        self.actions = {}
        if pet:
            details = f"{pet.name} · Level {pet.level} · {pet.xp} XP"
            if species is None:
                details += " · Local moves unavailable."
            if self.active == pet:
                self.actions["Set inactive"] = (self.store.set_active_pet, (None,), True)
                details += " · Set inactive to train at the Villa."
            elif species:
                self.actions["Set active"] = (self.store.set_active_pet, (pet.instance_id,), True)
                price = villa_price(pet.level)
                self.actions["Train at Villa"] = (
                    self.store.train_pet, (pet.instance_id,), pet.level < self.cap and self.gold >= price,
                )
                details += " · At rank cap." if pet.level >= self.cap else f" · Villa level-up costs {price} gold."
        elif species:
            details = f"{species.name} · Adoption costs {species.price} gold."
            self.actions["Adopt"] = (self.store.adopt_pet, (species_id,), self.gold >= species.price)
        else:
            details = "Select a companion."
        self.details.configure(text=details)
        self.show_moves(species, pet)
        for name, button in self.buttons.items():
            if name in self.actions:
                button.grid()
                button.configure(state="normal" if self.actions[name][2] else "disabled")
            else:
                button.grid_remove()

    def show_moves(self, species, pet):
        learned = self.store.pet_moves(pet.instance_id) if pet else ()
        identifiers = species.moves if species else ()
        for row, label in enumerate(self.move_labels):
            if row >= len(identifiers):
                label.configure(text="")
                continue
            identifier = identifiers[row]
            move = MOVES[identifier]
            if identifier in learned:
                requirement = "Learned."
            else:
                requirement = f"Level {move.level} · {move.price} gold."
                if pet:
                    self.actions[f"Learn {row + 1}"] = (
                        self.store.learn_pet_move, (pet.instance_id, identifier),
                        min(pet.level, self.cap) >= move.level and self.gold >= move.price,
                    )
            label.configure(text=(
                f"{move.name} · {move.description} "
                f"{move.cooldown}-turn cooldown. {requirement}"
            ))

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
