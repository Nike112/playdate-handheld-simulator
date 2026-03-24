"""
Duel — Swords & Sandals ragdoll fighter.

CONTROLS:
  D-pad left / right  → move your fighter
  Crank               → aim sword arm (full 360°)
  A                   → slash at current sword angle
  B / ESC             → exit
"""

import pygame, math, random
from engine.scene_manager import Scene
import config

DARK  = config.PD_DARK
CREAM = config.PD_CREAM
MID   = config.PD_MID
DIM   = (42, 40, 38)

W, H = config.SCREEN_W, config.SCREEN_H
GY   = 192       # ground y (feet level)
GRAV = 680.0     # px/s²

# ── Limb lengths ──────────────────────────────────────────────────────────────
TL = 26    # torso
HR =  7    # head radius
UA = 15    # upper arm
LA = 13    # lower arm
SW = 28    # sword blade
UL = 20    # upper leg
LL = 18    # lower leg

# ── Tuning ────────────────────────────────────────────────────────────────────
MAX_HP   = 5
WALK_SPD = 62.0
SPR_K    = 9.0    # spring stiffness
SPR_DMP  = 5.5    # spring damping coefficient

ST_FIGHT = 'fight'
ST_WIN   = 'win'
ST_LOSE  = 'lose'

OPPONENTS = [
    {'name': 'GRUNT',     'hp': 3, 'speed': 42, 'atk_cd': (1.8, 2.6), 'retreat': 0.9},
    {'name': 'SOLDIER',   'hp': 4, 'speed': 52, 'atk_cd': (1.3, 2.0), 'retreat': 0.7},
    {'name': 'CHAMPION',  'hp': 5, 'speed': 62, 'atk_cd': (1.0, 1.6), 'retreat': 0.55},
    {'name': 'WARLORD',   'hp': 5, 'speed': 70, 'atk_cd': (0.7, 1.2), 'retreat': 0.40},
    {'name': 'DARK LORD', 'hp': 5, 'speed': 76, 'atk_cd': (0.5, 0.9), 'retreat': 0.25},
]


# ── Segment spring ────────────────────────────────────────────────────────────

class Seg:
    """Angle with spring-damper dynamics."""
    def __init__(self, angle):
        self.a    = float(angle)
        self.v    = 0.0
        self.rest = float(angle)

    def update(self, dt):
        diff  = _adiff(self.a, self.rest)
        self.v += diff * SPR_K
        self.v -= self.v * SPR_DMP * dt
        self.a += self.v * dt

    def kick(self, dv):
        self.v += dv


def _adiff(a, b):
    """Signed shortest-arc a→b."""
    return (b - a + math.pi) % (2 * math.pi) - math.pi


# ── Fighter ───────────────────────────────────────────────────────────────────

