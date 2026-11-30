"""Run the standalone desktop profile selector."""

import argparse
from contextlib import closing, suppress
from dataclasses import asdict, replace
import os
from pathlib import Path
import sqlite3
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from .battle import TRAINING
from .battle_window import BattleWindow
from .companion_window import CompanionWindow
from .display import Display, DisplayOptions, OptionsWindow
from .gear_window import GearWindow
from .mission_window import MissionRoom
from .progression_window import ProgressionWindow
from .village_window import VillageWindow
from .store import ORIENTATION, READY, SaveError, SaveStore


def default_save_path():
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "Offline Character Workspace" / "save.sqlite3"


class BootstrapWindow(ttk.Frame):
    def __init__(self, root, store):
        super().__init__(root, padding=20)
        self.store = store
        self.display = Display(root)
        self.pack(fill="both", expand=True)
        self.rowconfigure(1, weight=1)
        self.columnconfigure((0, 1), weight=1, uniform="lists")

        header = ttk.Frame(self)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        ttk.Label(header, image=self.display.icon).pack(side="left", padx=(0, 12))
        ttk.Label(header, text="Alder Reach", style="Title.TLabel").pack(side="left")
        self.wallet_label = ttk.Label(header, style="Wallet.TLabel")
        self.wallet_label.pack(side="right")

        menu = tk.Menu(root)
        game = tk.Menu(menu, tearoff=False)
        game.add_command(label="Options", command=self.open_options)
        game.add_command(label="Toggle fullscreen", accelerator="F11", command=self.toggle_fullscreen)
        game.add_separator()
        game.add_command(label="Exit", command=root.destroy)
        menu.add_cascade(label="Game", menu=game)
        root.configure(menu=menu)
        root.bind("<F11>", self.toggle_fullscreen)
        root.bind("<Escape>", self.leave_fullscreen)

        self.profile_list, self.profile_entry, self.profile_button = self.make_list(
            "Profiles", 0, "New profile", self.add_profile
        )
        self.character_list, self.character_entry, self.character_button = self.make_list(
            "Characters", 1, "New character", self.add_character
        )
        self.profile_list.bind("<<ListboxSelect>>", self.on_profile_selected)
        self.character_list.bind("<<ListboxSelect>>", self.on_character_selected)

        details = ttk.LabelFrame(self, text="Character", padding=12)
        details.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        details.columnconfigure(0, weight=1)
        self.summary = ttk.Label(details, text="Select a character to open its save.", wraplength=510)
        self.summary.grid(row=0, column=0, sticky="w")
        self.status = ttk.Label(self, wraplength=510)
        self.status.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        toolbar = ttk.Frame(self)
        toolbar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        toolbar.columnconfigure(tuple(range(4)), weight=1, uniform="buttons")
        controls = (
            ("profile_panel", "Profile", self.open_profile),
            ("orientation", "Finish orientation", self.finish_orientation),
            ("village", "Enter village", self.open_village),
            ("training", "Training Ring", self.open_training),
            ("progression", "Progression", self.open_progression),
            ("mission", "Mission Room", self.open_missions),
            ("gear", "Techniques", self.open_gear),
            ("equipment", "Gear", lambda: self.open_gear(initial="Gear")),
            ("items", "Items", lambda: self.open_gear(initial="Items")),
            ("pet", "Companions", self.open_companions),
            ("options", "Options", self.open_options),
        )
        for index, (name, label, command) in enumerate(controls):
            style = "Primary.TButton" if name in ("orientation", "village") else "TButton"
            button = ttk.Button(toolbar, text=label, command=command, style=style)
            button.grid(row=index // 4, column=index % 4, sticky="ew", padx=(0, 5), pady=(0, 5))
            setattr(self, f"{name}_button", button)
        self.refresh_profiles()
        if not self.profile_rows:
            self.profile_entry.focus_set()

    def make_list(self, title, column, action, callback):
        panel = ttk.LabelFrame(self, text=title, padding=12)
        panel.grid(row=1, column=column, sticky="nsew", padx=(0, 6) if column == 0 else (6, 0))
        panel.rowconfigure(0, weight=1)
        panel.columnconfigure(0, weight=1)
        listing = tk.Listbox(panel, exportselection=False, height=8, activestyle="none")
        listing.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(panel, orient="vertical", command=listing.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        listing.configure(yscrollcommand=scrollbar.set)
        ttk.Label(panel, text="Name").grid(row=1, column=0, sticky="w", pady=(10, 2))
        entry = ttk.Entry(panel)
        entry.grid(row=2, column=0, columnspan=2, sticky="ew")
        entry.bind("<Return>", lambda _event: callback())
        button = ttk.Button(panel, text=action, command=callback)
        button.grid(row=3, column=0, sticky="w", pady=(8, 0))
        return listing, entry, button

    @staticmethod
    def selected(listing, rows):
        selection = listing.curselection()
        return rows[selection[0]] if selection else None

    @staticmethod
    def fill_list(listing, labels, selected):
        listing.delete(0, tk.END)
        for label in labels:
            listing.insert(tk.END, label)
        if selected is not None:
            listing.selection_set(selected)
            listing.see(selected)

    def refresh_profiles(self, selected_id=None):
        self.profile_rows = self.store.profiles()
        index = next(
            (i for i, row in enumerate(self.profile_rows) if row.profile_id == selected_id),
            0 if self.profile_rows else None,
        )
        self.fill_list(self.profile_list, (row.display_name for row in self.profile_rows), index)
        self.load_selected_profile()

    def refresh_characters(self, selected_id=None):
        profile = self.selected(self.profile_list, self.profile_rows)
        self.character_rows = self.store.characters(profile.profile_id) if profile else []
        index = next(
            (i for i, row in enumerate(self.character_rows) if row.character_id == selected_id),
            0 if self.character_rows else None,
        )
        self.fill_list(self.character_list, (row.name for row in self.character_rows), index)
        for control in (self.character_entry, self.character_button):
            control.configure(state="normal" if profile else "disabled")
        self.on_character_selected()

    def on_profile_selected(self, _event=None):
        self.run_action(self.load_selected_profile)

    def load_selected_profile(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        if profile:
            options = self.store.profile_display(profile.profile_id)
            self.display.apply(DisplayOptions.from_saved(options))
        self.profile_panel_button.configure(state="normal" if profile else "disabled")
        self.refresh_characters()

    def on_character_selected(self, _event=None):
        character = self.selected(self.character_list, self.character_rows)
        text = "Select a character to open its save."
        pending = character is not None and character.tutorial_step == ORIENTATION
        wallet_text = ""
        if character:
            rank = character.rank_id.replace("_", " ").capitalize()
            text = f"{character.name} · {rank} · Level {character.level} · {character.xp} XP"
            if pending:
                text += "\nOrientation · Your character is saved on this device."
            elif character.tutorial_step == READY:
                text += "\nOrientation complete."
            wallet = self.store.wallet(character.character_id)
            wallet_text = f"{wallet.get('gold', 0)} gold · {wallet.get('tp', 0)} TP · {wallet.get('ss', 0)} SS"
        self.wallet_label.configure(text=wallet_text)
        self.summary.configure(text=text)
        self.orientation_button.configure(state="normal" if pending else "disabled")
        for button in (
            self.training_button, self.progression_button, self.mission_button, self.gear_button,
            self.equipment_button, self.items_button, self.pet_button, self.village_button,
        ):
            button.configure(state="normal" if character and not pending else "disabled")

    def run_action(self, action, success=""):
        try:
            action()
        except (SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
        else:
            self.status.configure(text=success)

    def add_profile(self):
        def create():
            profile_id = self.store.create_profile(self.profile_entry.get())
            self.profile_entry.delete(0, tk.END)
            self.refresh_profiles(profile_id)
            self.character_entry.focus_set()

        self.run_action(create, "Profile saved.")

    def add_character(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        if profile is None:
            return

        def create():
            character_id = self.store.create_character(profile.profile_id, self.character_entry.get())
            self.character_entry.delete(0, tk.END)
            self.refresh_characters(character_id)

        self.run_action(create, "Character saved.")

    def open_profile(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        if not profile:
            return
        panel = tk.Toplevel(self)
        panel.title("Profile")
        panel.transient(self.winfo_toplevel())
        panel.bind("<Escape>", lambda _event: panel.destroy())
        body = ttk.Frame(panel, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=profile.display_name, wraplength=340).pack(anchor="w")
        count = len(self.character_rows)
        ttk.Label(body, text=f"Saved characters · {count}").pack(anchor="w", pady=(3, 12))

        def delete():
            if not messagebox.askyesno(
                "Delete profile?", f"Delete {profile.display_name} and all its saved characters?",
                icon="warning", default="no", parent=panel,
            ):
                return

            def remove():
                self.store.delete_profile(profile.profile_id)
                panel.destroy()
                self.refresh_profiles()

            self.run_action(remove, "Profile deleted.")

        ttk.Button(body, text="Delete profile…", command=delete).pack(side="left", padx=(0, 6))
        ttk.Button(body, text="Close", command=panel.destroy).pack(side="left")
        panel.grab_set()

    def save_display(self, options):
        def save():
            profile = self.selected(self.profile_list, self.profile_rows)
            if profile:
                self.store.save_profile_display(profile.profile_id, asdict(options))
            self.display.apply(options)

        self.run_action(save, "Display updated.")

    def open_options(self):
        OptionsWindow(self, self.display.options, self.save_display)

    def toggle_fullscreen(self, _event=None):
        options = self.display.options
        self.save_display(replace(options, fullscreen=not options.fullscreen))

    def leave_fullscreen(self, _event=None):
        if self.display.options.fullscreen:
            self.save_display(replace(self.display.options, fullscreen=False))

    def finish_orientation(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None:
            return

        def finish():
            self.store.finish_orientation(profile.profile_id, character.character_id)
            self.refresh_characters(character.character_id)

        self.run_action(finish, "Orientation progress saved.")

    def open_training(self, *, parent=None, on_return=None):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def launch():
            battle = self.store.start_battle(profile.profile_id, character.character_id, TRAINING)

            def save_win():
                return self.store.claim_training_victory(
                    profile.profile_id, character.character_id, support=battle.support,
                )

            def refresh():
                self.run_action(lambda: self.refresh_characters(character.character_id))

            BattleWindow(parent or self, battle, save_win, on_return or refresh)

        self.run_action(launch)

    def open_progression(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def refresh():
            self.run_action(lambda: self.refresh_characters(character.character_id))

        self.run_action(lambda: ProgressionWindow(
            self, self.store, profile.profile_id, character.character_id, refresh
        ))

    def open_missions(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def refresh():
            self.run_action(lambda: self.refresh_characters(character.character_id))

        self.run_action(lambda: MissionRoom(
            self, self.store, profile.profile_id, character.character_id, refresh
        ))

    def open_gear(self, *, initial="Academy"):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def refresh():
            self.run_action(lambda: self.refresh_characters(character.character_id))

        self.run_action(lambda: GearWindow(
            self, self.store, profile.profile_id, character.character_id, refresh, initial=initial,
        ))

    def open_companions(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def refresh():
            self.run_action(lambda: self.refresh_characters(character.character_id))

        self.run_action(lambda: CompanionWindow(
            self, self.store, profile.profile_id, character.character_id, refresh
        ))

    def open_village(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def refresh():
            self.run_action(lambda: self.refresh_characters(character.character_id))

        self.run_action(lambda: VillageWindow(
            self, self.store, profile.profile_id, character.character_id, refresh, self.open_training,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, default=default_save_path(), help="Local SQLite save path")
    arguments = parser.parse_args()
    try:
        root = tk.Tk()
        root.withdraw()
        root.title("Alder Reach")
        root.minsize(760, 540)
        width = min(1280, max(760, root.winfo_screenwidth() - 40))
        height = min(720, max(540, root.winfo_screenheight() - 65))
        root.geometry(f"{width}x{height}")
        try:
            with closing(SaveStore(arguments.save)) as store:
                BootstrapWindow(root, store)
                root.deiconify()
                root.mainloop()
        finally:
            with suppress(tk.TclError):
                root.destroy()
    except (OSError, ValueError, sqlite3.Error, tk.TclError) as error:
        if sys.stderr is None:
            with suppress(tk.TclError):
                messagebox.showerror("Alder Reach", str(error))
        else:
            print(f"Alder Reach: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
