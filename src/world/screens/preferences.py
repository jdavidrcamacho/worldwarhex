"""Per-window visual settings. No changes to saves or player colours."""

import tkinter as tk
from tkinter import ttk

from ..maps.display import Display
from .theme import BACKGROUND, INK, PANEL, action_button


def settings(widget):
    root = widget.winfo_toplevel()
    if not hasattr(root, "display_options"):
        root.display_options = Display()
    return root.display_options


def apply_theme(widget):
    root = widget.winfo_toplevel()
    opts = settings(root)
    style = ttk.Style(root)
    bg, panel, ink = (
        ("#142b31", "#203e43", "#edf3e6") if opts.dark else (BACKGROUND, PANEL, INK)
    )
    style.configure(".", background=panel, foreground=ink)
    style.configure("Treeview", fieldbackground=panel, background=panel, foreground=ink)
    style.configure("TCombobox", foreground=INK)
    style.configure("TNotebook.Tab", foreground=ink, background=panel, padding=(7, 5))
    style.map("TNotebook.Tab", background=[("selected", bg)])
    style.configure("Treeview.Heading", foreground=ink, background=bg)
    style.configure("TCheckbutton", background=panel, foreground=ink)
    style.configure("TEntry", foreground=INK, fieldbackground=PANEL)
    style.configure(
        "Action.TButton", font=("TkDefaultFont", round(10 * opts.scale / 100), "bold")
    )

    def visit(w):
        if isinstance(
            w,
            (
                tk.Tk,
                tk.Frame,
                tk.Label,
                tk.Canvas,
                tk.Scale,
                tk.Toplevel,
                tk.Text,
                tk.LabelFrame,
            ),
        ):
            if w["bg"] in (BACKGROUND, "#142b31"):
                w.configure(bg=bg)
            elif w["bg"] in (PANEL, "#203e43"):
                w.configure(bg=panel)
            if "fg" in w.keys() and w["fg"] in (INK, "#edf3e6"):
                w.configure(fg=ink)
        for child in w.winfo_children():
            visit(child)

    visit(root)


def preferences(parent, changed):
    opts = settings(parent)
    win = tk.Toplevel(parent)
    win.title("Display settings")
    win.transient(parent.winfo_toplevel())
    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)
    values = {}
    for i, (key, title) in enumerate(
        [
            ("dark", "Dark interface"),
            ("accessible", "Colour-blind palette"),
            ("animations", "Battle animations"),
            ("demo", "Live menu map"),
            ("grid", "Hex grid"),
            ("names", "City names"),
            ("health", "Health bars"),
        ]
    ):
        values[key] = tk.BooleanVar(win, getattr(opts, key))
        ttk.Checkbutton(body, text=title, variable=values[key]).grid(
            row=i // 2, column=i % 2, sticky="w", padx=6, pady=5
        )
    for i, (key, title, choices) in enumerate(
        [
            ("speed", "Playback speed", (1, 2, 4)),
            ("scale", "Control size (%)", (90, 100, 110)),
            ("tint", "Territory tint (%)", (0, 20, 38, 55, 75)),
        ],
        4,
    ):
        values[key] = tk.IntVar(win, getattr(opts, key))
        ttk.Label(body, text=title).grid(row=i, column=0, sticky="w", padx=6)
        ttk.Combobox(
            body, values=choices, textvariable=values[key], state="readonly", width=10
        ).grid(row=i, column=1, pady=4)

    def apply():
        for key, value in values.items():
            setattr(opts, key, value.get())
        win.destroy()
        apply_theme(parent)
        changed()

    action_button(body, text="Apply", primary=True, command=apply).grid(
        row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0)
    )
    win.bind("<Escape>", lambda _: win.destroy())
    win.grab_set()


def tip(widget, message):
    bubble = None

    def hide(_):
        nonlocal bubble
        if bubble:
            bubble.destroy()
        bubble = None

    def show(event):
        nonlocal bubble
        hide(event)
        bubble = tk.Toplevel(widget)
        bubble.overrideredirect(True)
        tk.Label(bubble, text=message, bg="#173438", fg="white", padx=9, pady=5).pack()
        bubble.update_idletasks()
        x = min(event.x_root, widget.winfo_screenwidth() - bubble.winfo_reqwidth() - 10)
        bubble.geometry(f"+{max(0, x)}+{max(0, event.y_root - 40)}")

    widget.bind("<Enter>", show, add="+")
    for event in ("<Leave>", "<ButtonPress>", "<Unmap>"):
        widget.bind(event, hide, add="+")
