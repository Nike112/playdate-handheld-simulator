"""
System Menu — Playdate-style SYSTEM section.
Horizontal card scroll: GAME LIBRARY | SETTINGS
Left/right to browse. A to enter. B to go home.
"""
import pygame
import math
from engine.scene_manager import Scene
import config
from scenes.game_list import draw_pd_header   # shared header helper

DARK  = config.PD_DARK
CREAM = config.PD_CREAM
SCAN  = config.PD_SCAN
MID   = config.PD_MID

W, H       = config.SCREEN_W, config.SCREEN_H
HEADER_H   = 20
CONTENT_Y  = HEADER_H
CONTENT_H  = H - HEADER_H - 6   # leave thin status strip


def _scanlines(surf, rect, color):
    for y in range(rect.top, rect.bottom, 2):
        pygame.draw.line(surf, color, (rect.left, y), (rect.right - 1, y))


# ── Card: GAME LIBRARY (dark style, matches screenshot 1) ─────────────────────

def _draw_game_library(surf, rect):
    """Dark card with decorative column art and 'GAME LIBRARY' text."""
    pygame.draw.rect(surf, DARK, rect)

    # Decorative column patterns left & right (like bookshelves)
    col_w = 28
    col_colors = [(38,37,35),(44,43,41),(32,31,29),(50,49,46),(36,35,33)]
    for side_x in (rect.left, rect.right - col_w):
        for i, shade in enumerate(col_colors):
            # Alternating thick stripes
            bx = side_x + i * (col_w // len(col_colors))
            bw = col_w // len(col_colors)
            # Each stripe has hatching
            for seg_y in range(rect.top, rect.bottom, 8):
                pygame.draw.rect(surf, shade, (bx, seg_y, bw, 6))
            for seg_y in range(rect.top + 4, rect.bottom, 8):
                pygame.draw.line(surf, (28, 27, 25), (bx, seg_y), (bx + bw - 1, seg_y))

    # Horizontal dither bands above and below the text
    band_h = 10
    text_cy = rect.centery
    for band_y in (text_cy - 28, text_cy + 10):
        for x in range(rect.left + col_w, rect.right - col_w):
            # Checkerboard dither
            for dy in range(band_h):
                if (x + dy) % 2 == 0:
                    if rect.top <= band_y + dy < rect.bottom:
                        surf.set_at((x, band_y + dy), (45, 43, 40))

    # "GAME" and "LIBRARY" text
    try:
        f = pygame.font.SysFont('Helvetica', 26, bold=True)
    except Exception:
        f = pygame.font.SysFont(None, 26, bold=True)

    t1 = f.render("GAME",    True, CREAM)
    t2 = f.render("LIBRARY", True, CREAM)
    cx = rect.centerx
    surf.blit(t1, t1.get_rect(center=(cx, text_cy - 14)))
    surf.blit(t2, t2.get_rect(center=(cx, text_cy + 12)))

    # Scanlines over entire card (lines through the cream text)
    _scanlines(surf, rect, (23, 22, 20))


# ── Card: SETTINGS (cream style, matches screenshot 2) ────────────────────────

def _draw_settings(surf, rect):
    """Cream card with 'Settings' in circuit-wire aesthetic."""
    pygame.draw.rect(surf, CREAM, rect)
    _scanlines(surf, rect, SCAN)

    # Inner border
    inner = rect.inflate(-10, -10)
    pygame.draw.rect(surf, MID, inner, 1)

    # Draw "SETTINGS" in large bold, then overlay decorative wire nodes
    try:
        f = pygame.font.SysFont('Helvetica', 24, bold=True)
        f_sm = pygame.font.SysFont('Helvetica', 12, bold=False)
    except Exception:
        f = pygame.font.SysFont(None, 24, bold=True)
        f_sm = pygame.font.SysFont(None, 12)

    t = f.render("SETTINGS", True, DARK)
    tx = rect.centerx - t.get_width() // 2
    ty = rect.centery - t.get_height() // 2
    surf.blit(t, (tx, ty))

    # Circuit-wire decorative nodes (circles at letter-like positions)
    nodes = [
        (tx - 6,               ty + t.get_height() // 2),
        (tx + t.get_width() + 6, ty + t.get_height() // 2),
        (tx + t.get_width() // 4,   ty - 8),
        (tx + t.get_width() * 3 // 4, ty + t.get_height() + 6),
    ]
    for nx, ny in nodes:
        pygame.draw.circle(surf, DARK, (nx, ny), 4, 2)
        pygame.draw.circle(surf, DARK, (nx, ny), 7, 1)

    # Thin connecting wires from text corners to nodes
    pygame.draw.line(surf, MID, (tx, ty), nodes[0], 1)
    pygame.draw.line(surf, MID, (tx + t.get_width(), ty), nodes[1], 1)


# ── Card definitions ───────────────────────────────────────────────────────────

CARDS = [
    {'label': 'GAME LIBRARY', 'draw': _draw_game_library, 'dest': config.SCENE_GAME_LIST},
    {'label': 'SETTINGS',     'draw': _draw_settings,     'dest': config.SCENE_SETTINGS},
]


class SystemMenuScene(Scene):

    def on_enter(self):
        self._idx     = 0
        self._anim    = 0.0
        self._dir     = 0
        self._crank   = 0.0
        self._prev    = {'left': False, 'right': False}

        def f(size, bold=True):
            return pygame.font.SysFont('Helvetica', size, bold=bold)

        self.fonts = {
            'header': f(11),
            'tiny':   f(9, bold=False),
        }

    def _pressed(self, key):
        now  = getattr(self.inp, key)
        prev = self._prev[key]
        self._prev[key] = now
        return now and not prev

    def _nav(self, d):
        n = len(CARDS)
        self._idx = (self._idx + d) % n
        self._dir = d
        self._anim = 1.0

    def update(self, dt):
        if self._pressed('right'): self._nav(1)
        if self._pressed('left'):  self._nav(-1)

        self._crank += self.inp.crank_delta
        while self._crank >= 45: self._nav(1);  self._crank -= 45
        while self._crank <= -45: self._nav(-1); self._crank += 45

        self._anim = max(0.0, self._anim - dt * 10)

        if self.inp.a_pressed:
            self.manager.go_to(CARDS[self._idx]['dest'], transition=True)

        if self.inp.b_pressed or self.inp.menu_pressed:
            self.manager.go_to(config.SCENE_HOME, transition=True)

    def draw(self):
        surf = self.display.surface
        surf.fill(DARK)

        draw_pd_header(surf, "SYSTEM", self.fonts)

        # Card area
        slide = int(self._anim * self._dir * W * 0.12)
        card_rect = pygame.Rect(6 - slide, CONTENT_Y + 4, W - 12, CONTENT_H)
        CARDS[self._idx]['draw'](surf, card_rect)

        # Position dots
        n = len(CARDS)
        ox = W // 2 - (n - 1) * 10 // 2
        for i in range(n):
            col = CREAM if i == self._idx else MID
            pygame.draw.circle(surf, col, (ox + i * 10, H - 4), 2 if i == self._idx else 1)

        # Thin status strip at bottom
        pygame.draw.rect(surf, CREAM, (0, H - 6, W, 6))
