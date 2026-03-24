"""
Force Slash — Force-grip space survival game.

CONTROLS:
  Shift + Arrow keys  → TILT — aim the Force reticle
  Mouse scroll        → CRANK — build / maintain Force grip on targeted object
  Hold A              → while gripping, charge destroy (0.7s hold = destroyed)
  B / ESC             → back to menu

MECHANIC:
  Objects emerge from the centre of space and fly outward.
  Tilt your reticle onto an object → it highlights.
  Crank to Force-grip it → object slows then freezes.
  Keep cranking to hold it. Stop cranking → grip decays → object escapes.
  While gripping: hold A for 0.7s → destroy it → score point.
  5 objects reach the edge = GAME OVER.
"""

import pygame, math, random
from engine.scene_manager import Scene
import config

# ── Palette ───────────────────────────────────────────────────────────────────
DARK  = config.PD_DARK
CREAM = config.PD_CREAM
MID   = config.PD_MID

W, H = config.SCREEN_W, config.SCREEN_H

# ── Tuning ────────────────────────────────────────────────────────────────────
MAX_LIVES      = 5       # objects allowed to escape
GRAB_RANGE     = 24      # px radius to target an object
HOLD_GAIN      = 0.018   # hold_str gained per crank degree
HOLD_DECAY     = 2.2     # hold_str lost per second when not cranking
HOLD_MIN       = 0.10    # below this = grip breaks
DESTROY_HOLD   = 0.70    # seconds of A-hold to destroy
CRANK_THRESH   = 2.5     # min crank_delta to count as active cranking
TILT_SENS      = 1.8     # tilt units → reticle pixels

# ── Object types ──────────────────────────────────────────────────────────────
T_ROCK    = 'rock'
T_TIE     = 'tie'
T_CRYSTAL = 'crystal'   # DON'T destroy — lose a life if it escapes AND also costs a life if destroyed

# (size, base_speed, pts, can_destroy)
OBJ_DEFS = {
    T_ROCK:    {'size': 11, 'spd': 0.10, 'pts': 1},
    T_TIE:     {'size':  8, 'spd': 0.17, 'pts': 2},
    T_CRYSTAL: {'size':  9, 'spd': 0.08, 'pts': 0},  # just avoid
}

# Spawn pool by difficulty tier
TIERS = [
    [T_ROCK]*8 + [T_TIE]*1,
    [T_ROCK]*6 + [T_TIE]*3 + [T_CRYSTAL]*1,
    [T_ROCK]*4 + [T_TIE]*4 + [T_CRYSTAL]*2,
    [T_ROCK]*3 + [T_TIE]*5 + [T_CRYSTAL]*3,
]

ST_TITLE   = 'title'
ST_PLAYING = 'playing'
ST_OVER    = 'over'


