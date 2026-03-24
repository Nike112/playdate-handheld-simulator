"""
Placeholder scene + Playdate-styled Settings scene.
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


def _scanlines(surf, rect, color):
    for y in range(rect.top, rect.bottom, 2):
        pygame.draw.line(surf, color, (rect.left, y), (rect.right - 1, y))


class PlaceholderScene(Scene):
    def __init__(self, manager, label="???"):
        super().__init__(manager)
        self._label = label

    def on_enter(self):
        self._font = pygame.font.SysFont('Helvetica', 14, bold=True)

    def update(self, dt):
        if self.inp.menu_pressed or self.inp.b_pressed:
            self.manager.go_to(config.SCENE_HOME)

    def draw(self):
        surf = self.display.surface
        surf.fill(DARK)
        msg = self._font.render(self._label, True, CREAM)
        surf.blit(msg, msg.get_rect(center=(W // 2, H // 2)))
        # thin scanlines for texture
        _scanlines(surf, surf.get_rect(), config.PD_LINE)


class SettingsScene(Scene):
    """Playdate-styled Settings screen (matches screenshot 2)."""

    # Setting items
    ITEMS = [
        {'label': 'Wifi',          'value': 'On'},
        {'label': 'Sound',         'value': 'On'},
        {'label': 'Auto-lock',     'value': '5 min'},
        {'label': 'Mirror screen', 'value': 'Off'},
        {'label': 'Date & Time',   'value': ''},
        {'label': 'About',         'value': ''},
    ]

    def on_enter(self):
        self._idx      = 0
        self._scroll   = 0.0
        self._prev     = {'up': False, 'down': False}

        def f(size, bold=True):
            return pygame.font.SysFont('Helvetica', size, bold=bold)

        self.fonts = {
            'header':  f(11),
            'tiny':    f(9, bold=False),
            'title':   f(22),
            'item':    f(12),
            'value':   f(12, bold=False),
        }

    def _pressed(self, key):
        now = getattr(self.inp, key)
        prev = self._prev.get(key, False)
        self._prev[key] = now
        return now and not prev

    def update(self, dt):
        if self._pressed('down'):
            self._idx = min(len(self.ITEMS) - 1, self._idx + 1)
        if self._pressed('up'):
            self._idx = max(0, self._idx - 1)

        target_scroll = self._idx * 20.0
        self._scroll += (target_scroll - self._scroll) * min(dt * 14, 1.0)

        if self.inp.b_pressed or self.inp.menu_pressed:
            self.manager.go_to(config.SCENE_SYSTEM, transition=True)

    def draw(self):
        surf = self.display.surface
        surf.fill(DARK)

        # ── Header ────────────────────────────────────────────────────────────
        HEADER_H = 20
        pygame.draw.rect(surf, DARK, (0, 0, W, HEADER_H))

        bx, by = 11, HEADER_H // 2
        pygame.draw.circle(surf, CREAM, (bx, by), 6, 1)
        bt = self.fonts['tiny'].render("B", True, CREAM)
        surf.blit(bt, bt.get_rect(center=(bx, by)))
        gx, gy = 24, by - 3
        for r in range(2):
            for c in range(2):
                pygame.draw.rect(surf, CREAM, (gx + c * 5, gy + r * 5, 3, 3))

        t_hd = self.fonts['header'].render("SYSTEM", True, CREAM)
        surf.blit(t_hd, t_hd.get_rect(center=(W // 2, HEADER_H // 2)))

        # ── Content area (cream, Playdate settings look) ───────────────────────
        content_rect = pygame.Rect(6, HEADER_H + 4, W - 12, H - HEADER_H - 10)
        pygame.draw.rect(surf, CREAM, content_rect)
        _scanlines(surf, content_rect, SCAN)
        pygame.draw.rect(surf, MID, content_rect, 1)

        # "Settings" title (wire/circuit style approximation)
        t_title = self.fonts['title'].render("Settings", True, DARK)
        tx = content_rect.left + 10
        ty = content_rect.top + 8
        surf.blit(t_title, (tx, ty))

        # Wire-node decorations around title
        nodes = [
            (tx - 5,                            ty + t_title.get_height() // 2),
            (tx + t_title.get_width() + 5,      ty + t_title.get_height() // 2),
            (tx + t_title.get_width() // 3,     ty - 5),
            (tx + t_title.get_width() * 2 // 3, ty + t_title.get_height() + 4),
        ]
        for nx, ny in nodes:
            if content_rect.collidepoint(nx, ny):
                pygame.draw.circle(surf, DARK, (nx, ny), 4, 2)
                pygame.draw.circle(surf, DARK, (nx, ny), 7, 1)

        # Separator after title
        sep_y = ty + t_title.get_height() + 8
        pygame.draw.line(surf, MID, (content_rect.left + 4, sep_y),
                         (content_rect.right - 4, sep_y), 1)

        # Setting rows
        item_h = 18
        clip = pygame.Rect(content_rect.left, sep_y + 2,
                           content_rect.w, content_rect.bottom - sep_y - 4)
        surf.set_clip(clip)

        for i, item in enumerate(self.ITEMS):
            iy = int(sep_y + 4 + i * item_h - self._scroll)
            if iy + item_h < clip.top or iy > clip.bottom:
                continue

            row = pygame.Rect(content_rect.left + 2, iy, content_rect.w - 4, item_h - 1)
            sel = (i == self._idx)

            if sel:
                pygame.draw.rect(surf, DARK, row, border_radius=2)
                fg = CREAM
            else:
                fg = DARK

            f_i = self.fonts['item']
            f_v = self.fonts['value']
            lbl = f_i.render(item['label'], True, fg)
            surf.blit(lbl, (row.left + 6, iy + (item_h - lbl.get_height()) // 2))

            if item['value']:
                val = f_v.render(item['value'], True, fg)
                surf.blit(val, (row.right - val.get_width() - 6,
                                iy + (item_h - val.get_height()) // 2))

        surf.set_clip(None)

        # Bottom strip
        pygame.draw.rect(surf, (50, 48, 46), (0, H - 4, W, 4))
