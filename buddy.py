#!/usr/bin/env python3
"""
Claude Buddy – two desktop pets synced to Claude Code sessions.
Clawd (the crab) tracks your first open chat, the blue cube the second.
Drag to move. Right-click either to quit both.
"""
import tkinter as tk
import json, os, math, random, time, glob

STATE_DIR = "/tmp/claude_buddy_state.d"

W, H = 160, 185       # per-buddy window size
P    = 4              # 1 art pixel in screen pixels

# ── shared colours + labels ───────────────────────────────────────────────────
GLOW = {
    "idle":     "#5566dd",
    "thinking": "#9955dd",
    "working":  "#ee8822",
    "done":     "#22cc88",
    "question": "#ffaa33",
}
LABEL = {
    "idle":     "zzz",
    "thinking": "thinking...",
    "working":  "working...",
    "done":     "done!",
    "question": "your turn",
}
C_PILL = "#15151d"
C_TEXT = "#d8d8e2"

# ══ Clawd skin ════════════════════════════════════════════════════════════════
C_BODY  = "#d77656"   # Clawd orange (sampled from reference)
C_LIGHT = "#e68d6b"
C_SHADE = "#b65e41"
C_EYE   = "#141418"
C_GLINT = "#f2ede8"

# Clawd pixel art (col, row) in 26 × 17 art-pixel grid, traced from the
# Claude Code crab: body 18×13, arm nubs 4×4, four 2-wide legs
CGW, CGH = 26, 17
TORSO = set()
TORSO |= {(c, 0) for c in range(5, 21)}
TORSO |= {(c, r) for r in range(1, 13) for c in range(4, 22)}
ARM_L = {(c, r) for r in range(4, 8) for c in (0, 1, 2, 3)}
ARM_R = {(c, r) for r in range(4, 8) for c in (22, 23, 24, 25)}
CLEGS = [
    {(c, r) for c in (4, 5, 9, 10, 15, 16, 20, 21) for r in (13, 14, 15, 16)},
    {(c, r) for c in (4, 5, 15, 16) for r in (13, 14, 15)} |
    {(c, r) for c in (9, 10, 20, 21) for r in (13, 14, 15, 16)},
]
E_L = {(6,2),(7,2),(6,3),(7,3)}
E_R = {(18,2),(19,2),(18,3),(19,3)}
EYE_ARCH = {(5,3),(6,2),(7,2),(8,3),  (17,3),(18,2),(19,2),(20,3)}
C_BLINK = {(6,3),(7,3),(18,3),(19,3)}
C_BROW  = {(18,0),(19,0)}
C_SMILE = {(9,6),(16,6),(10,7),(11,7),(12,7),(13,7),(14,7),(15,7)}


def _shift(px, dc, dr):
    return {(c + dc, r + dr) for c, r in px}


def _pix(c, fx, fy, col, row, colour):
    x, y = fx + col * P, fy + row * P
    c.create_rectangle(x, y, x + P, y + P, fill=colour, outline="")


