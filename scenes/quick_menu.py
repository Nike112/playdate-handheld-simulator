"""
Quick Menu — Playdate-style slide-in menu overlay.
Shows dithered background screenshot on left half.
Right half: volume, view-as, settings, screenshot, time, battery.
B / Menu button to close. A to select item.
"""
import pygame
import time
from engine.scene_manager import Scene
import config

DARK  = config.PD_DARK
CREAM = config.PD_CREAM
SCAN  = config.PD_SCAN
MID   = config.PD_MID

W, H = config.SCREEN_W, config.SCREEN_H

PANEL_W    = W // 2 + 10   # right panel width
PANEL_X    = W - PANEL_W
SLIDE_SPD  = 12.0          # panel slide-in speed

ITEMS = [
    {'label': 'view as',   'right': 'cards',  'type': 'toggle'},
    {'label': 'volume',    'right': None,      'type': 'volume'},
    {'label': 'settings',  'right': None,      'type': 'action', 'dest': config.SCENE_SETTINGS},
    {'label': 'screenshot','right': None,      'type': 'action'},
]


def _dither_blit(surf, src, dst_rect):
    """Blit src onto surf at dst_rect with a checkerboard dither (50% opacity)."""
    region = src.subsurface(dst_rect).copy() if src else None
    if region is None:
        pygame.draw.rect(surf, DARK, dst_rect)
        return
    # Scale region to dst_rect if needed
    scaled = pygame.transform.scale(region, (dst_rect.w, dst_rect.h))
    # Draw every other pixel (checkerboard)
    for y in range(dst_rect.h):
        for x in range(dst_rect.w):
            if (x + y) % 2 == 0:
                surf.set_at((dst_rect.x + x, dst_rect.y + y),
                            scaled.get_at((x, y)))


def _scanlines(surf, rect, color):
    for y in range(rect.top, rect.bottom, 2):
        pygame.draw.line(surf, color, (rect.left, y), (rect.right - 1, y))


class QuickMenuScene(Scene):

    def on_enter(self):
        # Capture background from saved screenshot
        self._bg     = config.quick_menu_bg
        self._slide  = float(PANEL_W)  # starts fully off-screen right
        self._vol    = 8               # 0-10
        self._idx    = 1               # start on volume
        self._prev   = {'up': False, 'down': False, 'left': False, 'right': False}

        def f(size, bold=True):
            return pygame.font.SysFont('Helvetica', size, bold=bold)

        self.fonts = {
            'item':   f(13),
            'header': f(10),
            'tiny':   f(9, bold=False),
            'time':   f(12),
        }

    def _pressed(self, key):
        now  = getattr(self.inp, key)
        prev = self._prev[key]
        self._prev[key] = now
        return now and not prev

    def update(self, dt):
        # Slide in
        self._slide = max(0.0, self._slide - dt * PANEL_W * SLIDE_SPD)

        up   = self._pressed('up')
        down = self._pressed('down')
        left = self._pressed('left')
        right= self._pressed('right')

        if up:   self._idx = max(0, self._idx - 1)
        if down: self._idx = min(len(ITEMS) - 1, self._idx + 1)

        item = ITEMS[self._idx]
        if item['type'] == 'volume':
            if right: self._vol = min(10, self._vol + 1)
            if left:  self._vol = max(0,  self._vol - 1)

        if self.inp.a_pressed:
            if item['type'] == 'action' and item.get('dest'):
                self.manager.go_to(item['dest'], transition=True)
            elif item['type'] == 'toggle':
                pass  # toggle view (no-op for now)

        if self.inp.b_pressed or self.inp.menu_pressed:
            self.manager.go_to(config.SCENE_HOME, transition=False)

    def draw(self):
        surf = self.display.surface

        # ── Left half: dithered background screenshot ──────────────────────────
        left_w = int(PANEL_X + self._slide)
        left_rect = pygame.Rect(0, 0, left_w, H)

        if self._bg:
            # Draw background, then overlay checkerboard dither
            surf.blit(self._bg, (0, 0))
            # Dither overlay: draw dark pixels in checkerboard pattern
            dither_ov = pygame.Surface((left_w, H), pygame.SRCALPHA)
            for y in range(H):
                for x in range(left_w):
                    if (x + y) % 2 == 0:
                        dither_ov.set_at((x, y), (28, 27, 25, 180))
            surf.blit(dither_ov, (0, 0))
        else:
            surf.fill(DARK, left_rect)

        # ── Right panel ────────────────────────────────────────────────────────
        px = int(PANEL_X + self._slide)
        panel_rect = pygame.Rect(px, 0, PANEL_W, H)
        pygame.draw.rect(surf, CREAM, panel_rect)
        _scanlines(surf, panel_rect, SCAN)

        # Thin left border on panel
        pygame.draw.line(surf, MID, (px, 0), (px, H - 1), 1)

        # ── "view as | cards" header ───────────────────────────────────────────
        head_h = 18
        hf = self.fonts['header']
        t_va = hf.render("view as", True, DARK)
        t_cd = hf.render("cards",   True, DARK)
        surf.blit(t_va, (px + 8, 4))
        surf.blit(t_cd, (px + PANEL_W - t_cd.get_width() - 8, 4))

        # Separator below header
        pygame.draw.line(surf, MID, (px, head_h), (W - 1, head_h), 1)

        # ── Menu items ─────────────────────────────────────────────────────────
        item_h = 22
        iy = head_h + 2
        f  = self.fonts['item']
        fh = self.fonts['header']

        for i, item in enumerate(ITEMS):
            sel = (i == self._idx)
            row_rect = pygame.Rect(px, iy, PANEL_W, item_h)

            if sel:
                pygame.draw.rect(surf, DARK, row_rect)
                fg = CREAM
            else:
                fg = DARK

            label = f.render(item['label'], True, fg)
            surf.blit(label, (px + 8, iy + (item_h - label.get_height()) // 2))

            if item['type'] == 'volume':
                # Draw signal-bar style volume indicator
                bx = px + PANEL_W - 60
                by = iy + 5
                for b in range(10):
                    bh = 2 + b * 1
                    bc = (CREAM if b < self._vol else MID) if sel else \
                         (DARK  if b < self._vol else (180, 172, 152))
                    pygame.draw.rect(surf, bc, (bx + b * 5, by + (12 - bh), 4, bh))
            elif item.get('right'):
                rt = fh.render(item['right'], True, fg)
                surf.blit(rt, (px + PANEL_W - rt.get_width() - 8,
                               iy + (item_h - rt.get_height()) // 2))

            iy += item_h

        # ── Bottom: time + battery ─────────────────────────────────────────────
        pygame.draw.line(surf, MID, (px, H - 26), (W - 1, H - 26), 1)

        # Clock
        now_str = time.strftime("%-I:%M")
        t_time = self.fonts['time'].render(now_str, True, DARK)
        surf.blit(t_time, (px + 8, H - 20))

        # Battery icon
        batt_x = W - 24
        batt_y = H - 19
        pygame.draw.rect(surf, DARK, (batt_x, batt_y, 16, 10), 2)
        pygame.draw.rect(surf, DARK, (batt_x + 16, batt_y + 3, 3, 4))
        pygame.draw.rect(surf, DARK, (batt_x + 2, batt_y + 2, 10, 6))  # full charge