class ForceScene(Scene):

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def on_enter(self):
        self._init_fonts()
        self._init_stars()
        self.hi_score = 0
        self.state    = ST_TITLE
        self._reset_game()

    def _init_fonts(self):
        def f(sz, bold=True):
            return pygame.font.SysFont('Helvetica', sz, bold=bold)
        self.fnt = {'hud': f(9), 'med': f(11), 'big': f(15), 'sm': f(9, bold=False)}

    def _init_stars(self):
        self._stars = []
        for _ in range(70):
            self._stars.append({
                'x':    random.uniform(0, W),
                'y':    random.uniform(0, H),
                'spd':  random.uniform(6, 50),
                'size': 1,
            })

    def _reset_game(self):
        self.score      = 0
        self.lives      = MAX_LIVES
        self.objects    = []
        self.effects    = []
        self.held_obj   = None    # currently gripped object
        self.hold_str   = 0.0    # 0–1 grip strength
        self.a_hold_dur = 0.0    # how long A has been held (for destroy)
        self.ret_x      = float(W // 2)
        self.ret_y      = float(H // 2)
        self.spawn_t    = 2.0    # first object after 2s
        self.destroyed  = 0      # total destroyed (for difficulty)
        self.streak     = 0

    # ── Update ────────────────────────────────────────────────────────────────

    def update(self, dt):
        # Back / exit
        if self.inp.b_pressed or self.inp.menu_pressed:
            if self.state in (ST_PLAYING,):
                if self.score > self.hi_score:
                    self.hi_score = self.score
                self.state = ST_TITLE
            else:
                self.manager.go_to(config.SCENE_HOME, transition=True)
            return

        self._upd_stars(dt)

        if self.state == ST_TITLE:
            if self.inp.a_pressed:
                self._reset_game()
                self.state = ST_PLAYING
            return

        if self.state == ST_OVER:
            if self.inp.a_pressed:
                self._reset_game()
                self.state = ST_PLAYING
            return

        # ── PLAYING ───────────────────────────────────────────────────────────

        # Reticle
        self.ret_x = max(12, min(W - 12, W // 2 + self.inp.tilt_x * TILT_SENS))
        self.ret_y = max(12, min(H - 12, H // 2 + self.inp.tilt_y * TILT_SENS))

        # Crank input
        cd = self.inp.crank_delta
        cranking = cd > CRANK_THRESH

        # ── Grip logic ────────────────────────────────────────────────────────
        if self.held_obj is not None:
            if cranking:
                self.hold_str = min(1.0, self.hold_str + cd * HOLD_GAIN)
            else:
                self.hold_str = max(0.0, self.hold_str - HOLD_DECAY * dt)

            if self.hold_str < HOLD_MIN:
                # Grip broke — release object
                self.held_obj  = None
                self.hold_str  = 0.0
                self.a_hold_dur = 0.0
                self.streak    = 0
            else:
                # A-hold destroy timer
                if self.inp.a_held:
                    self.a_hold_dur += dt
                    if self.a_hold_dur >= DESTROY_HOLD:
                        self._destroy_held()
                else:
                    self.a_hold_dur = 0.0
        else:
            self.hold_str   = 0.0
            self.a_hold_dur = 0.0

            # Try to grab: reticle on an object + cranking
            if cranking:
                best_dist = GRAB_RANGE
                best_obj  = None
                for obj in self.objects:
                    sx, sy = self._pos(obj)
                    d = math.hypot(sx - self.ret_x, sy - self.ret_y)
                    if d < best_dist:
                        best_dist = d
                        best_obj  = obj
                if best_obj:
                    self.held_obj = best_obj
                    self.hold_str = cd * HOLD_GAIN  # start with a little grip

        # ── Objects ───────────────────────────────────────────────────────────
        alive = []
        for obj in self.objects:
            # Effective speed — held object slows proportionally
            if obj is self.held_obj:
                spd = obj['spd'] * max(0.0, 1.0 - self.hold_str)
            else:
                spd = obj['spd']

            obj['z'] += spd * dt

            if obj['z'] >= 1.15:
                # Escaped
                self.lives -= 1
                self.streak = 0
                self._add_burst(*self._pos(obj), big=False)
                if obj is self.held_obj:
                    self.held_obj   = None
                    self.hold_str   = 0.0
                    self.a_hold_dur = 0.0
                if self.lives <= 0:
                    if self.score > self.hi_score:
                        self.hi_score = self.score
                    self.state = ST_OVER
                    return
                continue

            alive.append(obj)
        self.objects = alive

        # ── Spawn ─────────────────────────────────────────────────────────────
        self.spawn_t -= dt
        if self.spawn_t <= 0:
            tier  = min(3, self.destroyed // 8)
            pool  = TIERS[tier]
            speed_mult = 1.0 + self.destroyed * 0.012
            self._spawn(random.choice(pool), speed_mult)
            # Interval: starts at 3s, shrinks to 0.8s as score grows
            base = max(0.8, 3.0 - self.destroyed * 0.06)
            self.spawn_t = base * random.uniform(0.75, 1.25)

        # ── Effects ───────────────────────────────────────────────────────────
        self.effects = [e for e in self.effects if e['t'] > 0]
        for e in self.effects:
            e['t'] -= dt

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _spawn(self, obj_type, speed_mult):
        defn  = OBJ_DEFS[obj_type]
        angle = random.uniform(0, math.pi * 2)
        self.objects.append({
            'type':  obj_type,
            'angle': angle,
            'z':     0.0,
            'spd':   defn['spd'] * speed_mult * random.uniform(0.85, 1.15),
            'size':  defn['size'],
            'pts':   defn['pts'],
            'shape': self._gen_shape(obj_type, defn['size']),
        })

    def _gen_shape(self, obj_type, size):
        if obj_type in (T_ROCK,):
            n = random.randint(5, 7)
            pts = []
            for i in range(n):
                a = (i / n) * math.pi * 2 + random.uniform(-0.25, 0.25)
                r = random.uniform(0.62, 1.0)
                pts.append((r, a))
            return pts
        return None

    def _pos(self, obj):
        rx = (W / 2 + 16) * obj['z']
        ry = (H / 2 + 16) * obj['z']
        sx = W / 2 + math.cos(obj['angle']) * rx
        sy = H / 2 + math.sin(obj['angle']) * ry
        return sx, sy

    def _draw_size(self, obj):
        return max(4, int(obj['size'] * (0.15 + obj['z'] * 0.85)))

    def _destroy_held(self):
        obj = self.held_obj
        if obj is None:
            return
        sx, sy = self._pos(obj)
        self._add_burst(sx, sy, big=True)
        if obj['pts']:
            self.score     += obj['pts'] + (1 if self.streak > 2 else 0)
            self.destroyed += 1
            self.streak    += 1
        try:
            self.objects.remove(obj)
        except ValueError:
            pass
        self.held_obj   = None
        self.hold_str   = 0.0
        self.a_hold_dur = 0.0

    def _add_burst(self, x, y, big=True):
        n = 10 if big else 5
        self.effects.append({
            'type': 'burst', 'x': x, 'y': y, 't': 0.5, 'dur': 0.5,
            'pts': [(random.uniform(-16, 16) * (1.5 if big else 0.7),
                     random.uniform(-12, 12) * (1.5 if big else 0.7))
                    for _ in range(n)],
            'big': big,
        })

    def _upd_stars(self, dt):
        cx, cy = W / 2, H / 2
        slowdt = dt * (0.3 if (hasattr(self, 'held_obj') and self.held_obj and self.hold_str > 0.7) else 1.0)
        for s in self._stars:
            dx = s['x'] - cx
            dy = s['y'] - cy
            dist = max(1.0, math.hypot(dx, dy))
            s['x'] += (dx / dist) * s['spd'] * slowdt
            s['y'] += (dy / dist) * s['spd'] * slowdt
            s['x'] -= self.inp.tilt_x * (s['spd'] / 50.0) * 0.3 * slowdt
            s['y'] -= self.inp.tilt_y * (s['spd'] / 50.0) * 0.3 * slowdt
            if s['x'] < -4 or s['x'] > W + 4 or s['y'] < -4 or s['y'] > H + 4:
                a = random.uniform(0, math.pi * 2)
                s['x'] = cx + math.cos(a) * random.uniform(0, 5)
                s['y'] = cy + math.sin(a) * random.uniform(0, 5)
                s['spd'] = random.uniform(6, 50)

    # ── Draw ──────────────────────────────────────────────────────────────────

    def draw(self):
        surf = self.display.surface
        surf.fill(DARK)
        self._draw_stars(surf)

        if self.state == ST_TITLE:
            self._draw_title(surf)
            return
        if self.state == ST_OVER:
            self._draw_over(surf)
            return

        self._draw_objects(surf)
        self._draw_effects(surf)
        self._draw_reticle(surf)
        self._draw_hud(surf)

    def _draw_stars(self, surf):
        for s in self._stars:
            x, y = int(s['x']), int(s['y'])
            if 0 <= x < W and 0 <= y < H:
                surf.set_at((x, y), MID)

    def _draw_objects(self, surf):
        for obj in sorted(self.objects, key=lambda o: o['z']):
            sx, sy = self._pos(obj)
            r      = self._draw_size(obj)
            held   = (obj is self.held_obj)

            # Grip aura
            if held and self.hold_str > 0:
                aura_r = r + 4 + int(self.hold_str * 8)
                pulse  = int(pygame.time.get_ticks() / 80) % 2 == 0
                pygame.draw.circle(surf, CREAM if pulse else MID,
                                   (int(sx), int(sy)), aura_r, 1)

            if obj['type'] == T_ROCK:
                pts = [(int(sx + math.cos(a) * r * rf),
                        int(sy + math.sin(a) * r * rf)) for rf, a in obj['shape']]
                col = MID if not held else CREAM
                pygame.draw.polygon(surf, col, pts, 1)
                if held:
                    pygame.draw.polygon(surf, DARK, pts, 0)
                    pygame.draw.polygon(surf, CREAM, pts, 1)

            elif obj['type'] == T_TIE:
                cx, cy = int(sx), int(sy)
                pygame.draw.circle(surf, CREAM, (cx, cy), max(2, r // 2), 1)
                hw = max(3, r)
                for side in (-1, 1):
                    wx = cx + side * (r // 2 + hw)
                    pts = [(wx, cy - hw), (wx + side * hw, cy - hw),
                           (wx + side * hw, cy + hw), (wx, cy + hw)]
                    pygame.draw.polygon(surf, CREAM, pts, 1)

            elif obj['type'] == T_CRYSTAL:
                cx, cy = int(sx), int(sy)
                pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
                pygame.draw.polygon(surf, MID, pts, 0)
                pygame.draw.polygon(surf, CREAM, pts, 1)

            # Destroy timer arc (while A is held)
            if held and self.a_hold_dur > 0:
                frac  = min(1.0, self.a_hold_dur / DESTROY_HOLD)
                arc_r = r + 8
                end   = -math.pi / 2 + frac * math.pi * 2
                pygame.draw.arc(surf, CREAM,
                                (int(sx) - arc_r, int(sy) - arc_r, arc_r * 2, arc_r * 2),
                                -math.pi / 2, end, 2)

    def _draw_effects(self, surf):
        for e in self.effects:
            frac = e['t'] / e['dur']
            col  = CREAM if frac > 0.5 else MID
            if e['type'] == 'burst':
                for px, py in e.get('pts', []):
                    bx = int(e['x'] + px * (1.0 - frac))
                    by = int(e['y'] + py * (1.0 - frac))
                    r  = 2 if (frac > 0.6 and e['big']) else 1
                    pygame.draw.circle(surf, col, (bx, by), r)

    def _draw_reticle(self, surf):
        rx, ry = int(self.ret_x), int(self.ret_y)

        # Check if targeting anything
        targeting = False
        for obj in self.objects:
            if obj is self.held_obj:
                continue
            sx, sy = self._pos(obj)
            if math.hypot(sx - self.ret_x, sy - self.ret_y) < GRAB_RANGE:
                targeting = True
                break

        col = CREAM if targeting or self.held_obj else MID

        # Crosshair
        gap, arm = 5, 8
        for dx, dy in [(-1,0),(1,0),(0,-1),(0,1)]:
            pygame.draw.line(surf, col,
                             (rx + dx*gap,       ry + dy*gap),
                             (rx + dx*(gap+arm), ry + dy*(gap+arm)), 1)
        pygame.draw.circle(surf, col, (rx, ry), 2)

        # Grab range ring when targeting
        if targeting and not self.held_obj:
            pygame.draw.circle(surf, MID, (rx, ry), GRAB_RANGE, 1)

        # Hold strength ring
        if self.held_obj and self.hold_str > 0:
            hs_r = GRAB_RANGE + 4
            pygame.draw.arc(surf, CREAM,
                            (rx - hs_r, ry - hs_r, hs_r * 2, hs_r * 2),
                            -math.pi / 2,
                            -math.pi / 2 + self.hold_str * math.pi * 2, 2)

    def _draw_hud(self, surf):
        # Score (top-left)
        s = self.fnt['hud'].render(f'SCORE  {self.score}', True, CREAM)
        surf.blit(s, (6, 4))

        # Lives (top-right) — dots, filled = remaining
        for i in range(MAX_LIVES):
            col = CREAM if i < self.lives else DARK
            x   = W - 6 - (MAX_LIVES - i) * 12
            pygame.draw.rect(surf, col, (x, 4, 10, 10))
            pygame.draw.rect(surf, MID, (x, 4, 10, 10), 1)

        # Streak
        if self.streak > 1:
            st = self.fnt['sm'].render(f'STREAK x{self.streak}', True, MID)
            surf.blit(st, st.get_rect(center=(W // 2, 12)))

        # Hold-str bar (bottom)
        if self.held_obj:
            bx, bw, by = 10, W - 20, H - 14
            pygame.draw.rect(surf, DARK, (bx, by, bw, 8))
            pygame.draw.rect(surf, MID,  (bx, by, bw, 8), 1)
            fw = int((bw - 2) * self.hold_str)
            if fw > 0:
                col = CREAM if self.hold_str > 0.5 else MID
                pygame.draw.rect(surf, col, (bx + 1, by + 1, fw, 6))
            lbl = self.fnt['sm'].render('FORCE GRIP', True, MID)
            surf.blit(lbl, (bx, by - 10))

            # Destroy hint
            if self.hold_str > 0.4:
                hint = self.fnt['sm'].render('Hold A to destroy', True, MID)
                surf.blit(hint, hint.get_rect(center=(W // 2, H - 26)))
        else:
            hint = self.fnt['sm'].render('Crank to grip   Hold A to destroy', True, MID)
            surf.blit(hint, hint.get_rect(center=(W // 2, H - 6)))

    # ── Title / Game Over ─────────────────────────────────────────────────────

    def _draw_title(self, surf):
        t = self.fnt['big'].render('FORCE GRIP', True, CREAM)
        surf.blit(t, t.get_rect(center=(W // 2, 48)))
        pygame.draw.line(surf, MID, (20, 62), (W - 20, 62), 1)

        lines = [
            'Objects emerge from deep space.',
            'Tilt to aim → Crank to grip.',
            'Keep cranking to hold it still.',
            'Hold A to destroy it.',
            '',
            '5 objects escape = GAME OVER.',
            '',
            f'Best: {self.hi_score}',
        ]
        y = 74
        for line in lines:
            if not line:
                y += 5
                continue
            h = self.fnt['sm'].render(line, True, MID)
            surf.blit(h, h.get_rect(center=(W // 2, y)))
            y += 13

        a = self.fnt['med'].render('A — BEGIN', True, CREAM)
        surf.blit(a, a.get_rect(center=(W // 2, 210)))

    def _draw_over(self, surf):
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((10, 8, 6, 210))
        surf.blit(ov, (0, 0))

        t  = self.fnt['big'].render('FORCE LOST', True, CREAM)
        sc = self.fnt['med'].render(f'Destroyed: {self.score}', True, CREAM)
        hi = self.fnt['sm'].render(f'Best: {self.hi_score}', True, MID)
        ag = self.fnt['sm'].render('A = Try Again   B = Menu', True, MID)

        surf.blit(t,  t.get_rect(center=(W // 2, H // 2 - 36)))
        surf.blit(sc, sc.get_rect(center=(W // 2, H // 2 - 10)))
        surf.blit(hi, hi.get_rect(center=(W // 2, H // 2 + 8)))
        surf.blit(ag, ag.get_rect(center=(W // 2, H // 2 + 30)))
