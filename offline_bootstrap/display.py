"""Desktop styling and per-profile display preferences."""

from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import font, ttk

SCALES = (85, 100, 115)
ASSETS = Path(__file__).with_name("assets")
PAPER = "#f4f0e6"
PANEL = "#fffaf1"
INK = "#262638"
MUTED = "#575460"
ACCENT = "#2f625b"


@dataclass(frozen=True)
class DisplayOptions:
    fullscreen: bool = False
    scale: int = 100

    @classmethod
    def from_saved(cls, values):
        fullscreen = values.get("fullscreen")
        scale = values.get("scale")
        return cls(
            fullscreen if isinstance(fullscreen, bool) else False,
            scale if type(scale) is int and scale in SCALES else 100,
        )


class Display:
    def __init__(self, root):
        self.root = root
        self.options = DisplayOptions()
        self.fonts = {
            name: font.nametofont(name, root=root).cget("size") for name in font.names(root=root)
        }
        self.title = font.Font(root=root, name="AlderReachTitle", size=22, weight="bold")
        self.fonts[self.title.name] = self.title.cget("size")

        style = ttk.Style(root)
        style.theme_use("clam")
        root.configure(background=PAPER)
        style.configure(".", font="TkDefaultFont", foreground=INK, background=PAPER)
        style.configure("TFrame", background=PAPER)
        style.configure("TLabel", foreground=INK, background=PAPER)
        style.configure("Title.TLabel", font=self.title, foreground=INK)
        style.configure("Wallet.TLabel", foreground=MUTED)
        style.configure("TButton", padding=(9, 6), background="#e9e3d7", bordercolor="#8c8276")
        style.map("TButton", background=[("active", "#ded7c8"), ("disabled", "#e9e3d7")])
        style.configure("Primary.TButton", foreground="#ffffff", background=ACCENT)
        style.map(
            "Primary.TButton", background=[("disabled", "#e9e3d7"), ("active", "#244d48")],
            foreground=[("disabled", "#666666")],
        )
        style.configure("TLabelframe", bordercolor="#8c8276", background=PAPER)
        style.configure("TLabelframe.Label", foreground=INK, background=PAPER)
        style.configure("TNotebook.Tab", padding=(9, 5))
        root.option_add("*Listbox.background", PANEL)
        root.option_add("*Listbox.foreground", INK)
        root.option_add("*Listbox.selectBackground", ACCENT)
        root.option_add("*Listbox.selectForeground", "#ffffff")
        root.option_add("*Listbox.selectBorderWidth", 0)
        root.option_add("*Text.background", PANEL)
        root.option_add("*Text.foreground", INK)

        self.icon = tk.PhotoImage(master=root, file=str(ASSETS / "alder-reach.png"))
        root.iconphoto(True, self.icon)

    def apply(self, options):
        if options == self.options:
            return
        if options.scale != self.options.scale:
            for name, size in self.fonts.items():
                scaled = max(1, round(abs(size) * options.scale / 100))
                font.nametofont(name, root=self.root).configure(size=scaled if size >= 0 else -scaled)
        if options.fullscreen != self.options.fullscreen:
            self.root.attributes("-fullscreen", options.fullscreen)
        self.options = options


class OptionsWindow(tk.Toplevel):
    def __init__(self, parent, options, save):
        super().__init__(parent)
        self.title("Options")
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())
        self.fullscreen = tk.BooleanVar(master=self, value=options.fullscreen)
        self.scale = tk.StringVar(master=self, value=str(options.scale))
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Checkbutton(body, text="Fullscreen (F11)", variable=self.fullscreen).pack(anchor="w")
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=10)
        ttk.Label(controls, text="Text size (%)").pack(side="left", padx=(0, 8))
        ttk.Combobox(controls, state="readonly", values=SCALES, textvariable=self.scale, width=5).pack(side="left")
        ttk.Button(body, text="Close", command=self.destroy).pack(side="right")
        self.apply_button = ttk.Button(
            body, text="Apply", command=lambda: save(DisplayOptions(self.fullscreen.get(), int(self.scale.get()))),
        )
        self.apply_button.pack(side="right", padx=(0, 6))
        self.grab_set()
