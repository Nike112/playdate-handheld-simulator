"""
Boot scene — plays BootAnimation.mp4 in full color with audio.
Last 1.5s: zooms into the galaxy vortex + fades to black → home screen instantly.
"""
import os
import pygame
import config
from engine.scene_manager import Scene

_BOOT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                          "assets", "sprites", "boot")

FPS          = 30
ZOOM_START   = 1.5   # seconds before end to begin zoom
ZOOM_SPEED   = 3.5   # how fast to zoom in (higher = faster)
FADE_START   = 0.8   # seconds before end to start fade to black


def _find_frames() -> list[str]:
    if not os.path.isdir(_BOOT_DIR):
        return []
    return sorted(
        os.path.join(_BOOT_DIR, f)
        for f in os.listdir(_BOOT_DIR)
        if f.startswith("video") and f.endswith(".png")
    )


class BootScene(Scene):

    def on_enter(self):
        self.t         = 0.0
        self.frame_idx = 0
        self._overlay  = pygame.Surface((config.WIN_W, config.WIN_H))
        self._overlay.fill((0, 0, 0))
        self._gone     = False

        paths = _find_frames()
        print(f"[boot] Loading {len(paths)} frames...")
        self.frames = []
        for p in paths:
            raw  = pygame.image.load(p).convert()
            surf = pygame.transform.scale(raw, (config.WIN_W, config.WIN_H))
            self.frames.append(surf)
        self.duration = len(self.frames) / FPS
        print(f"[boot] {len(self.frames)} frames, {self.duration:.1f}s")

        audio = os.path.join(_BOOT_DIR, "boot_audio.wav")
        if os.path.exists(audio):
            pygame.mixer.music.load(audio)
            pygame.mixer.music.play()

    def on_exit(self):
        pygame.mixer.music.stop()

    def update(self, dt):
        if self._gone:
            return
        self.t        += dt
        self.frame_idx = int(self.t * FPS)
        time_left      = self.duration - self.t

        # Switch to home the moment fade is complete
        if time_left <= 0.05:
            self._gone = True
            self.manager.go_to(config.SCENE_HOME, transition=False)

    def draw(self):
        win       = self.manager.window
        idx       = min(self.frame_idx, len(self.frames) - 1)
        frame     = self.frames[idx]
        time_left = self.duration - self.t

        # ── Zoom into galaxy vortex (center of frame) ─────────────────────────
        if time_left < ZOOM_START:
            zoom_p = 1.0 - (time_left / ZOOM_START)   # 0 → 1
            scale  = 1.0 + zoom_p * ZOOM_SPEED

            new_w  = int(config.WIN_W * scale)
            new_h  = int(config.WIN_H * scale)
            zoomed = pygame.transform.scale(frame, (new_w, new_h))

            # Keep center of screen fixed (zoom toward center)
            ox = (config.WIN_W - new_w) // 2
            oy = (config.WIN_H - new_h) // 2
            win.blit(zoomed, (ox, oy))
        else:
            win.blit(frame, (0, 0))

        # ── Fade to black ─────────────────────────────────────────────────────
        if time_left < FADE_START:
            alpha = int(255 * (1.0 - (time_left / FADE_START)))
            alpha = max(0, min(255, alpha))
            self._overlay.set_alpha(alpha)
            win.blit(self._overlay, (0, 0))

        # Mirror to virtual surface
        small = pygame.transform.scale(win, (config.SCREEN_W, config.SCREEN_H))
        self.display.surface.blit(small, (0, 0))
