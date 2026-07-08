#!/usr/bin/env python3
"""
Gengar Desktop Shimeji — synced with Claude Code.
Drag to throw. Right-click to quit.
"""
import tkinter as tk
from PIL import Image, ImageTk, ImageOps
import json, os, random

BASE       = os.path.dirname(os.path.abspath(__file__))
SPRITE_DIR = os.path.join(BASE, "0094 - Gengar Shimeji", "img", "Gengar")
STATE_FILE = "/tmp/claude_buddy_state.json"
CHROMA     = "#010101"   # color-key: made transparent by the window manager

# ── Animations ────────────────────────────────────────────────────────────────
# (sprite_file, ticks, vx_per_tick)   vx < 0 = leftward; mirror for right.
ANIMS = {
    "stand":      [("shime1.png",100,0), ("shime1a.png",6,0)],
    "walk":       [("shime2.png",6,-2),  ("shime2b.png",6,-2),
                   ("shime2.png",6,-2),  ("shime2c.png",6,-2),
                   ("shime2a.png",6,-2), ("shime2b.png",6,-2)],
    "run":        [("shime3.png",3,-4),  ("shime3b.png",3,-4),
                   ("shime3.png",3,-4),  ("shime3c.png",3,-4),
                   ("shime3a.png",3,-4), ("shime3b.png",3,-4)],
    "fall":       [("shime4.png",1,0)],
    "bounce":     [("shime18.png",4,0),  ("shime19.png",4,0)],
    "sit":        [("shime11.png",70,0), ("shime11a.png",6,0),
                   ("shime11.png",20,0), ("shime11b.png",3,0),
                   ("shime11.png",30,0)],
    "sit_dangle": [("shime31.png",5,0),  ("shime32.png",15,0),
                   ("shime32a.png",5,0), ("shime33.png",15,0),
                   ("shime31a.png",5,0), ("shime32.png",15,0),
                   ("shime32a.png",5,0), ("shime33.png",15,0)],
    "look_up":    [("shime26.png",250,0), ("shime26a.png",5,0)],
    "wait":       [("shime47.png",200,0), ("shime47a.png",6,0),
                   ("shime47.png",100,0), ("shime47b.png",100,0),
                   ("shime47a.png",6,0)],
    "dance":      [("dance1.png",3,0),  ("dance1b.png",3,0),
                   ("dance1c.png",3,0), ("dance1d.png",3,0),
                   ("dance2.png",3,0),  ("dance2b.png",3,0),
                   ("dance3.png",3,0),  ("dance3b.png",3,0),
                   ("dance3c.png",3,0), ("dance3d.png",3,0),
                   ("dance3.png",3,0),  ("dance3b.png",3,0),
                   ("dance2.png",3,0),  ("dance2b.png",3,0)],
    "disappear":  [("shime15.png",6,0),  ("shime16.png",6,0),
                   ("shime17.png",6,0),  ("shime26.png",20,0),
                   ("shime26a.png",5,0), ("shime26.png",20,0),
                   ("shime27.png",6,0),  ("shime28.png",6,0),
                   ("shime29.png",6,0),  ("shime1.png",20,0)],
    "ghosty_ball":[("shime42.png",4,0), ("shime42a.png",4,0),
                   ("shime43.png",4,0),  ("shime44.png",4,0),
                   ("shime45.png",4,0),  ("shime45a.png",4,0),
                   ("shime46.png",4,0),  ("shime46a.png",4,0),
                   ("shime45.png",4,0),  ("shime45a.png",4,0),
                   ("shime46.png",4,0),  ("shime46a.png",4,0),
                   ("shime44.png",4,0),  ("shime43.png",4,0),
                   ("shime42a.png",4,0), ("shime42.png",4,0)],
    "dragged":    [("shimeX.png",1,0)],
    "wall_grab":  [("shime12.png",100,0), ("shime12a.png",6,0)],
    "wall_climb": [("shime12.png",6,0), ("shime13.png",6,0),
                   ("shime12.png",6,0), ("shime14.png",6,0)],
}