class ClawdSkin:
    SW, SH = CGW * P, CGH * P

    def draw(self, c, fx, fy, f, s):
        # arms: raised in celebration, occasional wave while idle
        arm_l, arm_r = ARM_L, ARM_R
        if s == "done":
            lift = 2 + ((f // 4) % 2)
            arm_l = _shift(ARM_L, 0, -lift)
            arm_r = _shift(ARM_R, 0, -lift)
        elif s == "idle" and (f % 260) < 28:
            arm_r = _shift(ARM_R, 0, -(1 + (f // 5) % 2))   # hi!

        legs = CLEGS[(f // 3) % 2] if s == "working" else CLEGS[0]

        # body with edge shading: light top edges, dark bottom edges
        pixset = TORSO | arm_l | arm_r | legs
        for col, row in pixset:
            if (col, row - 1) not in pixset:
                colour = C_LIGHT
            elif (col, row + 1) not in pixset:
                colour = C_SHADE
            else:
                colour = C_BODY
            _pix(c, fx, fy, col, row, colour)

        # eyes
        blink = s == "idle" and (f % 90) in (0, 1, 2)
        dx = 0
        if s == "working":
            dx = int(math.sin(f * 0.25))
        elif s == "idle":
            dx = (0, 0, 0, 1, 1, 0, 0, -1, -1, 0)[(f // 45) % 10]

        if s == "done":
            eyes = EYE_ARCH
        elif blink:
            eyes = C_BLINK
        else:
            dy_l = dy_r = -1 if s == "thinking" else 0
            if s == "question":
                dy_r = -1
            eyes = _shift(E_L, dx, dy_l) | _shift(E_R, dx, dy_r)
        for col, row in eyes:
            _pix(c, fx, fy, col, row, C_EYE)

        # eye glints
        if s != "done" and not blink:
            for col, row in ((6 + dx, 2), (18 + dx, 2)):
                if s == "thinking" or (s == "question" and col > 12):
                    row -= 1
                x, y = fx + col * P, fy + row * P
                g = max(2, P // 2)
                c.create_rectangle(x, y, x + g, y + g, fill=C_GLINT, outline="")

        if s == "question":
            for col, row in C_BROW:
                _pix(c, fx, fy, col, row, C_EYE)
        if s == "done":
            for col, row in C_SMILE:
                _pix(c, fx, fy, col, row, C_EYE)


# ══ Cube skin (the original pixel cube) ═══════════════════════════════════════
S   = 14              # cube front face in art pixels → 56 px
FW  = S * P
D   = 10              # isometric depth
Q_FRONT  = "#5577ee"
Q_FRONT2 = "#6688ff"   # top/left highlight
Q_FRONT3 = "#4462c8"   # bottom/right shading
Q_TOP    = "#8899dd"
Q_RIGHT  = "#3355cc"
Q_EDGE   = "#1a2255"
Q_FACE   = "#ddeeff"
Q_DROP   = "#aaddff"   # sweat drop
Q_HAT    = "#ff5588"   # party hat
Q_POM    = "#ffee66"   # pompom

FACES = {
    "idle": {
        "eyes":  [(2,4),(3,4),(2,5),(3,5),  (9,4),(10,4),(9,5),(10,5)],
        "mouth": [(4,8),(5,9),(6,9),(7,9),(8,9),(9,8)],
    },
    "thinking": {
        "eyes":  [(2,3),(3,3),(2,4),(3,4),  (9,3),(10,3),(9,4),(10,4)],
        "mouth": [(5,9),(6,9),(7,9),(8,9)],
    },
    "working": {
        "eyes":  [(2,4),(3,4),(2,5),(3,5),  (9,4),(10,4),(9,5),(10,5)],
        "mouth": [(5,9),(6,9),(7,9),  (5,10),(7,10),  (5,11),(6,11),(7,11)],
    },
    "done": {
        "eyes":  [(2,5),(3,4),(4,5),  (9,5),(10,4),(11,5)],   # ^_^
        "mouth": [(3,8),(4,9),(5,9),(6,9),(7,9),(8,9),(9,9),(10,8),
                  (4,10),(5,10),(6,10),(7,10),(8,10),(9,10)],
    },
    "question": {
        "eyes":  [(2,4),(3,4),(2,5),(3,5),  (9,3),(10,3),(9,4),(10,4)],
        "mouth": [(5,9),(6,10),(7,10),(8,9)],
        "brow":  [(9,2),(10,2)],
    },
}


class CubeSkin:
    SW, SH = FW + D, FW + D // 2

    def draw(self, c, fx, fy, f, s):
        ffx, ffy = fx, fy + D // 2          # front-face origin inside bbox

        # right face
        c.create_polygon(
            ffx + FW,     ffy,
            ffx + FW + D, ffy - D // 2,
            ffx + FW + D, ffy + FW - D // 2,
            ffx + FW,     ffy + FW,
            fill=Q_RIGHT, outline=Q_EDGE, width=1,
        )
        # top face
        c.create_polygon(
            ffx,          ffy,
            ffx + D,      ffy - D // 2,
            ffx + FW + D, ffy - D // 2,
            ffx + FW,     ffy,
            fill=Q_TOP, outline=Q_EDGE, width=1,
        )
        # front face: top/left highlight, bottom/right shading
        c.create_rectangle(ffx, ffy, ffx + FW, ffy + FW,
                           fill=Q_FRONT, outline=Q_EDGE, width=1)
        c.create_line(ffx + P, ffy + P, ffx + FW - P, ffy + P,
                      fill=Q_FRONT2, width=1)
        c.create_line(ffx + P, ffy + P, ffx + P, ffy + FW - P,
                      fill=Q_FRONT2, width=1)
        c.create_line(ffx + P, ffy + FW - P, ffx + FW - P, ffy + FW - P,
                      fill=Q_FRONT3, width=1)
        c.create_line(ffx + FW - P, ffy + P, ffx + FW - P, ffy + FW - P,
                      fill=Q_FRONT3, width=1)

        # face
        fdef  = FACES.get(s, FACES["idle"])
        eyes  = list(fdef["eyes"])
        blink = s == "idle" and (f % 90) in (0, 1, 2)
        if blink:
            mid_r = sum(r for _, r in eyes) // len(eyes)
            eyes  = [(col, mid_r) for col, _ in eyes]
        shift = 0
        if s == "working":                          # look around while busy
            shift = int(math.sin(f * 0.25))
        elif s == "idle":                           # eyes wander now and then
            shift = (0, 0, 0, 1, 1, 0, 0, -1, -1, 0)[(f // 45) % 10]
        eyes = [(col + shift, row) for col, row in eyes]
        for col, row in eyes:
            _pix(c, ffx, ffy, col, row, Q_FACE)

        # pupils that follow the gaze (not while blinking or ^_^)
        if not blink and s != "done":
            left  = [p for p in eyes if p[0] < 7]
            right = [p for p in eyes if p[0] >= 7]
            if left and right:
                for col, row in (
                    (max(c_ for c_, _ in left),  max(r for _, r in left)),
                    (min(c_ for c_, _ in right), max(r for _, r in right)),
                ):
                    _pix(c, ffx, ffy, col, row, Q_EDGE)

        for col, row in fdef.get("mouth", []):
            _pix(c, ffx, ffy, col, row, Q_FACE)
        for col, row in fdef.get("brow", []):
            _pix(c, ffx, ffy, col, row, Q_FACE)

        # working: a sweat drop slides down the side of the cube
        if s == "working":
            phase = f % 80
            if phase < 32:
                dy = ffy + 6 + phase // 3
                dx = ffx + FW - 7
                c.create_rectangle(dx, dy, dx + P, dy + P + 2,
                                   fill=Q_DROP, outline="")
                c.create_rectangle(dx + 1, dy - 2, dx + P - 1, dy,
                                   fill=Q_DROP, outline="")

        # done: party hat with a bouncing pompom
        if s == "done":
            hx = ffx + FW // 2 + D // 2
            hy = ffy - D // 2
            c.create_polygon(hx - 9, hy, hx + 9, hy, hx, hy - 15,
                             fill=Q_HAT, outline=Q_EDGE, width=1)
            c.create_line(hx - 6, hy - 5, hx + 6, hy - 5,
                          fill=Q_POM, width=2)
            pom = 3 + ((f // 4) % 2)
            c.create_oval(hx - pom, hy - 15 - pom, hx + pom, hy - 15 + pom,
                          fill=Q_POM, outline="")


# ══ one buddy window ══════════════════════════════════════════════════════════
class BuddyWindow:
    def __init__(self, win, skin, x, y, on_quit):
        self.win  = win
        self.skin = skin
        win.title("Claude Buddy")
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        try:
            win.wm_attributes("-transparent", True)
            win.configure(bg="systemTransparent")
            bg = "systemTransparent"
        except tk.TclError:
            win.configure(bg="#060610")
            bg = "#060610"
        win.geometry(f"{W}x{H}+{x}+{y}")

        self.canvas = tk.Canvas(win, width=W, height=H,
                                bg=bg, highlightthickness=0)
        self.canvas.pack()

        self._dx = self._dy = 0
        self.canvas.bind("<Button-1>", self._drag_start)
        self.canvas.bind("<B1-Motion>", self._drag)
        # macOS Tk reports right-click as Button-2, elsewhere it's Button-3
        self.canvas.bind("<Button-2>", lambda _: on_quit())
        self.canvas.bind("<Button-3>", lambda _: on_quit())
        self.canvas.bind("<Control-Button-1>", lambda _: on_quit())

        self.fx0 = (W - skin.SW) // 2
        self.fy0 = (H // 2 - 6) - skin.SH // 2
        self.gy  = self.fy0 + skin.SH + 5   # ground line for the shadow

        self.state = "idle"
        self.cwd   = ""
        self.frame = 0
        self.particles: list[dict] = []
        self.visible = True

    # ── show / hide this buddy's window ────────────────────────────────────────
    def set_visible(self, vis):
        if vis == self.visible:
            return
        self.visible = vis
        if vis:
            self.win.deiconify()
            self.win.attributes("-topmost", True)
        else:
            self.win.withdraw()

    # ── session state, decided by the App poller ──────────────────────────────
    def apply(self, entry):
        if entry is None:
            state, ts, cwd = "idle", time.time(), ""
        else:
            state = entry.get("state", "idle")
            ts    = entry.get("ts", 0)
            cwd   = entry.get("cwd", "")
            if state not in GLOW:
                state = "idle"
            # "done" fades back to idle; a crashed session never sends "done"
            if state == "done" and time.time() - ts > 10:
                state = "idle"
            if state in ("thinking", "working") and time.time() - ts > 1800:
                state = "idle"
        if state != self.state:
            if state == "done":
                self._spawn_particles()
            self.state = state
            self.frame = 0
        self.cwd = cwd

    # ── drag ──────────────────────────────────────────────────────────────────
    def _drag_start(self, e):
        self._dx, self._dy = e.x, e.y

    def _drag(self, e):
        x = self.win.winfo_x() + e.x - self._dx
        y = self.win.winfo_y() + e.y - self._dy
        self.win.geometry(f"+{x}+{y}")

    # ── celebration particles ─────────────────────────────────────────────────
    def _spawn_particles(self):
        cols = ["#88ffcc", "#ffff88", "#ff88cc", "#88ccff", "#ffbb44", "#ffffff"]
        self.particles = []
        for _ in range(16):
            a  = random.uniform(0, 2 * math.pi)
            sp = random.uniform(1.5, 3.5)
            self.particles.append({
                "x":   float(W // 2), "y": float(H // 2 - 6),
                "vx":  math.cos(a) * sp,
                "vy":  math.sin(a) * sp - 2.0,
                "life": random.randint(18, 38),
                "col": random.choice(cols),
                "s":   random.choice([P - 1, P]),
            })

    def _update_particles(self):
        alive = []
        for p in self.particles:
            p["x"]   += p["vx"]
            p["y"]   += p["vy"]
            p["vy"]  += 0.15
            p["life"] -= 1
            if p["life"] > 0:
                alive.append(p)
        self.particles = alive

    # ── draw one frame ────────────────────────────────────────────────────────
    def tick(self):
        self.frame += 1
        self._update_particles()
        c = self.canvas
        c.delete("all")
        f, s = self.frame, self.state

        spd = 0.10 if s in ("thinking", "working") else 0.055
        bob = int(math.sin(f * spd) * 3)
        fx, fy = self.fx0, self.fy0 + bob
        if s == "working":                  # busy shimmy
            fx += int(math.sin(f * 0.3) * 2)
        if s == "done":                     # happy hops
            fy -= int(abs(math.sin(f * 0.18)) * 6)

        self._draw_shadow(c, fx, fy)
        self.skin.draw(c, fx, fy, f, s)
        self._draw_fx(c, fx, fy, f, s)

        for p in self.particles:
            sz = p["s"]
            x, y = int(p["x"]), int(p["y"])
            c.create_rectangle(x, y, x + sz, y + sz, fill=p["col"], outline="")

        self._draw_label(c)

    # ── ground shadow ─────────────────────────────────────────────────────────
    def _draw_shadow(self, c, fx, fy):
        lift = max(0, self.fy0 - fy + 3)
        rx   = max(24, self.skin.SW // 2 - 10 - lift * 2)
        ry   = max(3, 6 - lift // 3)
        cx_  = fx + self.skin.SW // 2
        c.create_oval(cx_ - rx, self.gy - ry, cx_ + rx, self.gy + ry,
                      fill="#000000", stipple="gray50", outline="")

    # ── status pill ───────────────────────────────────────────────────────────
    def _draw_label(self, c):
        text = LABEL.get(self.state, "· · ·")
        acc  = GLOW.get(self.state, "#5566dd")
        tw   = min(len(text) * 6, W - 40)
        x0   = W // 2 - (tw + 12) // 2 - 8
        x1   = W // 2 + (tw + 12) // 2 + 8
        y0, y1 = H - 24, H - 6
        r = (y1 - y0) // 2
        c.create_oval(x0, y0, x0 + 2 * r, y1, fill=C_PILL, outline="")
        c.create_oval(x1 - 2 * r, y0, x1, y1, fill=C_PILL, outline="")
        c.create_rectangle(x0 + r, y0, x1 - r, y1, fill=C_PILL, outline="")
        dx = x0 + r + 2
        c.create_oval(dx - 3, (y0 + y1) // 2 - 3, dx + 3, (y0 + y1) // 2 + 3,
                      fill=acc, outline="")
        c.create_text(dx + 8, (y0 + y1) // 2, text=text, anchor="w",
                      fill=C_TEXT, font=("Menlo", 9, "bold"))

    # ── state effects ─────────────────────────────────────────────────────────
    def _draw_fx(self, c, fx, fy, f, s):
        sw, sh = self.skin.SW, self.skin.SH
        cx_ = fx + sw // 2
        cy_ = fy + sh // 2

        if s == "thinking":
            for i in range(3):
                phase  = (f * 3 + i * 14) % 42
                active = phase < 21
                yoff   = -int(abs(math.sin(phase * math.pi / 42)) * 8)
                col    = "#cc88ff" if active else "#442266"
                r      = P - 1 if active else P - 2
                dx     = cx_ - 14 + i * 14
                dy     = fy - 10 + yoff
                c.create_rectangle(dx - r, dy - r, dx + r, dy + r,
                                   fill=col, outline="")

        elif s == "working":
            for i in range(6):
                angle  = f * 0.18 + i * (math.pi / 3)
                ox     = cx_ + int((sw // 2 + 8) * math.cos(angle))
                oy     = cy_ + int((sh // 2 + 8) * math.sin(angle))
                bright = math.sin(angle) > -0.3
                col    = "#ffaa44" if bright else "#553300"
                r      = P - 1 if bright else P - 2
                c.create_rectangle(ox - r, oy - r, ox + r, oy + r,
                                   fill=col, outline="")

        elif s == "question":
            pulse = 0.5 + 0.5 * math.sin(f * 0.12)
            c.create_text(cx_, fy - 12, text="?",
                          fill="#ffaa33",
                          font=("Menlo", 12 + int(pulse * 5), "bold"))

        elif s == "done":
            corners = [
                (fx - 6,      fy + 10),
                (fx + sw + 6, fy + 6),
                (fx - 2,      fy + sh - 6),
                (fx + sw + 2, fy + sh - 10),
            ]
            pallete = ["#88ffcc", "#ffff88", "#ff88cc", "#88ccff"]
            for i, (sx, sy) in enumerate(corners):
                phase = (f * 2 + i * 8) % 28
                if phase < 16:
                    col = pallete[i]
                    r   = P - 2
                    c.create_rectangle(sx - r, sy - r, sx + r, sy + r,
                                       fill=col, outline="")
                    c.create_rectangle(sx - P, sy - 1, sx + P, sy + 1,
                                       fill=col, outline="")
                    c.create_rectangle(sx - 1, sy - P, sx + 1, sy + P,
                                       fill=col, outline="")


# ══ app: two buddies, sessions assigned oldest-first ══════════════════════════
class App:
    def __init__(self):
        self.root = tk.Tk()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        y  = sh - H - 80

        # Clawd bottom-right = first chat; cube to his left = second chat
        self.clawd = BuddyWindow(self.root, ClawdSkin(),
                                 sw - W - 30, y, self._quit)
        self.cube  = BuddyWindow(tk.Toplevel(self.root), CubeSkin(),
                                 sw - 2 * W - 40, y, self._quit)
        self.windows = [self.clawd, self.cube]

        # cube stays hidden until a second session shows up
        self.cube.visible = False
        self.cube.win.withdraw()

        # when the last chat closes there's nothing left to show, so the process
        # exits instead of lingering (that stray python was stuck in the dock).
        # a grace period covers the startup race where buddy.py launches a beat
        # before the first session file is written; BUDDY_PERSIST keeps it alive
        # for manually previewing the buddies with no Claude session open.
        self.empty_since = time.time()
        self.persist = bool(os.environ.get("BUDDY_PERSIST"))

        self._tick()
        self._poll()
        self.root.mainloop()

    def _quit(self):
        self.root.quit()

    # oldest session first, so a buddy keeps its chat for the chat's lifetime
    def _sessions(self):
        entries = []
        now = time.time()
        for path in glob.glob(os.path.join(STATE_DIR, "*.json")):
            try:
                st = os.stat(path)
                if now - st.st_mtime > 43200:
                    os.remove(path)
                    continue
                with open(path) as fp:
                    data = json.load(fp)
                birth = getattr(st, "st_birthtime", st.st_mtime)
                entries.append((birth, data))
            except Exception:
                pass
        entries.sort(key=lambda t: t[0])
        return [d for _, d in entries]

    def _poll(self):
        try:
            sessions = self._sessions()
        except Exception:
            sessions = []
        n = len(sessions)
        for i, w in enumerate(self.windows):
            # each buddy is shown only while it has a live session; when the
            # last chat ends (SessionEnd removes its file) Clawd hides too
            w.set_visible(i < n)
            w.apply(sessions[i] if i < n else None)

        # exit once every chat has closed, so no orphaned python lingers in the
        # dock; ensure_buddy.sh relaunches us on the next SessionStart
        if n:
            self.empty_since = None
        elif not self.persist:
            if self.empty_since is None:
                self.empty_since = time.time()
            elif time.time() - self.empty_since > 5:
                self._quit()
                return

        self.root.after(300, self._poll)

    def _tick(self):
        for w in self.windows:
            if w.visible:
                w.tick()
        self.root.after(50, self._tick)


if __name__ == "__main__":
    App()
