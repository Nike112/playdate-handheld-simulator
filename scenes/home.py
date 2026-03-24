"""
Home screen — Playdate-style 4-tile launcher grid.
Tiles: ALL GAMES, ALPHABETICAL, RECENTLY PLAYED, SYSTEM
Navigation: D-pad / crank.  A = select.  Menu = quick menu.
"""
import pygame
import math
from engine.scene_manager import Scene
import config

# ── Colour aliases ─────────────────────────────────────────────────────────────
DARK  = config.PD_DARK
CREAM = config.PD_CREAM
SCAN  = config.PD_SCAN
MID   = config.PD_MID

# ── Layout ─────────────────────────────────────────────────────────────────────
W, H    = config.SCREEN_W, config.SCREEN_H
MARGIN  = 5
GAP     = 4
BTN_H   = 22

# Tile dimensions — 2 cols × 2 rows + button row at bottom
TW = (W - 2 * MARGIN - GAP) // 2          # 153
TH = (H - 2 * MARGIN - GAP - GAP - BTN_H) // 2  # 100

# Tile indices: row-major order
IDX_ALL    = 0   # row 0 col 0
IDX_ALPHA  = 1   # row 0 col 1
IDX_SYSTEM = 2   # row 1 col 0
IDX_RECENT = 3   # row 1 col 1
IDX_EDIT   = 4   # Edit Folders button

TILE_DEST = {
    IDX_ALL:    config.SCENE_GAME_LIST,
    IDX_ALPHA:  config.SCENE_GAME_LIST,
    IDX_RECENT: config.SCENE_GAME_LIST,
    IDX_SYSTEM: config.SCENE_SYSTEM,
}


def _tile_rect(idx):
    row, col = divmod(idx, 2)
    return pygame.Rect(
        MARGIN + col * (TW + GAP),
        MARGIN + row * (TH + GAP),
        TW, TH
    )


def _btn_rect():
    by = MARGIN + 2 * TH + 2 * GAP
    return pygame.Rect(MARGIN, by, W - 2 * MARGIN, BTN_H)


# ── Scanline helpers ───────────────────────────────────────────────────────────

def _scanlines(surf, rect, color):
    """Draw horizontal scanlines every 2 px in given colour over rect."""
    x0, x1 = rect.left, rect.right - 1
    for y in range(rect.top, rect.bottom, 2):
        pygame.draw.line(surf, color, (x0, y), (x1, y))


# ── Tile drawers ───────────────────────────────────────────────────────────────

