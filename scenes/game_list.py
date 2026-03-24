"""
Game List — Playdate-style scrolling card list.
Left/right (or crank/D-pad up/down) to browse. A to launch. B/ESC to go home.
One large card is shown at a time (Playdate "cards" view).
"""
import pygame
import math
from engine.scene_manager import Scene
import config

DARK  = config.PD_DARK
CREAM = config.PD_CREAM
SCAN  = config.PD_SCAN
MID   = config.PD_MID

W, H = config.SCREEN_W, config.SCREEN_H
HEADER_H = 20

GAMES = [
    {
        'id':    config.SCENE_ROOTBEAR,
        'title': 'RootBear',
        'sub':   'Precision Pouring',
        'icon':  'mug',
    },
    {
        'id':    config.SCENE_SABER,
        'title': 'Lightsaber Duel',
        'sub':   'Crank to Parry',
        'icon':  'saber',
    },
    {
        'id':    config.SCENE_FORCE,
        'title': 'Force Slash',
        'sub':   'Tilt + Crank Shooter',
        'icon':  'xwing',
    },
    {
        'id':    config.SCENE_POMODORO,
        'title': 'Pomodoro',
        'sub':   'Focus Timer',
        'icon':  'clock',
    },
]

# Card area
CARD_MARGIN = 6
CARD_X = CARD_MARGIN
CARD_Y = HEADER_H + CARD_MARGIN
CARD_W = W - 2 * CARD_MARGIN
CARD_H = H - HEADER_H - 2 * CARD_MARGIN - 12   # leave room for dots

# Indicator dots
DOTS_Y = H - 8


# ── Shared Playdate header ─────────────────────────────────────────────────────