class Fighter:
    def __init__(self, x, facing):
        self.x  = float(x)
        self.y  = float(GY)   # foot y
        self.vx = 0.0
        self.vy = 0.0
        self.facing   = facing   # 1=right, -1=left
        self.hp       = MAX_HP
        self.alive    = True
        self.grounded = True

        # Angles: UP = -π/2  FORWARD(right) = 0
        self.torso = Seg(-math.pi / 2)
        self.head  = Seg(-math.pi / 2)
        self.r_arm = Seg(0.0)           # sword arm
        self.l_arm = Seg(math.pi)       # off-hand
        self.r_leg = Seg(math.pi / 2 - 0.15)
        self.l_leg = Seg(math.pi / 2 + 0.15)

        self.walk_t    = 0.0
        self.hit_t     = 0.0     # hit flash timer
        self.stagger_t = 0.0     # stagger (can't act)
        self.attacking = False
        self.atk_t     = 0.0
        self.hit_reg   = False   # this swing already landed

    # ── Joints ──────────────────────────────────────────────────────────────

    def joints(self):
        """Compute all world-space joint positions."""
        f  = self.facing
        rx = self.x
        ry = self.y   # feet

        # Hip sits above feet
        hip = (rx, ry - (UL + LL) * 0.9)

        # Torso direction (spring angle)
        ta = self.torso.a
        td = (math.cos(ta), math.sin(ta))
        chest = (hip[0] + td[0] * TL, hip[1] + td[1] * TL)

        # Head above chest
        ha = self.head.a
        head_c = (chest[0] + math.cos(ha) * (HR + 5),
                  chest[1] + math.sin(ha) * (HR + 5))

        # Shoulder — perpendicular to torso, offset by facing
        perp = (-td[1], td[0])   # 90° CCW from torso
        r_shldr = (chest[0] + perp[0] * f * 5, chest[1] + perp[1] * f * 5)
        l_shldr = (chest[0] - perp[0] * f * 5, chest[1] - perp[1] * f * 5)

        # Sword arm — x mirrored by facing so angle is always body-relative
        ra = self.r_arm.a
        arm_d = (math.cos(ra) * f, math.sin(ra))
        r_elbow = (r_shldr[0] + arm_d[0] * UA, r_shldr[1] + arm_d[1] * UA)
        r_wrist = (r_elbow[0] + arm_d[0] * LA, r_elbow[1] + arm_d[1] * LA)
        sword_tip = (r_wrist[0] + arm_d[0] * SW, r_wrist[1] + arm_d[1] * SW)

        # Off-hand arm
        la  = self.l_arm.a
        la_d = (math.cos(la) * f, math.sin(la))
        l_elbow = (l_shldr[0] + la_d[0] * UA, l_shldr[1] + la_d[1] * UA)
        l_wrist = (l_elbow[0] + la_d[0] * LA, l_elbow[1] + la_d[1] * LA)

        # Legs
        def leg_pts(ang, off_x):
            knee = (hip[0] + off_x + math.cos(ang) * UL,
                    hip[1] + math.sin(ang) * UL)
            foot = (knee[0] + math.cos(ang) * LL,
                    knee[1] + math.sin(ang) * LL)
            return knee, foot

        r_knee, r_foot = leg_pts(self.r_leg.a,  f * 4)
        l_knee, l_foot = leg_pts(self.l_leg.a, -f * 4)

        return {
            'hip': hip, 'chest': chest, 'head': head_c,
            'r_shldr': r_shldr, 'r_elbow': r_elbow,
            'r_wrist': r_wrist, 'sword_tip': sword_tip,
            'l_shldr': l_shldr, 'l_elbow': l_elbow, 'l_wrist': l_wrist,
            'r_knee': r_knee, 'r_foot': r_foot,
            'l_knee': l_knee, 'l_foot': l_foot,
        }

    # ── Physics ──────────────────────────────────────────────────────────────

    def update(self, dt):
        # Gravity
        if not self.grounded:
            self.vy += GRAV * dt
        self.y += self.vy * dt
        if self.y >= GY:
            self.y      = GY
            self.vy     = 0.0
            self.grounded = True

        # Horizontal + friction
        self.x  += self.vx * dt
        self.vx *= max(0.0, 1.0 - 9.0 * dt)
        self.x   = max(18.0, min(float(W - 18), self.x))

        # Torso spring toward upright (slightly tilted in facing dir)
        lean      = self.vx * 0.003
        self.torso.rest = -math.pi / 2 + lean
        self.head.rest  = -math.pi / 2 + lean * 0.5

        # Off-hand counterbalances sword arm
        self.l_arm.rest = math.pi - self.r_arm.a * 0.4

        # Walk cycle legs
        if abs(self.vx) > 8 and self.grounded:
            self.walk_t += dt * abs(self.vx) * 0.12
            swing = 0.45 * math.sin(self.walk_t)
            self.r_leg.rest = math.pi / 2 + swing
            self.l_leg.rest = math.pi / 2 - swing
        else:
            self.r_leg.rest = math.pi / 2 - 0.15
            self.l_leg.rest = math.pi / 2 + 0.15

        # Spring all segments
        for seg in (self.torso, self.head, self.r_arm, self.l_arm,
                    self.r_leg, self.l_leg):
            seg.update(dt)

        # Timers
        self.hit_t     = max(0.0, self.hit_t - dt)
        self.stagger_t = max(0.0, self.stagger_t - dt)
        if self.attacking:
            self.atk_t -= dt
            if self.atk_t <= 0:
                self.attacking = False
                self.hit_reg   = False

    def slash(self):
        """Commit attack at current r_arm angle."""
        self.attacking = True
        self.hit_reg   = False
        self.atk_t     = 0.35
        # Flick — snap arm to current angle with speed burst
        self.r_arm.kick(self.facing * 9.0)

    def take_hit(self, from_facing):
        self.hp -= 1
        self.hit_t     = 0.35
        self.stagger_t = 0.55
        # Knockback
        self.vx       = from_facing * 210
        self.vy       = -180
        self.grounded = False
        # Ragdoll impulses — all segments scatter
        self.torso.kick(random.uniform(-7, 7))
        self.head.kick(random.uniform(-9, 9))
        self.r_arm.kick(random.uniform(-10, 10))
        self.l_arm.kick(random.uniform(-6, 6))
        self.r_leg.kick(random.uniform(-6, 6))
        self.l_leg.kick(random.uniform(-6, 6))
        if self.hp <= 0:
            self.alive = False
            # Big spin on death
            self.torso.kick(from_facing * -14)
            self.r_leg.kick(from_facing * -8)


