"""
Pointer movement compensator — desktop utility.

While enabled and the LEFT mouse button is held, downward pointer movement
is partially counteracted by moving the pointer upward.

This is a general Windows pointer utility. It does not read game state or
control a game. Behavior can vary in applications that use raw mouse input.

Hotkeys:
  F6 = Enable
  F7 = Disable
  F8 = Increase compensation level
  F9 = Decrease compensation level

Install:
  py -m pip install pynput

Run:
  py pointer_compensator.py
"""

import json
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from pynput import keyboard, mouse

CONFIG_PATH = Path(__file__).with_name("pointer_compensator_config.json")

DEFAULTS = {
    "level": 1,
    "enabled": False,
}

# Fraction of downward movement to counteract at each level.
# Level 1 = 10%, level 8 = 80%.
LEVEL_FACTORS = {
    1: 0.10,
    2: 0.20,
    3: 0.30,
    4: 0.40,
    5: 0.50,
    6: 0.60,
    7: 0.70,
    8: 0.80,
}


def load_config():
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return {
            "level": max(1, min(8, int(data.get("level", 1)))),
            "enabled": bool(data.get("enabled", False)),
        }
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return DEFAULTS.copy()


class PointerCompensator:
    def __init__(self, root):
        self.root = root
        self.config = load_config()
        self.level = tk.IntVar(value=self.config["level"])
        self.enabled = self.config["enabled"]
        self.left_down = False
        self.last_y = None
        self.controller = mouse.Controller()
        self.lock = threading.Lock()

        root.title("Pointer Compensator")
        root.geometry("340x285")
        root.resizable(False, False)

        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass

        main = ttk.Frame(root, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Уровень компенсации",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w")

        self.level_label = ttk.Label(
            main, text=str(self.level.get()),
            font=("Segoe UI", 18, "bold")
        )
        self.level_label.pack(anchor="center", pady=(4, 0))

        self.scale = ttk.Scale(
            main, from_=1, to=8, orient="horizontal",
            command=self.on_scale
        )
        self.scale.set(self.level.get())
        self.scale.pack(fill="x", pady=(8, 2))

        ticks = ttk.Frame(main)
        ticks.pack(fill="x")
        for n in range(1, 9):
            ttk.Label(ticks, text=str(n)).pack(side="left", expand=True)

        ttk.Separator(main).pack(fill="x", pady=12)

        self.status = tk.StringVar()
        ttk.Label(main, textvariable=self.status,
                  font=("Segoe UI", 10, "bold")).pack(pady=(0, 8))

        ttk.Label(
            main,
            text="Работает только при зажатой ЛКМ\n"
                 "F6 — Вкл.   F7 — Выкл.   F8 / F9 — уровень",
            foreground="#555",
            justify="center"
        ).pack()

        self.refresh_status()
        self.mouse_listener = mouse.Listener(
            on_move=self.on_move,
            on_click=self.on_click
        )
        self.mouse_listener.daemon = True
        self.mouse_listener.start()

        self.hotkey_listener = keyboard.Listener(on_press=self.on_key)
        self.hotkey_listener.daemon = True
        self.hotkey_listener.start()

        root.protocol("WM_DELETE_WINDOW", self.close)

    def on_scale(self, value):
        new_level = max(1, min(8, int(round(float(value)))))
        self.level.set(new_level)
        self.level_label.config(text=str(new_level))
        self.save()

    def set_enabled(self, value):
        self.enabled = value
        self.last_y = None
        self.refresh_status()
        self.save()

    def change_level(self, delta):
        new_level = max(1, min(8, self.level.get() + delta))
        self.level.set(new_level)
        self.scale.set(new_level)
        self.level_label.config(text=str(new_level))
        self.save()

    def refresh_status(self):
        self.status.set(
            "СОСТОЯНИЕ: ВКЛ" if self.enabled else "СОСТОЯНИЕ: ВЫКЛ"
        )

    def on_click(self, x, y, button, pressed):
        if button == mouse.Button.left:
            self.left_down = pressed
            self.last_y = y

    def on_move(self, x, y):
        # Only counteract downward movement while enabled and LMB is held.
        if not self.enabled or not self.left_down:
            self.last_y = y
            return

        if self.last_y is None:
            self.last_y = y
            return

        dy = y - self.last_y
        self.last_y = y

        if dy <= 0:
            return

        factor = LEVEL_FACTORS[self.level.get()]
        correction = int(round(dy * factor))
        if correction <= 0:
            return

        # Moving upward produces a negative Y delta on Windows.
        try:
            self.controller.move(0, -correction)
        except Exception:
            pass

    def on_key(self, key):
        actions = {
            keyboard.Key.f6: lambda: self.root.after(
                0, self.set_enabled, True
            ),
            keyboard.Key.f7: lambda: self.root.after(
                0, self.set_enabled, False
            ),
            keyboard.Key.f8: lambda: self.root.after(
                0, self.change_level, 1
            ),
            keyboard.Key.f9: lambda: self.root.after(
                0, self.change_level, -1
            ),
        }
        callback = actions.get(key)
        if callback:
            callback()

    def save(self):
        data = {
            "level": self.level.get(),
            "enabled": self.enabled,
        }
        try:
            CONFIG_PATH.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
        except OSError:
            pass

    def close(self):
        self.save()
        self.mouse_listener.stop()
        self.hotkey_listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    app = PointerCompensator(window)
    window.mainloop()