class Gengar:
    GRAVITY   = 2.0
    DRAG_AIR  = 0.95

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Gengar")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        self.sw = self.root.winfo_screenwidth()
        self.sh = self.root.winfo_screenheight()
        self.floor_y = float(self.sh - 80)

        self.root.configure(bg="#1a1a2e")
        self.canvas = tk.Canvas(self.root, width=128, height=128,
                                bg="#1a1a2e", highlightthickness=0)
        self.canvas.pack()

        self.canvas.bind("<Button-1>",        self._press)
        self.canvas.bind("<B1-Motion>",       self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        # macOS Tk reports right-click as Button-2, elsewhere it's Button-3
        self.canvas.bind("<Button-2>",        lambda _: self.root.quit())
        self.canvas.bind("<Button-3>",        lambda _: self.root.quit())
        self.canvas.bind("<Control-Button-1>", lambda _: self.root.quit())

        # Physics
        self.x = float(self.sw // 2)
        self.y = self.floor_y
        self.vx = 0.0
        self.vy = 0.0
        self.on_floor = True
        self.on_wall  = None    # "left" | "right" | None
        self.facing_right = False

        # Drag
        self._dragging    = False
        self._drag_off_x  = 0
        self._drag_off_y  = 0
        self._drag_prev_x = 0.0
        self._drag_prev_y = 0.0
        self._throw_vx    = 0.0
        self._throw_vy    = 0.0

        # Animation
        self.anim       = "stand"
        self.frame_idx  = 0
        self.frame_tick = 0
        self.loop       = True
        self.anim_done  = False

        # Behavior
        self.behavior     = "idle"
        self.target_x     = None
        self.idle_wait    = random.randint(60, 200)

        # Claude state
        self.claude       = "idle"
        self.done_ticks   = 0

        # Load sprites
        self._imgs = {}
        self._load_all()
        self._img_ref = None

        self._place()
        self.root.after(200, self.root.lift)   # ensure it surfaces on macOS
        self._tick()
        self._poll()
        self.root.mainloop()

    # ── Sprites ───────────────────────────────────────────────────────────────

    def _load_all(self):
        needed = {f for frames in ANIMS.values() for (f, _, _) in frames}
        for name in needed:
            path = os.path.join(SPRITE_DIR, name)
            if os.path.exists(path):
                img = Image.open(path).convert("RGBA")
                self._imgs[name] = (
                    ImageTk.PhotoImage(img),
                    ImageTk.PhotoImage(ImageOps.mirror(img)),
                )

    def _img(self, name):
        pair = self._imgs.get(name)
        if not pair:
            return None
        return pair[1] if self.facing_right else pair[0]

    # ── Window ────────────────────────────────────────────────────────────────

    def _place(self):
        # Anchor at (64,128): center-bottom of 128×128 sprite
        self.root.geometry(f"128x128+{int(self.x-64)}+{int(self.y-128)}")

    # ── Animation ─────────────────────────────────────────────────────────────

    def _play(self, name, loop=True):
        if self.anim == name:
            return
        self.anim      = name
        self.frame_idx = 0
        self.frame_tick= 0
        self.loop      = loop
        self.anim_done = False

    def _advance(self):
        frames = ANIMS.get(self.anim, ANIMS["stand"])
        sprite, duration, vx = frames[self.frame_idx]
        self.frame_tick += 1
        if self.frame_tick >= duration:
            self.frame_tick = 0
            self.frame_idx += 1
            if self.frame_idx >= len(frames):
                if self.loop:
                    self.frame_idx = 0
                else:
                    self.frame_idx = len(frames) - 1
                    self.anim_done = True
        return sprite, vx

    # ── Claude state ──────────────────────────────────────────────────────────

    def _poll(self):
        try:
            if os.path.exists(STATE_FILE):
                s = json.loads(open(STATE_FILE).read()).get("state", "idle")
                if s != self.claude:
                    self.claude    = s
                    self.done_ticks= 0
                    self._react()
        except Exception:
            pass

        if self.claude == "done":
            self.done_ticks += 1
            if self.done_ticks > 110:  # ~33 s at 3 polls/s
                self.claude   = "idle"
                self.behavior = "idle"
                self.idle_wait = 60

        self.root.after(300, self._poll)

    def _react(self):
        s = self.claude
        if s == "thinking":
            self._play("look_up", loop=True)
            self.behavior = "claude"
        elif s == "working":
            self.behavior = "claude_run"
            self.target_x = None
        elif s == "done":
            self._play("dance", loop=True)
            self.behavior = "claude"
        elif s == "error":
            self._play("sit", loop=True)
            self.behavior = "claude"
        else:
            self.behavior = "idle"

    # ── Behavior ──────────────────────────────────────────────────────────────

    def _update_behavior(self):
        if self._dragging or not self.on_floor:
            return

        # Claude overrides
        if self.behavior == "claude":
            return

        if self.behavior == "claude_run":
            if self.target_x is None or abs(self.x - self.target_x) < 10:
                self.target_x = float(random.randint(80, self.sw - 80))
            self.facing_right = self.target_x > self.x
            self._play("run", loop=True)
            return

        # Autonomous behaviour
        if self.behavior in ("walk", "run") and self.target_x is not None:
            self.facing_right = self.target_x > self.x
            if abs(self.x - self.target_x) < 5:
                self.behavior  = "idle"
                self.idle_wait = random.randint(40, 150)
            return

        if self.anim_done:
            self.behavior  = "idle"
            self.idle_wait = random.randint(40, 120)

        self.idle_wait -= 1
        if self.idle_wait <= 0:
            self._pick()

    def _pick(self):
        r = random.random()
        if r < 0.22:
            self.behavior  = "stand"
            self._play("stand", loop=True)
            self.idle_wait = random.randint(100, 300)
        elif r < 0.42:
            self.behavior = "walk"
            self.target_x = float(random.randint(80, self.sw - 80))
            self.facing_right = self.target_x > self.x
            self._play("walk", loop=True)
        elif r < 0.57:
            self.behavior = "run"
            self.target_x = float(random.randint(80, self.sw - 80))
            self.facing_right = self.target_x > self.x
            self._play("run", loop=True)
        elif r < 0.70:
            self.behavior  = "sit"
            self._play("sit", loop=True)
            self.idle_wait = random.randint(150, 400)
        elif r < 0.78:
            self.behavior  = "sit_dangle"
            self._play("sit_dangle", loop=True)
            self.idle_wait = random.randint(150, 300)
        elif r < 0.86:
            self.behavior  = "one_shot"
            self._play("disappear", loop=False)
        elif r < 0.93:
            self.behavior  = "one_shot"
            self._play("ghosty_ball", loop=False)
        else:
            self.behavior  = "one_shot"
            self._play("dance", loop=False)
            self.idle_wait = 220

    # ── Physics ───────────────────────────────────────────────────────────────

    def _physics(self, anim_vx):
        if self._dragging:
            return

        # Horizontal movement on floor
        if self.on_floor and self.behavior in ("walk", "run", "claude_run"):
            self.x += anim_vx if not self.facing_right else -anim_vx

        # Wall climb vertical movement
        if self.on_wall and self.anim == "wall_climb":
            self.y -= 2

        # Gravity in air
        if not self.on_floor and not self.on_wall:
            self.vy = min(self.vy + self.GRAVITY, 30)
            self.vx *= self.DRAG_AIR
            self.x  += self.vx
            self.y  += self.vy

        # Reset surface flags
        prev_on_floor = self.on_floor
        self.on_floor = False
        self.on_wall  = None

        # Floor
        if self.y >= self.floor_y:
            hard_land = not prev_on_floor and abs(self.vy) > 4
            self.y    = self.floor_y
            self.vy   = 0.0
            self.vx   = 0.0
            self.on_floor = True
            if hard_land:
                self._play("bounce", loop=False)
                self.behavior  = "idle"
                self.idle_wait = random.randint(30, 80)
            elif self.anim == "fall":
                self._play("stand", loop=True)
                self.behavior  = "idle"
                self.idle_wait = random.randint(60, 150)

        # Left wall
        if self.x < 64:
            self.x = 64.0
            if not self.on_floor:
                self.on_wall = "left"
                self.facing_right = True
                if self.anim in ("fall", "run", "walk"):
                    self._play("wall_grab", loop=True)
            else:
                self.facing_right = True
                if self.target_x is not None and self.target_x < 120:
                    self.target_x = float(random.randint(200, self.sw - 80))

        # Right wall
        elif self.x > self.sw - 64:
            self.x = float(self.sw - 64)
            if not self.on_floor:
                self.on_wall = "right"
                self.facing_right = False
                if self.anim in ("fall", "run", "walk"):
                    self._play("wall_grab", loop=True)
            else:
                self.facing_right = False
                if self.target_x is not None and self.target_x > self.sw - 120:
                    self.target_x = float(random.randint(80, self.sw - 200))

        # Ceiling
        if self.y < 25:
            self.y  = 25.0
            self.vy = abs(self.vy) * 0.3

        self._place()

    # ── Mouse ─────────────────────────────────────────────────────────────────

    def _press(self, e):
        self._dragging    = True
        self._drag_off_x  = e.x - 64
        self._drag_off_y  = e.y - 64
        self._drag_prev_x = float(e.x_root)
        self._drag_prev_y = float(e.y_root)
        self._throw_vx    = 0.0
        self._throw_vy    = 0.0
        self._play("dragged", loop=True)
        self.on_floor     = False
        self.on_wall      = None
        self.vy           = 0.0

    def _drag(self, e):
        if not self._dragging:
            return
        self._throw_vx    = e.x_root - self._drag_prev_x
        self._throw_vy    = e.y_root - self._drag_prev_y
        self._drag_prev_x = float(e.x_root)
        self._drag_prev_y = float(e.y_root)
        self.x = float(e.x_root - self._drag_off_x)
        self.y = float(e.y_root - self._drag_off_y + 64)
        self._place()

    def _release(self, e):
        if not self._dragging:
            return
        self._dragging = False
        self.vx = self._throw_vx * 1.5
        self.vy = self._throw_vy * 1.5
        self._play("fall", loop=True)

    # ── Main loop ─────────────────────────────────────────────────────────────

    def _tick(self):
        self._update_behavior()
        sprite, anim_vx = self._advance()
        self._physics(anim_vx)

        self.canvas.delete("all")
        img = self._img(sprite)
        if img:
            self.canvas.create_image(64, 64, image=img, anchor="center")
        self._img_ref = img   # prevent GC

        self.root.after(25, self._tick)   # 40 fps (matches Shimeji-ee)


if __name__ == "__main__":
    if not os.path.isdir(SPRITE_DIR):
        raise SystemExit(
            f"Sprite folder not found: {SPRITE_DIR}\n"
            "Put the '0094 - Gengar Shimeji' folder next to this script, "
            "or use buddy.py (no sprites needed)."
        )
    Gengar()
