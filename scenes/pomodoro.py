"""
Pomodoro Timer — CRT Arcade Terminal aesthetic.

CONTROLS:
  D-pad left / right  → cycle mode (FOCUS / SHORT / LONG)
  Crank               → set custom duration when idle (1–60 min)
  A                   → start / pause
  B                   → reset to set state
"""

import pygame, math, random
from engine.scene_manager import Scene
import config

# ── Palette ───────────────────────────────────────────────────────────────────
DARK  = config.PD_DARK      # (28, 27, 25)
CREAM = config.PD_CREAM     # (198, 189, 167)
MID   = config.PD_MID       # (95, 91, 81)
DIM   = (42, 40, 38)        # slightly lighter than dark — grid, scanlines

W, H = config.SCREEN_W, config.SCREEN_H

# ── Ring geometry ─────────────────────────────────────────────────────────────
RX,   RY   = 160, 112      # ring centre
R_OUT       = 60            # outer radius
R_IN        = 52            # inner radius (ring width = 8)
R_TICK_OUT  = R_OUT + 5     # tick mark outer end
R_TICK_IN   = R_OUT + 1     # tick mark inner end (short marks)
R_TICK_IN_L = R_IN - 2      # long tick mark (every 5 min)

# ── Mode presets ──────────────────────────────────────────────────────────────
MODES = [
    {'name': 'FOCUS',  'min': 25},
    {'name': 'SHORT',  'min':  5},
    {'name': 'LONG',   'min': 15},
]

# ── States ────────────────────────────────────────────────────────────────────
ST_SET     = 'set'
ST_RUNNING = 'running'
ST_PAUSED  = 'paused'
ST_DONE    = 'done'


# ── Arc helper (clockwise from 12 o'clock, segment method) ───────────────────
def _arc_cw(surf, color, cx, cy, r, frac, width):
    """Draw arc clockwise from 12 o'clock for frac of full circle."""
    if frac <= 0.005:
        return
    steps = max(6, int(frac * 80))
    for i in range(steps):
        a1 = -math.pi / 2 + (i / steps) * frac * math.pi * 2
        a2 = -math.pi / 2 + ((i + 1) / steps) * frac * math.pi * 2
        x1 = int(cx + math.cos(a1) * r)
        y1 = int(cy + math.sin(a1) * r)
        x2 = int(cx + math.cos(a2) * r)
        y2 = int(cy + math.sin(a2) * r)
        pygame.draw.line(surf, color, (x1, y1), (x2, y2), width)