def _draw_tile_all_games(surf, r, fonts, sel):
    # Dark background
    pygame.draw.rect(surf, DARK, r)

    # Decorative vertical stripes on left/right edges (like the Playdate column art)
    bar_w = 16
    stripes = [(32, 31, 29), (38, 37, 35), (28, 27, 25), (44, 43, 40), (34, 33, 31)]
    for i, col in enumerate(stripes):
        pygame.draw.line(surf, col, (r.left + i * 3, r.top), (r.left + i * 3, r.bottom - 1), 2)
        pygame.draw.line(surf, col, (r.right - i * 3 - 1, r.top), (r.right - i * 3 - 1, r.bottom - 1), 2)

    # Horizontal decorative dots at top/bottom
    dot_col = (55, 53, 50)
    for dot_y in (r.top + 5, r.bottom - 6):
        for dx in range(bar_w + 4, r.w - bar_w - 4, 5):
            pygame.draw.circle(surf, dot_col, (r.left + dx, dot_y), 1)

    # Main text
    f = fonts['tile_lg']
    t1 = f.render("ALL",   True, CREAM)
    t2 = f.render("GAMES", True, CREAM)
    cx = r.centerx
    surf.blit(t1, t1.get_rect(center=(cx, r.top + r.h // 3)))
    surf.blit(t2, t2.get_rect(center=(cx, r.top + r.h * 2 // 3 + 2)))

    # Scanlines over everything (lines through the cream text = Playdate look)
    _scanlines(surf, r, config.PD_LINE)

    # Selection border in cream
    if sel:
        pygame.draw.rect(surf, CREAM, r, 2)


def _draw_tile_alpha(surf, r, fonts, sel):
    pygame.draw.rect(surf, CREAM, r)
    _scanlines(surf, r, SCAN)

    cx = r.centerx
    y = r.top + 8
    for text, font_key in [("A", 'tile_xl'), ("LPHA", 'tile_md'), ("BETICAL", 'tile_sm')]:
        t = fonts[font_key].render(text, True, DARK)
        surf.blit(t, t.get_rect(centerx=cx, top=y))
        y += t.get_height() - 1

    if sel:
        pygame.draw.rect(surf, DARK, r, 2)


def _draw_tile_system(surf, r, fonts, sel):
    pygame.draw.rect(surf, CREAM, r)
    _scanlines(surf, r, SCAN)

    # Gear-tooth decorations on top and bottom edges
    tooth_color = (140, 132, 115)
    for ty in (r.top + 4, r.bottom - 6):
        for tx in range(r.left + 6, r.right - 6, 8):
            pygame.draw.rect(surf, tooth_color, (tx, ty, 5, 3))

    # Decorative circle gear at corners
    for cx_g, cy_g in [(r.left + 12, r.centery), (r.right - 12, r.centery)]:
        pygame.draw.circle(surf, tooth_color, (cx_g, cy_g), 7, 1)
        for a in range(0, 360, 45):
            ang = math.radians(a)
            x1 = cx_g + int(6 * math.cos(ang)); y1 = cy_g + int(6 * math.sin(ang))
            x2 = cx_g + int(9 * math.cos(ang)); y2 = cy_g + int(9 * math.sin(ang))
            pygame.draw.line(surf, tooth_color, (x1, y1), (x2, y2), 1)

    t = fonts['tile_lg'].render("SYSTEM", True, DARK)
    surf.blit(t, t.get_rect(center=r.center))

    if sel:
        pygame.draw.rect(surf, DARK, r, 2)


def _draw_tile_recent(surf, r, fonts, sel):
    pygame.draw.rect(surf, CREAM, r)
    _scanlines(surf, r, SCAN)

    # Clock face
    cx, cy = r.centerx, r.centery + 8
    rad = min(TW, TH) // 4
    pygame.draw.circle(surf, DARK, (cx, cy), rad, 2)
    for i in range(12):
        ang = math.radians(i * 30 - 90)
        ri = rad - (5 if i % 3 == 0 else 3)
        pygame.draw.line(surf, DARK,
                         (cx + int(ri * math.cos(ang)), cy + int(ri * math.sin(ang))),
                         (cx + int(rad * math.cos(ang)), cy + int(rad * math.sin(ang))), 1)

    # Clock hands (10:10 pose)
    for ang_deg, ratio in [(-60, 0.55), (60, 0.68)]:
        ang = math.radians(ang_deg - 90)
        hx = cx + int(rad * ratio * math.cos(ang))
        hy = cy + int(rad * ratio * math.sin(ang))
        pygame.draw.line(surf, DARK, (cx, cy), (hx, hy), 2)

    # Labels
    f = fonts['tile_sm']
    t1 = f.render("RECENTLY", True, DARK)
    surf.blit(t1, t1.get_rect(centerx=r.centerx, top=r.top + 5))
    t2 = f.render("PLAYED", True, DARK)
    surf.blit(t2, t2.get_rect(centerx=r.centerx, bottom=r.bottom - 5))

    if sel:
        pygame.draw.rect(surf, DARK, r, 2)


_DRAWERS = [_draw_tile_all_games, _draw_tile_alpha, _draw_tile_system, _draw_tile_recent]


# ── Scene ──────────────────────────────────────────────────────────────────────

class HomeScene(Scene):

    def on_enter(self):
        self._idx = 0
        self._prev = {'up': False, 'down': False, 'left': False, 'right': False}
        self._crank_acc = 0.0

        def f(size, bold=True):
            return pygame.font.SysFont('Helvetica', size, bold=bold)

        self.fonts = {
            'tile_xl': f(30),
            'tile_lg': f(19),
            'tile_md': f(14),
            'tile_sm': f(10),
            'btn':     f(11),
        }

    def _pressed(self, key):
        now  = getattr(self.inp, key)
        prev = self._prev[key]
        self._prev[key] = now
        return now and not prev

    def update(self, dt):
        up    = self._pressed('up')
        down  = self._pressed('down')
        left  = self._pressed('left')
        right = self._pressed('right')

        idx = self._idx
        if idx < 4:
            row, col = divmod(idx, 2)
            if right and col < 1:    idx += 1
            elif left and col > 0:   idx -= 1
            elif down:
                if row < 1:          idx += 2
                else:                idx  = IDX_EDIT
            elif up and row > 0:     idx -= 2
        else:                        # Edit Folders button
            if up:   idx = IDX_SYSTEM
            if left: idx = IDX_SYSTEM
            if right:idx = IDX_RECENT

        self._idx = idx

        # Crank scrolls through tiles 0-4
        self._crank_acc += self.inp.crank_delta
        while self._crank_acc >= 45:
            self._idx = min(4, self._idx + 1); self._crank_acc -= 45
        while self._crank_acc <= -45:
            self._idx = max(0, self._idx - 1); self._crank_acc += 45

        if self.inp.a_pressed:
            dest = TILE_DEST.get(self._idx)
            if dest:
                self.manager.go_to(dest, transition=True)

        if self.inp.menu_pressed:
            config.quick_menu_bg = self.display.surface.copy()
            self.manager.go_to(config.SCENE_QUICK, transition=False)

    def draw(self):
        surf = self.display.surface

        # Cream background with light global scanlines
        surf.fill(CREAM)
        _scanlines(surf, surf.get_rect(), SCAN)

        # Draw 4 tiles
        for i in range(4):
            _DRAWERS[i](surf, _tile_rect(i), self.fonts, self._idx == i)

        # Edit Folders button
        br  = _btn_rect()
        sel = (self._idx == IDX_EDIT)
        bg  = DARK  if sel else CREAM
        fg  = CREAM if sel else DARK
        pygame.draw.rect(surf, bg,   br, border_radius=10)
        pygame.draw.rect(surf, DARK, br, 2, border_radius=10)
        t = self.fonts['btn'].render("Edit Folders...", True, fg)
        surf.blit(t, t.get_rect(center=br.center))