def draw_pd_header(surf, title, fonts):
    """Dark header bar with B-icon, grid-icon, centred title."""
    pygame.draw.rect(surf, DARK, (0, 0, W, HEADER_H))

    # B-button circle icon
    bx, by = 11, HEADER_H // 2
    pygame.draw.circle(surf, CREAM, (bx, by), 6, 1)
    bt = fonts['tiny'].render("B", True, CREAM)
    surf.blit(bt, bt.get_rect(center=(bx, by)))

    # 2×2 grid icon
    gx, gy = 24, by - 3
    for r in range(2):
        for c in range(2):
            pygame.draw.rect(surf, CREAM, (gx + c * 5, gy + r * 5, 3, 3))

    # Title
    t = fonts['header'].render(title, True, CREAM)
    surf.blit(t, t.get_rect(center=(W // 2, HEADER_H // 2)))


# ── Icon drawing ───────────────────────────────────────────────────────────────

def _icon(surf, key, cx, cy, size, color):
    s = size
    if key == 'mug':
        pygame.draw.rect(surf, color, (cx - s, cy - s, s * 2, s * 2 + 4), 2)
        pygame.draw.rect(surf, color, (cx + s, cy - s // 2, s // 2, s), 2)
        for i in range(3):
            pygame.draw.circle(surf, color, (cx - s + 5 + i * 7, cy - s - 4), 3)
    elif key == 'skull':
        pygame.draw.ellipse(surf, color, (cx - s, cy - s, s * 2, s * 2 - 2), 2)
        pygame.draw.circle(surf, color, (cx - s // 2, cy - s // 3), 3, 1)
        pygame.draw.circle(surf, color, (cx + s // 2, cy - s // 3), 3, 1)
        pygame.draw.rect(surf, color, (cx - s // 2, cy + s // 3, 4, 5))
        pygame.draw.rect(surf, color, (cx + 1,      cy + s // 3, 4, 5))
    elif key == 'saber':
        pygame.draw.line(surf, color, (cx - s - 2, cy + s + 2), (cx + s + 2, cy - s - 2), 3)
        pygame.draw.line(surf, color, (cx + s + 2, cy + s + 2), (cx - s - 2, cy - s - 2), 3)
    elif key == 'xwing':
        pygame.draw.line(surf, color, (cx - s - 4, cy - s // 2), (cx + s // 2, cy), 2)
        pygame.draw.line(surf, color, (cx - s - 4, cy + s // 2), (cx + s // 2, cy), 2)
        pygame.draw.rect(surf, color, (cx - s // 4, cy - 3, s + 8, 6))
    elif key == 'clock':
        pygame.draw.circle(surf, color, (cx, cy), s, 2)
        pygame.draw.line(surf, color, (cx, cy), (cx, cy - s + 4), 2)
        pygame.draw.line(surf, color, (cx, cy), (cx + s - 6, cy + 4), 2)
    else:
        pygame.draw.circle(surf, color, (cx, cy), s, 2)


def _draw_card(surf, game, rect, fonts):
    """Render a single large game card (Playdate style)."""
    # Card outline
    pygame.draw.rect(surf, DARK, rect, border_radius=4)
    pygame.draw.rect(surf, MID,  rect, 2, border_radius=4)

    # Left artwork panel — dark with decorative icon
    art_w = int(rect.w * 0.38)
    art_rect = pygame.Rect(rect.left + 2, rect.top + 2, art_w, rect.h - 4)
    pygame.draw.rect(surf, (38, 37, 35), art_rect)

    # Subtle diagonal hatch in art panel
    for i in range(0, art_rect.w + art_rect.h, 8):
        x1 = art_rect.left + i; y1 = art_rect.top
        x2 = art_rect.left;     y2 = art_rect.top + i
        pygame.draw.line(surf, (42, 41, 39),
                         (max(x1, art_rect.left), min(y1, art_rect.bottom - 1)),
                         (min(x2 + art_rect.w, art_rect.right - 1), max(y2, art_rect.top)), 1)

    # Game icon centred in art panel
    icx = art_rect.centerx
    icy = art_rect.centery
    _icon(surf, game['icon'], icx, icy, 14, CREAM)

    # Right text panel
    tx = art_rect.right + 10
    ty = rect.top + rect.h // 4
    title = fonts['card_title'].render(game['title'], True, CREAM)
    surf.blit(title, (tx, ty))

    sub = fonts['card_sub'].render(game['sub'], True, MID)
    surf.blit(sub, (tx, ty + title.get_height() + 4))

    # Launch arrow hint
    arrow_x = rect.right - 14
    arrow_y = rect.centery
    pygame.draw.polygon(surf, CREAM,
                        [(arrow_x, arrow_y - 5), (arrow_x + 7, arrow_y), (arrow_x, arrow_y + 5)])


class GameListScene(Scene):

    def on_enter(self):
        self._idx   = 0
        self._anim  = 0.0    # slide animation (0 = idle)
        self._dir   = 0      # slide direction
        self._crank = 0.0
        self._prev  = {'left': False, 'right': False, 'up': False, 'down': False}

        def f(size, bold=True):
            return pygame.font.SysFont('Helvetica', size, bold=bold)

        self.fonts = {
            'header':     f(11),
            'tiny':       f(9,  bold=False),
            'card_title': f(14),
            'card_sub':   f(10, bold=False),
            'dots':       f(9,  bold=False),
        }

    def _pressed(self, key):
        now  = getattr(self.inp, key)
        prev = self._prev[key]
        self._prev[key] = now
        return now and not prev

    def _nav(self, direction):
        n = len(GAMES)
        if direction == 'next':
            self._idx = (self._idx + 1) % n
            self._dir = 1
        else:
            self._idx = (self._idx - 1) % n
            self._dir = -1
        self._anim = 1.0

    def update(self, dt):
        if self._pressed('right') or self._pressed('down'):
            self._nav('next')
        if self._pressed('left') or self._pressed('up'):
            self._nav('prev')

        self._crank += self.inp.crank_delta
        while self._crank >= 45: self._nav('next'); self._crank -= 45
        while self._crank <= -45: self._nav('prev'); self._crank += 45

        self._anim = max(0.0, self._anim - dt * 10)

        if self.inp.a_pressed:
            g = GAMES[self._idx]
            self.manager.go_to(g['id'], transition=True)

        if self.inp.b_pressed or self.inp.menu_pressed:
            self.manager.go_to(config.SCENE_HOME, transition=True)

    def draw(self):
        surf = self.display.surface
        surf.fill(DARK)

        draw_pd_header(surf, "GAME LIBRARY", self.fonts)

        # Card slide offset
        slide = int(self._anim * self._dir * W * 0.15)

        card_rect = pygame.Rect(CARD_X - slide, CARD_Y, CARD_W, CARD_H)
        _draw_card(surf, GAMES[self._idx], card_rect, self.fonts)

        # Position dots
        n   = len(GAMES)
        dot_gap = 10
        ox  = W // 2 - (n - 1) * dot_gap // 2
        for i in range(n):
            col = CREAM if i == self._idx else MID
            r   = 3 if i == self._idx else 2
            pygame.draw.circle(surf, col, (ox + i * dot_gap, DOTS_Y), r)

        # Bottom cream status strip
        pygame.draw.rect(surf, (50, 48, 46), (0, H - 4, W, 4))
