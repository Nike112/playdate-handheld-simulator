"""
RootBear — Precision root beer pouring game.

CONTROLS:
  Mouse scroll UP   → crank forward → pour (beer + froth)
  Mouse scroll DOWN → reverse crank → stops pour immediately
  B / ESC           → back to menu

PHYSICS (exact spec):
  - Crank forward = pour active; crank speed ramps slow→medium→fast
  - Froth always sits directly on top of beer (total = liquid + foam)
  - When crank stops → SETTLING phase (1–2 s, no further input)
  - Froth decays during settling; final score evaluated after
  - Overflow (total > 1.0) = instant -$1 and next glass
  - Score < $0 = game over

BEAR STATES:
  Idle              → neutral / blink loop
  Pouring           → nervous1 (beer at 70% of target), nervous2 (90%+)
  Settling / result → perfect / good / disappointed / rage (locked until next glass)
"""

import pygame
import os
import random
import numpy as np

from engine.scene_manager import Scene
import config

# ── Sprite base ────────────────────────────────────────────────────────────────
SPRITE_BASE = os.path.normpath(
    os.path.join(os.path.dirname(__file__), '..', '..', 'Complete game sprites')
)

# ── Crank input ────────────────────────────────────────────────────────────────
CRANK_THRESHOLD = 2.0    # min degrees/frame to register as forward crank

# ── Flow rate control (normalised glass-height per second) ─────────────────────
FLOW_MAX   = 0.85        # maximum pour speed
FLOW_ACCEL = 0.012       # flow gained per degree of forward crank
FLOW_BRAKE = 0.022       # flow lost per degree of reverse crank (faster stop)

# ── Foam ───────────────────────────────────────────────────────────────────────
FOAM_FACTOR_MIN = 0.40
FOAM_FACTOR_MAX = 0.70

OVERFLOW_THRESH = 1.0

# ── Settling window ────────────────────────────────────────────────────────────
SETTLE_MIN = 1.0
SETTLE_MAX = 2.0

# ── Scoring (error vs target after settling) ───────────────────────────────────
SCORE_TIERS = [
    (0.03, 'perfect'),
    (0.07, 'great'),
    (0.13, 'good'),
    (0.22, 'bad'),
]
TIP = {'perfect': 5, 'great': 3, 'good': 1, 'bad': 0, 'fail': 0, 'overflow': -1}
LABEL = {
    'perfect':  'PERFECT!   +$5',
    'great':    'GREAT!   +$3',
    'good':     'GOOD!   +$1',
    'bad':      'BAD POUR   $0',
    'fail':     'MISSED   $0',
    'overflow': 'OVERFLOW!   -$1',
}

# ── Froth dissipation (always active, even while pouring) ─────────────────────
DISSIPATE_POUR    = 0.28   # per second, proportional to foam — active during pour
DISSIPATE_SETTLE  = 0.30   # base for settling formula (0.30 + 0.70*foam)*dt

GAME_DURATION = 60.0

# ── Glass inner fill bounds (pixel-accurate from sprite analysis) ──────────────
# (left_x, right_x, top_y, bottom_y)
GLASS_BOUNDS = [
    (206, 253, 125, 203),   # Glass1 — short pint glass
    (204, 262, 105, 201),   # Glass2 — tall pitcher
]

# Tap nozzle y position (pour stream starts here)
TAP_Y = 72

# ── Colours ────────────────────────────────────────────────────────────────────
DARK       = config.PD_DARK
CREAM      = config.PD_CREAM
MID        = config.PD_MID
BEER_DARK  = (28,  20,  12)
BEER_LIGHT = (130, 116,  92)
FROTH_COL  = (235, 230, 215)

# ── States ─────────────────────────────────────────────────────────────────────
ST_IDLE     = 'idle'
ST_POURING  = 'pouring'
ST_SETTLING = 'settling'
ST_RESULT   = 'result'
ST_OVERFLOW = 'overflow'
ST_GAMEOVER = 'gameover'


# ── Helpers ────────────────────────────────────────────────────────────────────

def _load(rel):
    return pygame.image.load(os.path.join(SPRITE_BASE, rel)).convert_alpha()


def _make_dither(w, h):
    """Pre-bake a 320×240 checkerboard dither surface (numpy, fast)."""
    surf = pygame.Surface((w, h))
    arr  = pygame.surfarray.pixels3d(surf)
    xs   = np.arange(w, dtype=np.int32)
    ys   = np.arange(h, dtype=np.int32)
    XX, YY = np.meshgrid(xs, ys, indexing='ij')
    mask   = ((XX + YY) % 2 == 0)
    arr[mask]  = BEER_DARK
    arr[~mask] = BEER_LIGHT
    del arr
    return surf


