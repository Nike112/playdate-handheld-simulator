import pygame
import config


class Display:
    """
    Manages the virtual 320×240 monochrome surface and scales it to the window.
    All game drawing happens on `Display.surface` — call `present()` each frame.
    """

    def __init__(self, window: pygame.Surface):
        self.window  = window
        self.surface = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
        self.surface.fill(config.BLACK)

    def clear(self, color=config.BLACK):
        self.surface.fill(color)

    def present(self):
        """Scale the virtual surface up and blit to the real window."""
        scaled = pygame.transform.scale(
            self.surface,
            (config.WIN_W, config.WIN_H)
        )
        self.window.blit(scaled, (0, 0))
        pygame.display.flip()

    # ── Drawing helpers (all coordinates in virtual 320×240 space) ───────────

    def pixel(self, x, y, color=config.WHITE):
        if 0 <= x < config.SCREEN_W and 0 <= y < config.SCREEN_H:
            self.surface.set_at((int(x), int(y)), color)

    def rect(self, x, y, w, h, color=config.WHITE, filled=True):
        r = pygame.Rect(int(x), int(y), int(w), int(h))
        if filled:
            pygame.draw.rect(self.surface, color, r)
        else:
            pygame.draw.rect(self.surface, color, r, 1)

    def circle(self, cx, cy, r, color=config.WHITE, filled=True):
        if filled:
            pygame.draw.circle(self.surface, color, (int(cx), int(cy)), int(r))
        else:
            pygame.draw.circle(self.surface, color, (int(cx), int(cy)), int(r), 1)

    def line(self, x1, y1, x2, y2, color=config.WHITE, width=1):
        pygame.draw.line(self.surface, color, (int(x1), int(y1)),
                         (int(x2), int(y2)), width)

    def text(self, txt, x, y, size=8, color=config.WHITE, bold=False):
        font = _get_font(size, bold)
        surf = font.render(str(txt), False, color)
        self.surface.blit(surf, (int(x), int(y)))

    def text_centered(self, txt, y, size=8, color=config.WHITE, bold=False):
        font = _get_font(size, bold)
        surf = font.render(str(txt), False, color)
        x = (config.SCREEN_W - surf.get_width()) // 2
        self.surface.blit(surf, (x, int(y)))

    def dither_rect(self, x, y, w, h, density=0.5):
        """Fill a rect with a checkerboard dither pattern (simulates grey)."""
        import random
        for row in range(int(h)):
            for col in range(int(w)):
                if random.random() < density:
                    self.pixel(int(x) + col, int(y) + row, config.WHITE)

    def checkerboard(self, x, y, w, h):
        """50% grey via strict checkerboard."""
        for row in range(int(h)):
            for col in range(int(w)):
                if (row + col) % 2 == 0:
                    self.pixel(int(x) + col, int(y) + row, config.WHITE)

    def blit(self, surf, x, y):
        self.surface.blit(surf, (int(x), int(y)))


# ── Font cache ────────────────────────────────────────────────────────────────

_font_cache: dict = {}


def _get_font(size: int, bold: bool = False) -> pygame.font.Font:
    key = (size, bold)
    if key not in _font_cache:
        _font_cache[key] = pygame.font.SysFont("monospace", size, bold=bold)
    return _font_cache[key]