class PomodoroScene(Scene):

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def on_enter(self):
        self._init_fonts()
        self._bake_bg()
        self._bake_scanlines()
        self._mode_idx   = 0
        self._prev_right = False
        self._prev_left  = False
        self._blink_t    = 0.0
        self._blink_on   = True
        self._done_t     = 0.0
        self._pulse_r    = 0.0      # ring pulse offset during DONE
        self._sparks     = []
        self._reset()

    def _init_fonts(self):
        self.fnt_big   = pygame.font.SysFont('Courier New', 28, bold=True)
        self.fnt_med   = pygame.font.SysFont('Courier New', 11, bold=True)
        self.fnt_small = pygame.font.SysFont('Courier New',  9, bold=False)

    def _bake_bg(self):
        """Pre-bake subtle dot-grid background."""
        self._bg = pygame.Surface((W, H))
        self._bg.fill(DARK)
        for y in range(0, H, 8):
            for x in range(0, W, 8):
                self._bg.set_at((x, y), DIM)

    def _bake_scanlines(self):
        """Pre-bake CRT scanline overlay (every 2px, very subtle)."""
        self._scanlines = pygame.Surface((W, H), pygame.SRCALPHA)
        for y in range(0, H, 2):
            pygame.draw.line(self._scanlines, (0, 0, 0, 28), (0, y), (W, y), 1)

    def _reset(self):
        mode = MODES[self._mode_idx]
        raw = mode['min']
        # Snap to nearest 5-min step (clamp 5–120)
        snapped = max(5, min(120, round(raw / 5) * 5))
        self._total_s   = snapped * 60
        self._remain_s  = float(self._total_s)
        self._crank_min = snapped
        self.state      = ST_SET
        self._done_t    = 0.0
        self._sparks    = []

    # ── Update ────────────────────────────────────────────────────────────────

    def update(self, dt):
        # Blink timer
        self._blink_t += dt
        if self._blink_t >= 0.55:
            self._blink_t = 0.0
            self._blink_on = not self._blink_on

        # Sparks
        self._sparks = [(x, y, vx, vy, l - dt)
                        for x, y, vx, vy, l in self._sparks if l > dt]

        # Back to menu
        if self.inp.menu_pressed:
            self.manager.go_to(config.SCENE_HOME, transition=True)
            return

        # B = reset
        if self.inp.b_pressed:
            self._reset()
            return

        # D-pad: mode switch (only when not running)
        r_now = self.inp.right
        l_now = self.inp.left
        if self.state in (ST_SET, ST_DONE):
            if r_now and not self._prev_right:
                self._mode_idx = (self._mode_idx + 1) % len(MODES)
                self._reset()
            if l_now and not self._prev_left:
                self._mode_idx = (self._mode_idx - 1) % len(MODES)
                self._reset()
        self._prev_right = r_now
        self._prev_left  = l_now

        # Crank: set duration in 5-min steps up to 2 hrs (when not running)
        if self.state in (ST_SET,):
            new_step = self.inp.crank_int(1, 24)   # 1–24 → ×5 = 5–120 min
            new_min  = new_step * 5
            if new_min != self._crank_min:
                self._crank_min  = new_min
                self._total_s    = new_min * 60
                self._remain_s   = float(self._total_s)

        # A: start / pause / restart from done
        if self.inp.a_pressed:
            if self.state == ST_SET:
                self.state = ST_RUNNING
            elif self.state == ST_RUNNING:
                self.state = ST_PAUSED
            elif self.state == ST_PAUSED:
                self.state = ST_RUNNING
            elif self.state == ST_DONE:
                self._reset()

        # Running: tick down
        if self.state == ST_RUNNING:
            self._remain_s -= dt
            if self._remain_s <= 0:
                self._remain_s = 0
                self._state_done()

        # Done: pulse animation
        if self.state == ST_DONE:
            self._done_t   += dt
            self._pulse_r   = math.sin(self._done_t * 8) * 4
            # Occasional sparks
            if random.random() < 0.4:
                ang = random.uniform(0, math.pi * 2)
                r   = R_OUT + random.randint(-4, 8)
                self._sparks.append((
                    RX + math.cos(ang) * r,
                    RY + math.sin(ang) * r,
                    math.cos(ang) * random.uniform(10, 30),
                    math.sin(ang) * random.uniform(10, 30),
                    random.uniform(0.3, 0.7),
                ))

        # Move sparks
        self._sparks = [(x + vx * dt, y + vy * dt, vx, vy, l)
                        for x, y, vx, vy, l in self._sparks]

    def _state_done(self):
        self.state   = ST_DONE
        self._done_t = 0.0
        self._sparks = []

    # ── Draw ──────────────────────────────────────────────────────────────────

    def draw(self):
        surf = self.display.surface

        # Background + dot grid
        surf.blit(self._bg, (0, 0))

        # Corner brackets
        self._draw_corners(surf)

        # Mode header tabs
        self._draw_tabs(surf)

        # Separator line under tabs
        pygame.draw.line(surf, MID, (0, 20), (W, 20), 1)

        # Ring
        self._draw_ring(surf)

        # Timer digits
        self._draw_digits(surf)

        # Mode label below ring
        self._draw_mode_label(surf)

        # State hints / status
        self._draw_status(surf)

        # Sparks
        for x, y, vx, vy, l in self._sparks:
            col = CREAM if l > 0.3 else MID
            pygame.draw.circle(surf, col, (int(x), int(y)), 1)

        # Scanlines on top (CRT effect)
        surf.blit(self._scanlines, (0, 0))

    # ── Sub-draw ──────────────────────────────────────────────────────────────

    def _draw_corners(self, surf):
        """Pixel-art targeting bracket corners."""
        size, thick = 10, 2
        corners = [
            (0,     0,      1,  1),   # top-left
            (W - 1, 0,     -1,  1),   # top-right
            (0,     H - 1,  1, -1),   # bottom-left
            (W - 1, H - 1, -1, -1),   # bottom-right
        ]
        for cx, cy, dx, dy in corners:
            pygame.draw.line(surf, MID,
                             (cx, cy), (cx + dx * size, cy), thick)
            pygame.draw.line(surf, MID,
                             (cx, cy), (cx, cy + dy * size), thick)

    def _draw_tabs(self, surf):
        tab_w = W // len(MODES)
        for i, mode in enumerate(MODES):
            x   = i * tab_w
            sel = (i == self._mode_idx)
            col = CREAM if sel else MID

            # Selected tab: filled block behind text
            if sel:
                pygame.draw.rect(surf, DIM, (x + 1, 1, tab_w - 2, 18))
                # Bottom highlight bar
                pygame.draw.line(surf, CREAM, (x + 1, 19), (x + tab_w - 2, 19), 2)

            # Tab label
            t = self.fnt_small.render(mode['name'], True, col)
            surf.blit(t, t.get_rect(center=(x + tab_w // 2, 10)))

            # Tab divider
            if i > 0:
                pygame.draw.line(surf, MID, (x, 1), (x, 18), 1)

    def _draw_ring(self, surf):
        frac = self._remain_s / self._total_s if self._total_s > 0 else 0
        pr   = int(self._pulse_r) if self.state == ST_DONE else 0

        # ── Track (full circle dim) ────────────────────────────────────────
        _arc_cw(surf, DIM, RX, RY, R_OUT + pr, 1.0, 8)

        # ── Tick marks around ring ─────────────────────────────────────────
        total_min = self._total_s // 60
        ticks     = min(60, max(12, total_min))
        for i in range(ticks):
            ang  = -math.pi / 2 + i * math.pi * 2 / ticks
            long = (i % (ticks // 4) == 0) if ticks >= 4 else True
            r1   = R_OUT + 3
            r2   = R_OUT + (7 if long else 5)
            x1   = int(RX + math.cos(ang) * r1)
            y1   = int(RY + math.sin(ang) * r1)
            x2   = int(RX + math.cos(ang) * r2)
            y2   = int(RY + math.sin(ang) * r2)
            pygame.draw.line(surf, MID, (x1, y1), (x2, y2), 1)

        # ── Remaining arc (CREAM) ──────────────────────────────────────────
        if self.state == ST_DONE:
            # Pulse full ring
            pulse_col = CREAM if int(self._done_t * 6) % 2 == 0 else MID
            _arc_cw(surf, pulse_col, RX, RY, R_OUT + pr, 1.0, 8)
        else:
            _arc_cw(surf, CREAM, RX, RY, R_OUT, frac, 8)

        # ── End-point indicator dot ────────────────────────────────────────
        if 0.02 < frac < 0.99 and self.state not in (ST_DONE,):
            ang = -math.pi / 2 + frac * math.pi * 2
            ex  = int(RX + math.cos(ang) * R_OUT)
            ey  = int(RY + math.sin(ang) * R_OUT)
            pygame.draw.circle(surf, DARK,  (ex, ey), 5)
            pygame.draw.circle(surf, CREAM, (ex, ey), 4)

        # ── Inner ring border (dark separator) ────────────────────────────
        pygame.draw.circle(surf, DARK, (RX, RY), R_IN, 2)

        # ── Paused: dashed inner arc ───────────────────────────────────────
        if self.state == ST_PAUSED:
            for i in range(8):
                if i % 2 == 0:
                    a1 = -math.pi / 2 + i * math.pi / 8
                    a2 = -math.pi / 2 + (i + 0.7) * math.pi / 8
                    _arc_cw(surf, MID, RX, RY, R_IN - 4, (a2 - a1) / (2 * math.pi) + 0.001, 2)

    def _draw_digits(self, surf):
        if self.state == ST_DONE:
            label = self.fnt_med.render('COMPLETE', True, CREAM)
            surf.blit(label, label.get_rect(center=(RX, RY - 6)))
            sub = self.fnt_small.render('A = restart   B = reset', True, MID)
            surf.blit(sub, sub.get_rect(center=(RX, RY + 10)))
            return

        mins = int(self._remain_s) // 60
        secs = int(self._remain_s) % 60

        # Blinking colon
        colon = ':' if (self.state != ST_RUNNING or self._blink_on) else ' '
        time_str = f'{mins:02d}{colon}{secs:02d}'

        t = self.fnt_big.render(time_str, True, CREAM)
        surf.blit(t, t.get_rect(center=(RX, RY)))

    def _draw_mode_label(self, surf):
        if self.state == ST_DONE:
            return
        mode_name = MODES[self._mode_idx]['name']

        # Decorative dashes flanking mode name
        label = f'-- {mode_name} --'
        t = self.fnt_med.render(label, True, MID)
        surf.blit(t, t.get_rect(center=(RX, 184)))

        # Custom duration indicator
        mins = self._total_s // 60
        default_mins = MODES[self._mode_idx]['min']
        if mins != default_mins:
            if mins >= 60:
                hrs  = mins // 60
                rem  = mins % 60
                dur_str = f'{hrs}H {rem:02d}M' if rem else f'{hrs} HR'
            else:
                dur_str = f'{mins} MIN'
            cust = self.fnt_small.render(f'{dur_str}  (custom)', True, MID)
            surf.blit(cust, cust.get_rect(center=(RX, 196)))

    def _draw_status(self, surf):
        if self.state == ST_DONE:
            return

        # Bottom control hints
        hints = [
            '\u2190\u2192 MODE   \u2b6e CRANK:5MIN STEPS   A START',
        ]
        if self.state == ST_RUNNING:
            hints = ['A:PAUSE   B:RESET']
        elif self.state == ST_PAUSED:
            hints = ['A:RESUME   B:RESET']

        y = H - 18
        for line in hints:
            h = self.fnt_small.render(line, True, MID)
            surf.blit(h, h.get_rect(center=(W // 2, y)))

        # State badge (top right of ring)
        badge_map = {
            ST_SET:     ('SET',    MID),
            ST_RUNNING: ('RUN',   CREAM),
            ST_PAUSED:  ('PAUSE',  MID),
        }
        badge_text, badge_col = badge_map.get(self.state, ('', MID))
        if badge_text:
            # Blink when paused
            if self.state == ST_PAUSED and not self._blink_on:
                badge_col = DIM
            b = self.fnt_small.render(badge_text, True, badge_col)
            bx = RX + R_OUT + 12
            by = RY - R_OUT + 8
            surf.blit(b, (bx, by))

        # Start hint when in SET state
        if self.state == ST_SET and self._blink_on:
            s = self.fnt_small.render('\u25b6 PRESS A TO START', True, CREAM)
            surf.blit(s, s.get_rect(center=(RX, 210)))

        # Progress bar (thin strip at very bottom)
        frac = self._remain_s / self._total_s if self._total_s > 0 else 0
        bx, bw, by = 24, W - 48, H - 6
        pygame.draw.rect(surf, DIM,  (bx, by, bw, 3))
        fw = int(bw * frac)
        if fw > 0 and self.state != ST_SET:
            pygame.draw.rect(surf, CREAM if self.state == ST_RUNNING else MID,
                             (bx, by, fw, 3))