# ── Hit detection ─────────────────────────────────────────────────────────────

def _seg_intersect(p1, p2, p3, p4):
    """True if segment p1p2 crosses segment p3p4."""
    def cross(o, a, b):
        return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    d1 = cross(p3, p4, p1); d2 = cross(p3, p4, p2)
    d3 = cross(p1, p2, p3); d4 = cross(p1, p2, p4)
    if ((d1 > 0 > d2) or (d2 > 0 > d1)) and ((d3 > 0 > d4) or (d4 > 0 > d3)):
        return True
    return False

def _pt_near(a, b, dist):
    return math.hypot(a[0]-b[0], a[1]-b[1]) < dist

def sword_hits(atk, def_):
    """Return True if attacker sword overlaps defender body."""
    aj = atk.joints()
    dj = def_.joints()
    # Sword segment: wrist→tip
    sw = (aj['r_wrist'], aj['sword_tip'])
    # Defender body segments to check
    body = [
        (dj['chest'], dj['hip']),
        (dj['hip'],   dj['r_knee']),
        (dj['hip'],   dj['l_knee']),
        (dj['chest'], dj['r_elbow']),
        (dj['chest'], dj['l_elbow']),
    ]
    for seg in body:
        if _seg_intersect(sw[0], sw[1], seg[0], seg[1]):
            return True
    # Head hit
    if _pt_near(aj['sword_tip'], dj['head'], HR + 6):
        return True
    return False


# ── Drawing ───────────────────────────────────────────────────────────────────

def _ip(pt):
    return (int(pt[0]), int(pt[1]))

def draw_fighter(surf, fighter, is_player):
    j   = fighter.joints()
    col = CREAM if fighter.hit_t <= 0 else MID

    # Back leg (drawn first, behind body)
    pygame.draw.line(surf, DIM,  _ip(j['hip']),    _ip(j['l_knee']), 2)
    pygame.draw.line(surf, DIM,  _ip(j['l_knee']), _ip(j['l_foot']), 2)

    # Off-hand arm (behind body)
    pygame.draw.line(surf, MID,  _ip(j['l_shldr']), _ip(j['l_elbow']), 2)
    pygame.draw.line(surf, MID,  _ip(j['l_elbow']),  _ip(j['l_wrist']),  2)

    # Front leg
    pygame.draw.line(surf, col,  _ip(j['hip']),    _ip(j['r_knee']), 2)
    pygame.draw.line(surf, col,  _ip(j['r_knee']), _ip(j['r_foot']), 2)

    # Torso
    pygame.draw.line(surf, col,  _ip(j['hip']),   _ip(j['chest']), 3)

    # Head
    pygame.draw.circle(surf, col, _ip(j['head']), HR, 2)

    # Sword arm
    pygame.draw.line(surf, col,  _ip(j['r_shldr']), _ip(j['r_elbow']), 2)
    pygame.draw.line(surf, col,  _ip(j['r_elbow']),  _ip(j['r_wrist']),  2)

    # Sword blade — thicker, bright
    sword_col = CREAM
    if fighter.attacking:
        sword_col = CREAM
    pygame.draw.line(surf, sword_col, _ip(j['r_wrist']), _ip(j['sword_tip']), 3)

    # Sword crossguard dot
    pygame.draw.circle(surf, col, _ip(j['r_wrist']), 3)

    # Ground shadow (simple oval under feet)
    gx = int(fighter.x)
    pygame.draw.ellipse(surf, DIM, (gx - 12, GY, 24, 4))


