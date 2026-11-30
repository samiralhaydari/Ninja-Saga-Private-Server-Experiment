"""Alder Reach buildings, travel, and Town Hall controls."""

from datetime import datetime, timezone
import sqlite3
import tkinter as tk
from tkinter import ttk

from .companion_window import CompanionWindow
from .gear_window import GearWindow
from .mission_window import MissionRoom
from .missions import BEACON, MISSIONS, SLUICE, TOWER
from .progression_window import ProgressionWindow
from .store import SaveError
from .world import DAILY_TASK_REWARD, EXCHANGES, SCRATCH_TICKETS


class VillageWindow(tk.Toplevel):
    def __init__(self, parent, store, profile_id, character_id, on_close, open_training):
        super().__init__(parent)
        self.store = store
        self.profile_id = profile_id
        self.character_id = character_id
        self.on_close = on_close
        self.open_training = open_training
        self.speaker = "Watchkeeper"
        self.title("Alder Reach")
        self.transient(parent.winfo_toplevel())
        self.minsize(610, 400)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        self.wallet = ttk.Label(body)
        self.wallet.pack(anchor="w", pady=(0, 8))
        self.tabs = ttk.Notebook(body)
        self.tabs.pack(fill="both", expand=True)
        self.build_square()
        self.build_locations()
        self.build_town_hall()
        ttk.Button(body, text="Close", command=self.close).pack(anchor="e", pady=(8, 0))
        self.refresh()
        self.grab_set()

    def page(self, name):
        page = ttk.Frame(self.tabs, padding=12)
        self.tabs.add(page, text=name)
        return page

    def build_square(self):
        page = self.page("Village Square")
        buildings = ttk.LabelFrame(page, text="Buildings", padding=8)
        buildings.pack(fill="x", pady=(0, 10))
        for index, (label, window) in enumerate((
            ("Mission Room", MissionRoom), ("Academy and Gear", GearWindow),
            ("Villa", CompanionWindow), ("Progression Hall", ProgressionWindow),
        )):
            ttk.Button(
                buildings, text=label, command=lambda window=window: self.open_building(window),
            ).grid(row=index // 3, column=index % 3, sticky="ew", padx=(0, 4), pady=(0, 4))
        ttk.Button(
            buildings, text="Training Ring",
            command=lambda: self.open_training(parent=self, on_return=self.return_to_village),
        ).grid(row=1, column=1, sticky="ew", padx=(0, 4), pady=(0, 4))
        people = ttk.LabelFrame(page, text="People", padding=8)
        people.pack(fill="x")
        for name in ("Watchkeeper", "Bellkeeper"):
            ttk.Button(people, text=name, command=lambda name=name: self.speak(name)).pack(
                side="left", padx=(0, 4),
            )
        self.dialogue = ttk.Label(page, wraplength=510, justify="left")
        self.dialogue.pack(anchor="w", pady=(10, 0))

    def speak(self, name):
        self.speaker = name
        character = self.character_id
        if name == "Watchkeeper":
            if self.store.mission_completed(character, BEACON.identifier):
                line = "The beacon is lit. Check the Sluiceway and Lower Walk on the Locations board."
            else:
                line = "Start at Beacon Gate. You can earn level 2 in the Training Ring when you need it."
        elif self.store.mission_completed(character, TOWER.identifier):
            line = "The evening signal is back. The Festival Garden is open for the relay."
        elif self.store.mission_completed(character, SLUICE.identifier):
            line = "The wheel is turning. We can restore the signal at the Bell Tower."
        else:
            line = "The tower stays closed until the Sluiceway Survey is done."
        self.dialogue.configure(text=f"{name} — “{line}”")

    def build_locations(self):
        page = self.page("Locations")
        self.locations = tk.Listbox(page, height=len(MISSIONS), exportselection=False)
        self.locations.pack(fill="x")
        for mission in MISSIONS:
            self.locations.insert(tk.END, f"{mission.location} · {mission.title}")
        self.locations.selection_set(0)
        self.locations.bind("<<ListboxSelect>>", lambda _event: self.show_location())
        self.location_status = ttk.Label(page, wraplength=510)
        self.location_status.pack(anchor="w", pady=8)
        self.travel = ttk.Button(page, text="Travel", command=self.travel_to_mission)
        self.travel.pack(anchor="w")

    def selected_location(self):
        selection = self.locations.curselection()
        return MISSIONS[selection[0]] if selection else None

    def show_location(self):
        mission = self.selected_location()
        reason = self.store.mission_lock_reason(self.character, mission) if mission else "Select a location."
        self.location_status.configure(text=reason or mission.briefing)
        self.travel.configure(state="disabled" if reason else "normal")

    def travel_to_mission(self):
        mission = self.selected_location()
        if mission:
            self.open_building(MissionRoom, initial=mission)

    def build_town_hall(self):
        page = self.page("Town Hall")
        task = ttk.LabelFrame(page, text="Daily task", padding=8)
        task.pack(fill="x")
        self.daily_status = ttk.Label(task, wraplength=485)
        self.daily_status.pack(anchor="w")
        self.task_button = ttk.Button(
            task, text="Claim", command=lambda: self.perform(self.store.claim_daily_task),
        )
        self.task_button.pack(anchor="w", pady=(5, 0))

        scratch = ttk.LabelFrame(page, text="Daily scratch", padding=8)
        scratch.pack(fill="x", pady=(8, 0))
        self.scratch_status = ttk.Label(scratch, wraplength=485)
        self.scratch_status.pack(anchor="w")
        tickets = ttk.Frame(scratch)
        tickets.pack(anchor="w", pady=(5, 0))
        self.ticket_buttons = []
        for choice in range(len(SCRATCH_TICKETS)):
            button = ttk.Button(
                tickets, text=f"Ticket {choice + 1}",
                command=lambda choice=choice: self.perform(self.store.claim_scratch, choice),
            )
            button.pack(side="left", padx=(0, 4))
            self.ticket_buttons.append(button)

        exchange = ttk.LabelFrame(page, text="Supply exchange", padding=8)
        exchange.pack(fill="x", pady=(8, 0))
        self.exchange_buttons = {}
        for key, offer in EXCHANGES.items():
            button = ttk.Button(
                exchange, text=offer.label,
                command=lambda key=key: self.perform(self.store.exchange_supplies, key),
            )
            button.pack(side="left", padx=(0, 4))
            self.exchange_buttons[key] = button
        self.status = ttk.Label(page, wraplength=510)
        self.status.pack(anchor="w", pady=(6, 0))

    def refresh(self):
        self.character = self.store.require_village_access(self.profile_id, self.character_id)
        wallet = self.store.wallet(self.character_id)
        self.wallet.configure(text=(
            f"{self.character.name} · {wallet.get('gold', 0)} gold · "
            f"{wallet.get('tp', 0)} TP · {wallet.get('ss', 0)} SS"
        ))
        self.speak(self.speaker)
        self.show_location()
        today = datetime.now(timezone.utc).date()
        reason = self.store.daily_task_status(self.character_id, today)
        self.daily_status.configure(text=reason or f"Patrol cleared. Reward · {DAILY_TASK_REWARD.label}.")
        self.task_button.configure(state="disabled" if reason else "normal")
        receipt = self.store.scratch_receipt(self.character_id, today)
        receipt_text = f"Ticket {receipt[0] + 1} revealed {receipt[1].label}." if receipt else "Choose one free ticket."
        self.scratch_status.configure(text=receipt_text)
        for button in self.ticket_buttons:
            button.configure(state="disabled" if receipt else "normal")
        for key, offer in EXCHANGES.items():
            available = wallet.get(offer.currency, 0) >= offer.price
            self.exchange_buttons[key].configure(state="normal" if available else "disabled")

    def perform(self, operation, *args):
        try:
            reward = operation(self.profile_id, self.character_id, *args)
            self.refresh()
        except (SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
        else:
            self.status.configure(text=f"Received {reward.label}." if reward else "Exchange complete.")

    def open_building(self, window, **options):
        window(self, self.store, self.profile_id, self.character_id, self.return_to_village, **options)

    def return_to_village(self):
        self.grab_set()
        self.refresh()

    def close(self):
        self.destroy()
        self.on_close()
