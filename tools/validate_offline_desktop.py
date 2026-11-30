"""Drive an extracted Linux package through its public Tk controls under Xvfb."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import time
import tkinter as tk

TCL_WIDGETS = """
proc widgets {parent class} {
    set found {}
    foreach child [winfo children $parent] {
        if {[winfo class $child] eq $class} {lappend found $child}
        set found [concat $found [widgets $child $class]]
    }
    return $found
}
proc windows {parent title} {
    foreach child [winfo children $parent] {
        if {[winfo toplevel $child] eq $child && [wm title $child] eq $title} {return $child}
        set found [windows $child $title]
        if {$found ne {}} {return $found}
    }
    return {}
}
"""


class Desktop:
    def __init__(self, root, name):
        self.root = root
        self.name = name
        self.call(TCL_WIDGETS)

    def call(self, *args):
        return self.root.tk.call("send", self.name, args[0] if len(args) == 1 else args)

    def widgets(self, parent, kind):
        return self.root.tk.splitlist(self.call("widgets", parent, kind))

    def window(self, title, parent="."):
        child = self.call("windows", parent, title)
        assert child, f"Missing window: {title}"
        return child

    def labels(self, scope):
        return [self.call(widget, "cget", "-text") for widget in self.widgets(scope, "TLabel")]

    def button(self, scope, label, *, prefix=False, kind="TButton"):
        for widget in self.widgets(scope, kind):
            name = self.call(widget, "cget", "-text")
            if (name.startswith(label) if prefix else name == label) and int(self.call("winfo", "ismapped", widget)):
                return widget
        raise AssertionError(f"Missing button in {scope}: {label}")

    def press(self, scope, label, **options):
        widget = self.button(scope, label, **options)
        assert not int(self.call(widget, "instate", "disabled")), f"Disabled button: {label}"
        self.call(widget, "invoke")
        self.call("update", "idletasks")

    def disabled(self, scope, label):
        return bool(int(self.call(self.button(scope, label), "instate", "disabled")))

    def select(self, listing, label):
        rows = self.root.tk.splitlist(self.call(listing, "get", 0, "end"))
        index, = [index for index, row in enumerate(rows) if label in row]
        self.call(listing, "selection", "clear", 0, "end")
        self.call(listing, "selection", "set", index)
        self.call("event", "generate", listing, "<<ListboxSelect>>")
        self.call("update", "idletasks")

    def create(self, field, name, button):
        entry = self.widgets(".", "TEntry")[field]
        self.call(entry, "insert", 0, name)
        self.press(".", button)

    def finish_battle(self, battle, expected):
        for _ in range(60):
            if any(label.startswith(expected) for label in self.labels(battle)):
                return
            self.press(battle, self.next_action(battle))
        raise AssertionError(f"Battle did not finish: {self.labels(battle)}")

    def next_action(self, battle):
        player, enemy, *_ = self.labels(battle)
        hp = int(re.search(r"HP (\d+)/", player)[1])
        if "ready to dodge" in enemy:
            return "Charge"
        if hp < 12 and not self.disabled(battle, "Mend · 5 CP"):
            return "Mend · 5 CP"
        return "Attack" if self.disabled(battle, "Pulse · 7 CP") else "Pulse · 7 CP"

    def battle_log(self, battle):
        text, = self.widgets(battle, "Text")
        return self.call(text, "get", "1.0", "end")


def rank_trial(gui, title, promoted):
    gui.press(".", "Progression")
    progress = gui.window("Character Progression")
    gui.press(progress, "Begin trial")
    battle = gui.window(title, progress)
    gui.finish_battle(battle, "Victory.")
    assert any(f"Promoted to {promoted}." in label for label in gui.labels(battle))
    gui.press(battle, "Close")
    gui.press(progress, "Close")


def mission(gui, title, route, waves, *, puzzle=False):
    gui.press(".", "Mission Room")
    room = gui.window("Mission Room")
    listing, = gui.widgets(room, "Listbox")
    gui.select(listing, title)
    gui.press(room, "Start mission")
    scene = gui.window(title, room)
    if puzzle:
        for _ in range(3):
            gui.press(scene, "Right")
        gui.press(scene, "Align")
        assert any("must match" in label for label in gui.labels(scene))
        dials = [
            button for button in gui.widgets(scene, "TButton")
            if gui.call(button, "cget", "-text") == "Dawn"
        ]
        assert len(dials) == 3
        gui.call(dials[1], "invoke")
        gui.call(dials[2], "invoke")
        gui.call(dials[2], "invoke")
        gui.press(scene, "Align")
    for direction in route.split():
        gui.press(scene, direction)
    for index, wave in enumerate(waves):
        gui.press(scene, "Fight")
        battle = gui.window(wave, scene)
        expected = "Mission complete." if index == len(waves) - 1 else "Wave cleared."
        gui.finish_battle(battle, expected)
        gui.press(battle, "Close")
    gui.press(scene, "Return to Mission Room")
    assert gui.disabled(room, "Start mission")
    gui.press(room, "Close")


def pick(gui, window, label):
    listing, = gui.widgets(window, "Listbox")
    gui.select(listing, label)


def play(gui):
    assert gui.call("wm", "title", ".") == "Alder Reach"
    gui.create(0, "Offline Test", "New profile")
    gui.create(1, "Trial Scout", "New character")
    assert gui.disabled(".", "Mission Room")
    gui.press(".", "Finish orientation")
    gui.press(".", "Training Ring")
    battle = gui.window("Training Ring")
    for action in ("Pulse · 7 CP", "Pulse · 7 CP", "Charge", "Attack", "Attack", "Attack"):
        gui.press(battle, action)
    assert "Victory. Saved 20 XP and 10 gold." in gui.labels(battle)
    log = gui.battle_log(battle)
    assert all(word in log for word in ("Lingering pulse", "dodged", "restored 6 CP"))
    gui.press(battle, "Close")
    assert any("Level 2 · 20 XP" in label for label in gui.labels("."))

    gui.press(".", "Training Ring")
    battle = gui.window("Training Ring")
    for action in ("Dodge", "Attack", "Mend · 5 CP", "Run"):
        gui.press(battle, action)
    assert "Retreated." in gui.labels(battle)
    assert "Trial Scout dodged" in gui.battle_log(battle)
    gui.press(battle, "Close")

    gui.press(".", "Companions")
    pets = gui.window("Companions and Villa")
    pick(gui, pets, "Moss Finch")
    gui.press(pets, "Adopt")
    gui.press(pets, "Set active")
    gui.press(pets, "Close")
    rank_trial(gui, "Lantern Trial", "Wayfarer")

    gui.press(".", "Companions")
    pets = gui.window("Companions and Villa")
    gui.press(pets, "Learn")
    pick(gui, pets, "Tinkermoth")
    gui.press(pets, "Adopt")
    gui.press(pets, "Train at Villa")
    assert any("Tinkermoth · Level 2" in label for label in gui.labels(pets))
    gui.press(pets, "Close")

    gui.press(".", "Techniques")
    gear = gui.window("Academy and Gear")
    pick(gui, gear, "Glint")
    gui.press(gear, "Learn")
    picker, = gui.widgets(gear, "TCombobox")
    gui.call(picker, "current", 7)
    gui.call("event", "generate", picker, "<<ComboboxSelected>>")
    gui.press(gear, "Set skill")
    gui.press(gear, "Close")

    mission(gui, "Relight the Beacon", "Left Down Down Right Right",
            ("Beacon · Wave 1", "Beacon · Wave 2"), puzzle=True)
    gui.press(".", "Techniques")
    gear = gui.window("Academy and Gear")
    gui.press(gear, "Shop", kind="TRadiobutton")
    pick(gui, gear, "Copper Charm")
    gui.press(gear, "Buy")
    pick(gui, gear, "Blue Draught")
    gui.press(gear, "Buy")
    gui.press(gear, "Gear", kind="TRadiobutton")
    pick(gui, gear, "Copper Charm")
    gui.press(gear, "Equip")
    gui.press(gear, "Close")

    gui.press(".", "Training Ring")
    battle = gui.window("Training Ring")
    gui.press(battle, "Glint · 4 CP")
    gui.press(battle, "Blue Draught", prefix=True)
    log = gui.battle_log(battle)
    assert "glint dealt 14 damage" in log and "used Blue Draught" in log and "Soothing Trill" in log
    gui.press(battle, "Run")
    gui.press(battle, "Close")
    gui.press(".", "Gear")
    gear = gui.window("Academy and Gear")
    pick(gui, gear, "Copper Charm")
    gui.press(gear, "Unequip")
    gui.press(gear, "Shop", kind="TRadiobutton")
    pick(gui, gear, "Copper Charm")
    gui.press(gear, "Sell")
    gui.press(gear, "Close")

    rank_trial(gui, "Cinder Trial", "Vanguard")
    rank_trial(gui, "Echo Trial", "Warden")
    rank_trial(gui, "Dawn Trial", "Luminary")
    gui.press(".", "Progression")
    progress = gui.window("Character Progression")
    gui.press(progress, "Forcework", prefix=True)
    gui.press(progress, "Forcework", prefix=True)
    gui.press(progress, "Clarity", prefix=True)
    gui.press(progress, "Close")

    mission(gui, "Sluiceway Survey", "Right Right Right Right Down Down",
            ("Sluiceway · Waterwheel",))
    mission(gui, "Restore the Bell Signal", "Down Down Right Right Up Up Right Right",
            ("Bell Tower · Signal",))
    mission(gui, "Festival Relay", "Right Right Right Right Down",
            ("Festival Garden · Trial",))
    mission(gui, "Lower Walk Patrol", "Right Right Right Right Down",
            ("Lower Walk · Patrol",))
    gui.press(".", "Enter village")
    village = gui.window("Alder Reach")
    tabs, = gui.widgets(village, "TNotebook")
    gui.call(tabs, "select", 2)
    gui.call("update", "idletasks")
    gui.press(village, "Claim")
    gui.press(village, "Ticket 2")
    assert gui.disabled(village, "Claim") and gui.disabled(village, "Ticket 1")
    gui.press(village, "Close")
    gui.create(0, "Disposable Test", "New profile")
    gui.create(1, "Disposable Character", "New character")


def choose_confirmation(gui, answer):
    panel = gui.window("Profile")
    button = gui.button(panel, "Delete profile…")
    gui.call("after", 0, (button, "invoke"))
    for _ in range(30):
        for kind in ("TButton", "Button"):
            for item in gui.widgets(panel, kind):
                if str(gui.call(item, "cget", "-text")).lower() == answer:
                    gui.call("after", 0, (item, "invoke"))
                    time.sleep(.1)
                    return
        time.sleep(.05)
    raise AssertionError("Delete confirmation did not display")


def reopen(gui):
    profiles, _ = gui.widgets(".", "Listbox")
    assert "Offline Test" in gui.root.tk.splitlist(gui.call(profiles, "get", 0, "end"))
    assert any("Luminary · Level 5" in label for label in gui.labels("."))
    gui.select(profiles, "Disposable Test")
    gui.press(".", "Profile")
    choose_confirmation(gui, "no")
    assert "Disposable Test" in gui.root.tk.splitlist(gui.call(profiles, "get", 0, "end"))
    choose_confirmation(gui, "yes")
    assert gui.root.tk.splitlist(gui.call(profiles, "get", 0, "end")) == ("Offline Test",)
    assert any("Trial Scout · Luminary" in label for label in gui.labels("."))


def verify_save(save):
    with closing(sqlite3.connect(save)) as db:
        assert db.execute("SELECT name, level, rank_id FROM characters").fetchall() == [
            ("Trial Scout", 5, "luminary")
        ]
        assert db.execute("SELECT slot, skill_id FROM character_skill_slots").fetchall() == [(8, "local_glint")]
        assert db.execute("SELECT COUNT(*) FROM character_items WHERE item_id IN "
                          "('local_copper_charm', 'local_blue_draught')").fetchone() == (0,)
        assert db.execute("SELECT skill_id, skill_level FROM character_advanced_skills ORDER BY skill_id").fetchall() == [
            ("clarity", 1), ("forcework", 2)
        ]
        assert db.execute("SELECT pet_id, level, xp FROM character_pets ORDER BY pet_id").fetchall() == [
            ("local_moss_finch", 5, 56), ("local_tinkermoth", 2, 4)
        ]
        assert db.execute(
            "SELECT pet_id FROM character_active_pets JOIN character_pets USING (pet_instance_id)"
        ).fetchall() == [("local_moss_finch",)]
        assert db.execute("SELECT move_id FROM character_pet_moves").fetchall() == [("trill",)]
        assert db.execute("SELECT COUNT(*) FROM mission_progress WHERE mission_id IN "
                          "('local_beacon_aligned', 'local_beacon', 'local_sluice', 'local_tower', "
                          "'local_relay', 'local_patrol', 'local_daily_task', 'local_scratch_2')").fetchone() == (8,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def verify_trace(trace):
    traffic = trace.read_text()
    assert not re.search(r"\bAF_(?:INET6?|PACKET)\b", traffic), trace
    assert not re.search(r"(?m)^\d+\s+(?:bind|listen)\(", traffic), trace
    for line in traffic.splitlines():
        if "connect(" not in line or "sa_family=AF_UNIX" not in line:
            continue
        nscd_unavailable = (
            'sun_path="/var/run/nscd/socket"' in line or 'sun_path="/run/nscd/socket"' in line
        ) and "ENOENT" in line
        assert "/tmp/.X11-unix/X" in line or nscd_unavailable, line


def run(executable, save, traces):
    root = tk.Tk()
    root.withdraw()
    own_name = root.tk.call("tk", "appname")
    for scenario in (play, reopen):
        trace = traces / f"{scenario.__name__}.trace"
        with trace.with_suffix(".log").open("w+") as log:
            game = subprocess.Popen(
                ["strace", "-f", "-qq", "-e", "trace=%network", "-o", str(trace),
                 str(executable), "--save", str(save)],
                stdout=log, stderr=log, start_new_session=True,
            )
            name = None
            try:
                for _ in range(120):
                    interps = root.tk.splitlist(root.tk.call("winfo", "interps"))
                    name = next((item for item in interps if item != own_name), None)
                    if name or game.poll() is not None:
                        break
                    time.sleep(.05)
                assert name, "Packaged client did not start"
                desktop = Desktop(root, name)
                desktop.call("update", "idletasks")
                scenario(desktop)
                desktop.call("after", 0, "destroy .")
                assert game.wait(timeout=10) == 0
                log.seek(0)
                assert "Exception in Tkinter callback" not in log.read()
                verify_trace(trace)
            finally:
                if game.poll() is None:
                    os.killpg(game.pid, signal.SIGKILL)
                    game.wait(timeout=3)
        print(f"Packaged {scenario.__name__}: passed, zero Internet or packet socket calls.")
    verify_save(save)
    root.destroy()
    print("SQLite persistence, delete cascade, and foreign keys: passed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=lambda value: Path(value).resolve())
    parser.add_argument("--traces", type=lambda value: Path(value).resolve(), required=True)
    args = parser.parse_args()
    args.traces.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp:
        run(args.executable, Path(temp) / "offline.sqlite3", args.traces)


if __name__ == "__main__":
    main()