class RootBearScene(Scene):

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    def on_enter(self):
        self._load_assets()
        self._init_fonts()
        self._reset_game()

    # ── Assets ─────────────────────────────────────────────────────────────────

    def _load_assets(self):
        self.spr_bg    = _load('Background.png')
        self.spr_table = _load('Table.png')
        self.spr_arm   = _load('arm.png')

        self.spr_glass = [
            _load(os.path.join('glasses', 'Glass1.png')),
            _load(os.path.join('glasses', 'Glass2.png')),
        ]
        # Front overlays for 3-layer glass rendering (transparent interiors)
        # back glass → fill → front overlay
        self.spr_glass_front = [
            _load(os.path.join('glasses', 'GlassFront1.png')),
            _load(os.path.join('glasses', 'GlassFront2.png')),
        ]
        self.spr_oflow = [
            _load(os.path.join('glasses', 'Overflow1.png')),
            _load(os.path.join('glasses', 'Overflow2.png')),
        ]

        bd = 'bear states'
        self.spr_bear = {
            'neutral':      _load(os.path.join(bd, 'Bear_Neutral.png')),
            'blink':        _load(os.path.join(bd, 'Bear_Blink.png')),
            'good':         _load(os.path.join(bd, 'Bear_Good.png')),
            'nervous1':     _load(os.path.join(bd, 'Bear_Nervous1.png')),
            'nervous2':     _load(os.path.join(bd, 'Bear_Nervous2.png')),
            'perfect':      _load(os.path.join(bd, 'Bear_Perfect.png')),
            'rage':         _load(os.path.join(bd, 'Bear_Rage.png')),
            'disappointed': _load(os.path.join(bd, 'Bear_Dissapointed.png')),
        }

        cd = 'crank animation'
        self.spr_crank = [
            _load(os.path.join(cd, f'l5_sprite_{i}.png'))
            for i in range(1, 9)
        ]

        # Pre-bake dither + froth noise
        self._dither = _make_dither(config.SCREEN_W, config.SCREEN_H)
        self._fnoise = [random.choice((-1, 0, 0, 1)) for _ in range(300)]

    def _init_fonts(self):
        def f(sz, bold=True):
            return pygame.font.SysFont('Helvetica', sz, bold=bold)
        self.fnt = {
            'score':  f(10),
            'timer':  f(10),
            'result': f(12),
            'over':   f(15),
            'hint':   f(9, bold=False),
        }

    # ── Game-level reset ───────────────────────────────────────────────────────

    def _reset_game(self):
        self.score = 0
        self.timer = GAME_DURATION
        self._new_glass()

    # ── Per-glass reset ────────────────────────────────────────────────────────

    def _new_glass(self):
        self.glass_type = random.randint(0, 1)
        gl, gr, gt, gb  = GLASS_BOUNDS[self.glass_type]
        self.g_left, self.g_right = gl, gr
        self.g_top,  self.g_bottom = gt, gb
        self.g_h = gb - gt
        self.g_w = gr - gl

        self.target   = random.uniform(0.25, 0.75)
        self.marker_y = gb - int(self.target * self.g_h)

        # Physics state (normalised 0–1)
        self.liquid   = 0.0   # permanent beer
        self.foam     = 0.0   # temporary froth on top of beer

        # Persistent flow rate — survives crank-idle frames
        self.flow_rate  = 0.0

        # Crank animation
        self.crank_frame = 0
        self.crank_accum = 0.0

        # Per-glass foam factor (slow→less foam, fast→more)
        self.foam_fac = random.uniform(FOAM_FACTOR_MIN, FOAM_FACTOR_MAX)

        # Settling
        self.settle_dur  = random.uniform(SETTLE_MIN, SETTLE_MAX)
        self.settle_t    = 0.0
        self.pour_idle_t = 0.0   # seconds flow_rate has been ~0 with no crank

        # Result display
        self.result_label = ''
        self.result_t     = 0.0

        # Overflow flash effect (0 = off, >0 = fading in/out)
        self.flash_t      = 0.0   # current flash timer
        self.flash_dur    = 0.50  # total flash duration (s)

        # Bear
        self.bear      = 'neutral'
        self.blink_t   = random.uniform(2.0, 4.0)
        self.bear_lock = False   # True = result state, don't override

        self.state = ST_IDLE

    # ── Physics helpers ────────────────────────────────────────────────────────

    def _total(self):
        return self.liquid + self.foam

    def _evaluate(self):
        error = abs(self._total() - self.target)
        for thresh, label in SCORE_TIERS:
            if error <= thresh:
                return label
        return 'fail'

    def _apply(self, result):
        self.score       += TIP[result]
        self.result_label = LABEL[result]
        self.result_t     = 1.8

        if result in ('perfect', 'great'):
            self.bear = 'perfect'
        elif result == 'good':
            self.bear = 'good'
        elif result == 'overflow':
            self.bear = 'rage'
        else:
            self.bear = 'disappointed'
        self.bear_lock = True

        if self.score < 0:
            self.state = ST_GAMEOVER
            self.bear  = 'disappointed'
            return
        self.state = ST_RESULT

    # ── Update ─────────────────────────────────────────────────────────────────

    def update(self, dt):
        # Always tick global timer
        if self.state not in (ST_GAMEOVER,):
            self.timer -= dt
            if self.timer <= 0.0:
                self.timer = 0.0
                self.state = ST_GAMEOVER
                self.bear  = 'disappointed'
                return

        if self.inp.b_pressed or self.inp.menu_pressed:
            if self.state != ST_GAMEOVER:
                self.manager.go_to(config.SCENE_HOME, transition=True)
                return

        # Tick flash
        if self.flash_t > 0:
            self.flash_t = max(0.0, self.flash_t - dt)

        # ── Universal foam dissipation — runs every frame in every state ───
        # Inversely proportional to flow_rate: fast pour = foam persists (turbulence
        # keeps generating bubbles); slow/no flow = foam collapses quickly.
        # Quadratic term: thick heads fall much faster than thin layers.
        if self.state != ST_GAMEOVER:
            flow_factor = 1.0 - (self.flow_rate / FLOW_MAX)   # 1.0 = no flow, 0.0 = max flow
            noise = 1.0 + random.uniform(-0.30, 0.45)          # asymmetric burst noise
            decay_rate = (1.00 + 3.00 * self.foam ** 2) * (0.20 + 0.80 * flow_factor) * noise
            self.foam = max(0.0, self.foam - decay_rate * self.foam * dt)

        dispatch = {
            ST_IDLE:     self._upd_idle,
            ST_POURING:  self._upd_pouring,
            ST_SETTLING: self._upd_settling,
            ST_RESULT:   self._upd_result,
            ST_OVERFLOW: self._upd_overflow,
            ST_GAMEOVER: self._upd_gameover,
        }
        dispatch[self.state](dt)

    # ── State handlers ─────────────────────────────────────────────────────────

    def _upd_idle(self, dt):
        self._tick_blink(dt)
        if self.inp.crank_delta >= CRANK_THRESHOLD:
            self.state     = ST_POURING
            self.flow_rate = 0.0

    def _upd_pouring(self, dt):
        cd = self.inp.crank_delta

        # ── Update persistent flow rate ────────────────────────────────────
        if cd > CRANK_THRESHOLD:
            # Forward crank: increase flow, reset idle timer
            self.flow_rate   = min(FLOW_MAX, self.flow_rate + cd * FLOW_ACCEL)
            self.pour_idle_t = 0.0
        elif cd < -CRANK_THRESHOLD:
            # Reverse crank: decrease flow, reset idle timer
            self.flow_rate   = max(0.0, self.flow_rate + cd * FLOW_BRAKE)
            self.pour_idle_t = 0.0
        # |cd| below threshold: crank held still → flow_rate unchanged

        # ── Crank animation (only when actively turning forward) ───────────
        if cd > 0:
            self.crank_accum += cd
            while self.crank_accum >= 45:
                self.crank_frame  = (self.crank_frame + 1) % 8
                self.crank_accum -= 45

        # ── Pour physics ───────────────────────────────────────────────────
        if self.flow_rate > 0.005:
            self.pour_idle_t = 0.0   # actively flowing — not idle
            self.liquid = min(self.liquid + self.flow_rate * dt, OVERFLOW_THRESH)

            # Froth generation — quadratic with flow + random burst noise
            # Fast pour creates disproportionately more foam; unpredictable spikes
            burst = 1.0 + random.uniform(-0.25, 0.60)   # asymmetric: can spike up hard
            foam_gen = self.foam_fac * (self.flow_rate ** 2) * burst * dt
            self.foam = min(self.foam + foam_gen, 0.80)  # cap: foam can't exceed 80%

            # Bear nervousness based on BEER vs target
            if not self.bear_lock:
                ratio = self.liquid / self.target if self.target > 0 else 0
                if   ratio >= 0.90: self.bear = 'nervous2'
                elif ratio >= 0.70: self.bear = 'nervous1'

            # Overflow check (no grace, every frame)
            if self._total() > OVERFLOW_THRESH:
                self.state        = ST_OVERFLOW
                self.result_label = LABEL['overflow']
                self.result_t     = 1.6
                self.bear         = 'rage'
                self.bear_lock    = True
                self.flash_t      = self.flash_dur
                return
        else:
            # Flow is at zero — only settle after being idle for ~1 second
            # This lets the player slow down and ramp back up freely
            self.pour_idle_t += dt
            if self.pour_idle_t >= 1.0:
                self.state    = ST_SETTLING
                self.settle_t = self.settle_dur
                if not self.bear_lock:
                    self.bear = 'neutral'

    def _upd_settling(self, dt):
        # Foam dissipation is handled universally in update() — nothing extra needed here
        # Check overflow while foam is still high
        if self._total() > OVERFLOW_THRESH:
            self.state        = ST_OVERFLOW
            self.result_label = LABEL['overflow']
            self.result_t     = 1.6
            self.bear         = 'rage'
            self.bear_lock    = True
            self.flash_t      = self.flash_dur
            return

        self.settle_t -= dt
        if self.settle_t <= 0.0:
            # Settling complete — evaluate final fill
            result = self._evaluate()
            self._apply(result)

    def _upd_result(self, dt):
        self.result_t -= dt
        if self.result_t <= 0.0:
            self._new_glass()

    def _upd_overflow(self, dt):
        self.result_t -= dt
        if self.result_t <= 0.0:
            self._apply('overflow')

    def _upd_gameover(self, dt):
        if self.inp.a_pressed:
            self._reset_game()

    # ── Input helpers ──────────────────────────────────────────────────────────

    def _tick_blink(self, dt):
        if self.bear_lock:
            return
        self.blink_t -= dt
        if self.blink_t <= 0.0:
            self.bear    = 'blink'
            self.blink_t = random.uniform(2.5, 4.5)
        elif self.bear == 'blink' and self.blink_t > 0.15:
            self.bear = 'neutral'

    # ── Draw ───────────────────────────────────────────────────────────────────

    def draw(self):
        surf = self.display.surface

        # ─── Z-ORDER ──────────────────────────────────────────────────────
        # 1 → Background
        # 2 → Bear + Arm (arm only while idle/pouring)
        # 3 → Table
        # 4 → Pour stream + Glass fills
        # 5 → Crank system (on top of everything)
        # 6 → HUD
        # ──────────────────────────────────────────────────────────────────

        # ① Background
        surf.blit(self.spr_bg, (0, 0))

        # ② Bear
        surf.blit(self.spr_bear[self.bear], (0, 0))

        # ② Arm — visible during idle/pouring, hidden once bear locks to final state
        if self.state in (ST_IDLE, ST_POURING) and not self.bear_lock:
            surf.blit(self.spr_arm, (0, self.marker_y - 102))

        # ③ Table (covers bottom, tip jar on left)
        surf.blit(self.spr_table, (0, 0))

        # ④a Pour stream (between table and glass, flows into glass top)
        if self.state == ST_POURING and self.flow_rate > 0.005:
            self._draw_stream(surf)

        # ④b Glass + fluid fills
        if self.state == ST_OVERFLOW:
            surf.blit(self.spr_oflow[self.glass_type], (0, 0))
        else:
            # For Glass2 (type 1): 3-layer — back glass, then fill, then front overlay
            surf.blit(self.spr_glass[self.glass_type], (0, 0))
            self._draw_fluid(surf)
            surf.blit(self.spr_glass_front[self.glass_type], (0, 0))

        # ⑤ Crank / tap system (topmost — hardware sits in front)
        surf.blit(self.spr_crank[self.crank_frame], (0, 0))

        # ⑥ Score inside tip jar
        score_surf = self.fnt['score'].render(f'${self.score}', True, DARK)
        surf.blit(score_surf, score_surf.get_rect(centerx=32, centery=184))

        # ⑥ Timer — top right
        t_surf = self.fnt['timer'].render(f'{int(self.timer)}s', True, CREAM)
        surf.blit(t_surf, (config.SCREEN_W - 24, 4))

        # ⑥ Overflow flash (bright cream burst that fades out over flash_dur)
        if self.flash_t > 0:
            # Alpha peaks at start (255), fades to 0 as flash_t → 0
            alpha = int(255 * (self.flash_t / self.flash_dur))
            fl = pygame.Surface((config.SCREEN_W, config.SCREEN_H), pygame.SRCALPHA)
            fl.fill((220, 210, 180, alpha))
            surf.blit(fl, (0, 0))

        # ⑥ HUD overlays
        self._draw_hud(surf)

    # ── Fluid rendering ────────────────────────────────────────────────────────

    def _draw_fluid(self, surf):
        inner_l = self.g_left  + 2
        inner_r = self.g_right - 2
        inner_w = inner_r - inner_l
        gb      = self.g_bottom

        if inner_w <= 0:
            return

        beer_px  = int(self.liquid * self.g_h)
        foam_px  = int(self.foam   * self.g_h)

        # ── Beer: dithered via pre-baked surface + clip rect ───────────────
        if beer_px > 0:
            beer_top  = gb - beer_px
            clip_rect = pygame.Rect(inner_l, beer_top, inner_w, beer_px)
            old_clip  = surf.get_clip()
            surf.set_clip(clip_rect)
            surf.blit(self._dither, (0, 0))
            surf.set_clip(old_clip)
            # Dark edge line at the top surface of the beer
            if foam_px == 0:
                pygame.draw.line(surf, DARK, (inner_l, beer_top), (inner_r, beer_top), 1)

        # ── Froth: solid cream on top of beer ─────────────────────────────
        if foam_px > 0:
            froth_bot = gb - beer_px
            froth_top = max(froth_bot - foam_px, self.g_top + 1)
            draw_h    = froth_bot - froth_top

            if draw_h > 0:
                pygame.draw.rect(surf, FROTH_COL,
                                 (inner_l, froth_top, inner_w, draw_h))
                # Stable wavy top edge
                for xi, x in enumerate(range(inner_l, inner_r - 1, 3)):
                    wave = self._fnoise[xi % len(self._fnoise)]
                    pygame.draw.rect(surf, FROTH_COL,
                                     (x, froth_top + wave, 3, 2))
                # Dark edge line at the top of the froth
                pygame.draw.line(surf, DARK, (inner_l, froth_top), (inner_r, froth_top), 1)
                # Dark line at beer/froth boundary
                pygame.draw.line(surf, DARK, (inner_l, froth_bot), (inner_r, froth_bot), 1)

        # ── Target marker line ─────────────────────────────────────────────
        pygame.draw.line(surf, DARK,
                         (self.g_left - 6, self.marker_y),
                         (self.g_right + 2, self.marker_y), 2)
        pygame.draw.line(surf, DARK,
                         (self.g_left - 6, self.marker_y - 3),
                         (self.g_left - 6, self.marker_y + 3), 2)

    def _draw_stream(self, surf):
        """Dithered pour stream from tap nozzle to glass top."""
        cx  = (self.g_left + self.g_right) // 2
        w   = 5
        top = TAP_Y
        bot = self.g_top

        if bot > top:
            clip     = pygame.Rect(cx - w // 2, top, w, bot - top)
            old_clip = surf.get_clip()
            surf.set_clip(clip)
            surf.blit(self._dither, (0, 0))
            surf.set_clip(old_clip)

    # ── HUD ────────────────────────────────────────────────────────────────────

    def _draw_hud(self, surf):
        if self.state == ST_IDLE:
            h = self.fnt['hint'].render('Scroll up to pour', True, CREAM)
            surf.blit(h, h.get_rect(center=(160, 88)))

        if self.state == ST_GAMEOVER:
            ov = pygame.Surface((config.SCREEN_W, config.SCREEN_H),
                                pygame.SRCALPHA)
            ov.fill((20, 15, 8, 210))
            surf.blit(ov, (0, 0))
            go   = self.fnt['over'].render('GAME OVER', True, CREAM)
            sc   = self.fnt['result'].render(
                       f'Tips earned:  ${self.score}', True, CREAM)
            hint = self.fnt['hint'].render(
                       'A = Play Again     B = Menu', True, MID)
            surf.blit(go,   go.get_rect(center=(160, 88)))
            surf.blit(sc,   sc.get_rect(center=(160, 108)))
            surf.blit(hint, hint.get_rect(center=(160, 128)))
