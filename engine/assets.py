"""
Asset loader — loads PNG sprites and converts to 1-bit monochrome.
Falls back to a placeholder rect if file not found (so simulator always runs).

Usage:
    from engine.assets import load_sprite, load_anim
    r2d2 = load_sprite("characters/r2d2.png")
    snoopy_frames = load_anim("characters/snoopy_sleep", frames=4)

Sprite files live in:
    simulator/assets/sprites/<path>

Animation frames follow the pattern:
    snoopy_sleep_000.png
    snoopy_sleep_001.png
    ...
"""
import os
import pygame
import config

_ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "sprites")
_cache: dict = {}


def _to_monochrome(surface: pygame.Surface) -> pygame.Surface:
    """
    Convert any surface to strict 1-bit monochrome.
    Pixels with luminance > 127 become WHITE, rest BLACK.
    Transparent pixels become BLACK.
    """
    out = pygame.Surface((surface.get_width(), surface.get_height()))
    out.fill(config.BLACK)

    src = surface.convert_alpha()
    for y in range(src.get_height()):
        for x in range(src.get_width()):
            r, g, b, a = src.get_at((x, y))
            if a < 128:
                continue   # transparent → black (skip)
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum > 127:
                out.set_at((x, y), config.WHITE)
    return out


def _placeholder(w: int = 16, h: int = 16) -> pygame.Surface:
    """Return a white rectangle outline as a placeholder."""
    surf = pygame.Surface((w, h))
    surf.fill(config.BLACK)
    pygame.draw.rect(surf, config.WHITE, (0, 0, w, h), 1)
    # X cross so it's obvious it's missing
    pygame.draw.line(surf, config.WHITE, (0, 0), (w - 1, h - 1))
    pygame.draw.line(surf, config.WHITE, (w - 1, 0), (0, h - 1))
    return surf


def load_sprite(path: str, scale: int = 1) -> pygame.Surface:
    """
    Load a sprite PNG from assets/sprites/<path>.
    Converts to 1-bit monochrome automatically.
    Returns placeholder if file not found.

    scale: integer upscale (e.g. 2 → doubles pixel size)
    """
    cache_key = (path, scale)
    if cache_key in _cache:
        return _cache[cache_key]

    full_path = os.path.join(_ASSETS_DIR, path)

    if not os.path.exists(full_path):
        print(f"[assets] MISSING: {full_path}")
        surf = _placeholder()
    else:
        raw  = pygame.image.load(full_path).convert_alpha()
        surf = _to_monochrome(raw)

    if scale > 1:
        w, h = surf.get_width() * scale, surf.get_height() * scale
        surf  = pygame.transform.scale(surf, (w, h))

    _cache[cache_key] = surf
    return surf


def load_anim(base_path: str, frames: int, scale: int = 1) -> list:
    """
    Load an animation sequence.
    Looks for: <base_path>_000.png, <base_path>_001.png, ...
    Returns list of Surfaces.
    """
    surfs = []
    for i in range(frames):
        path = f"{base_path}_{i:03d}.png"
        surfs.append(load_sprite(path, scale))
    return surfs


def sprite(path: str, dest_surface: pygame.Surface,
           x: int, y: int, scale: int = 1):
    """Convenience: load and blit a sprite in one call."""
    surf = load_sprite(path, scale)
    dest_surface.blit(surf, (x, y))


def anim_frame(frames: list, t: float, fps: float = 8) -> pygame.Surface:
    """
    Return the correct animation frame for elapsed time t at given fps.
    frames: list of Surfaces from load_anim()
    """
    idx = int(t * fps) % len(frames)
    return frames[idx]