# ── Scene ─────────────────────────────────────────────────────────────────────

class SaberScene(Scene):

    def on_enter(self):
        self._init_fonts()
        self._opp_idx = 0
        self._sparks  = []
        self._start_fight()

    def _init_fonts(self):
        self.fnt_big = pygame.font.SysFont('Courier New', 22, bold=True)
        self.fnt_med = pygame.font.SysFont('Courier New', 11, bold=True)
        self.fnt_sm  = pygame.font.SysFont('Courier New',  9)

    def _start_fight(self):
        opp = OPPONENTS[min(self._opp_idx, len(OPPONENTS) - 1)]
        self.player = Fighter(55,  1)
        self.enemy  = Fighter(265, -1)
        self.enemy.hp = opp['hp']
        self._opp      = opp
        self._state    = ST_FIGHT
        self._result_t = 0.0
        self._sparks   = []
        self._shake    = 0.0

        # AI state machine
        self._ai_state = 'approach'
        self._ai_t     = random.uniform(*opp['atk_cd'])

    # ── Update ──────────────────────────────────────────────────────────────

    def update(self, dt):
        if self.inp.menu_pressed or self.inp.b_pressed:
            self.manager.go_to(config.SCENE_HOME, transition=True)
            return

        if self._state == ST_FIGHT:
            self._upd_player(dt)
            self._upd_ai(dt)
            self._check_hits()
            self._shake = max(0.0, self._shake - dt * 6)

        else:  # win / lose
            self._result_t += dt
            self.player.update(dt)
            self.enemy.update(dt)
            if self._result_t > 0.8 and self.inp.a_pressed:
                if self._state == ST_WIN:
                    self._opp_idx = min(self._opp_idx + 1, len(OPPONENTS) - 1)
                self._start_fight()

        # Sparks
        for s in self._sparks:
            s[0] += s[2] * dt
            s[1] += s[3] * dt + 300 * dt * dt
            s[4] -= dt
        self._sparks = [s for s in self._sparks if s[4] > 0]

    def _upd_player(self, dt):
        p = self.player

        # Movement — only when not staggered
        if p.stagger_t <= 0:
            if self.inp.left:
                p.vx = -WALK_SPD
                p.facing = -1
            elif self.inp.right:
                p.vx = WALK_SPD
                p.facing = 1

        # Crank → sword arm angle (0° crank = sword pointing up)
        crank_rad = math.radians(self.inp.crank_angle) - math.pi / 2
        p.r_arm.rest = crank_rad

        # A: slash
        if self.inp.a_pressed and not p.attacking and p.stagger_t <= 0:
            p.slash()

        p.update(dt)

    def _upd_ai(self, dt):
        e   = self.enemy
        p   = self.player
        opp = self._opp

        e.update(dt)

        if not e.alive or e.stagger_t > 0:
            return

        dist = abs(e.x - p.x)
        dx   = p.x - e.x
        e.facing = 1 if dx > 0 else -1

        self._ai_t -= dt

        if self._ai_state == 'approach':
            # Walk toward player
            if dist > 72:
                e.vx = math.copysign(opp['speed'], dx)
            if self._ai_t <= 0 or dist <= 72:
                # Wind up sword to a random angle
                self._ai_ang = random.choice([-0.6, -0.3, 0.0, 0.3, 0.6, 0.9])
                e.r_arm.rest = self._ai_ang
                self._ai_state = 'windup'
                self._ai_t     = 0.45

        elif self._ai_state == 'windup':
            if self._ai_t <= 0:
                e.slash()
                self._ai_state = 'retreat'
                self._ai_t     = opp['retreat']

        elif self._ai_state == 'retreat':
            e.vx = -math.copysign(opp['speed'] * 0.65, dx)
            if self._ai_t <= 0:
                self._ai_state = 'approach'
                self._ai_t     = random.uniform(*opp['atk_cd'])

    def _check_hits(self):
        p = self.player
        e = self.enemy

        # Player sword → enemy
        if p.attacking and not p.hit_reg and e.alive:
            if sword_hits(p, e):
                p.hit_reg = True
                e.take_hit(p.facing)
                self._add_sparks(e.joints()['chest'])
                self._shake = 0.22
                if not e.alive:
                    self._state = ST_WIN
                    self._result_t = 0.0

        # Enemy sword → player
        if e.attacking and not e.hit_reg and p.alive:
            if sword_hits(e, p):
                e.hit_reg = True
                p.take_hit(e.facing)
                self._add_sparks(p.joints()['chest'])
                self._shake = 0.22
                if not p.alive:
                    self._state = ST_LOSE
                    self._result_t = 0.0

    def _add_sparks(self, pos):
        for _ in range(10):
            ang = random.uniform(0, math.pi * 2)
            spd = random.uniform(40, 140)
            self._sparks.append([
                float(pos[0]), float(pos[1]),
                math.cos(ang) * spd, math.sin(ang) * spd,
                random.uniform(0.25, 0.55)
            ])

    # ── Draw ────────────────────────────────────────────────────────────────

    def draw(self):
        surf = self.display.surface
        sx   = int(random.uniform(-3, 3) * self._shake) if self._shake > 0.05 else 0

        surf.fill(DARK)

        # Distant horizon lines (atmosphere)
        for i, y in enumerate(range(GY - 30, GY, 6)):
            alpha_col = (30 + i * 3,) * 3
            pygame.draw.line(surf, alpha_col, (0, y), (W, y), 1)

        # Ground
        pygame.draw.rect(surf, MID,  (0, GY,     W, 1))
        pygame.draw.rect(surf, DIM,  (0, GY + 1, W, H - GY - 1))

        # HUD
        self._draw_hud(surf)

        # Fighters (with screen shake offset on x)
        def shifted_surf():
            return surf

        draw_fighter(surf, self.player, True)
        draw_fighter(surf, self.enemy,  False)

        # Sparks
        for s in self._sparks:
            col = CREAM if s[4] > 0.25 else MID
            pygame.draw.circle(surf, col, (int(s[0]) + sx, int(s[1])), 1)

        # Result overlay
        if self._state in (ST_WIN, ST_LOSE) and self._result_t > 0.25:
            self._draw_result(surf)

    def _draw_hud(self, surf):
        # Player HP pips (left)
        self._draw_pips(surf, 8, 8, self.player.hp, MAX_HP, 'PLAYER', left=True)

        # Enemy HP pips (right)
        emax = self._opp['hp']
        self._draw_pips(surf, W - 8, 8, self.enemy.hp, emax, self._opp['name'], left=False)

        # Centre opponent name on first fight of each level
        # Control hint at bottom
        if self._state == ST_FIGHT and self.player.stagger_t <= 0 and not self.player.attacking:
            hint = self.fnt_sm.render('\u2b6e AIM   A SLASH   \u2190\u2192 MOVE', True, MID)
            surf.blit(hint, hint.get_rect(center=(W // 2, GY + 14)))

        # Round label
        rnd = self.fnt_sm.render(f'ROUND {self._opp_idx + 1} / {len(OPPONENTS)}', True, MID)
        surf.blit(rnd, rnd.get_rect(center=(W // 2, 8)))

    def _draw_pips(self, surf, x, y, hp, max_hp, label, left):
        lbl = self.fnt_sm.render(label, True, MID)
        if left:
            surf.blit(lbl, (x, y))
            px = x
        else:
            surf.blit(lbl, (x - lbl.get_width(), y))
            px = x - (max_hp * 10 - 2)

        for i in range(max_hp):
            col  = CREAM if i < hp else DIM
            rect = pygame.Rect(px + i * 10, y + 12, 8, 5)
            pygame.draw.rect(surf, col, rect)
            pygame.draw.rect(surf, MID, rect, 1)

    def _draw_result(self, surf):
        # Dim overlay
        ov = pygame.Surface((W, 70), pygame.SRCALPHA)
        ov.fill((28, 27, 25, 200))
        surf.blit(ov, (0, H // 2 - 35))

        if self._state == ST_WIN:
            txt  = 'VICTORY!'
            sub  = 'A: NEXT OPPONENT' if self._opp_idx < len(OPPONENTS) - 1 else 'A: PLAY AGAIN'
        else:
            txt  = 'DEFEATED'
            sub  = 'A: TRY AGAIN'

        t = self.fnt_big.render(txt, True, CREAM)
        surf.blit(t, t.get_rect(center=(W // 2, H // 2 - 10)))

        s = self.fnt_sm.render(sub, True, MID)
        surf.blit(s, s.get_rect(center=(W // 2, H // 2 + 14)))
