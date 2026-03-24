import pygame
import config


class Scene:
    """Base class for all scenes."""

    def __init__(self, manager):
        self.manager = manager

    @property
    def display(self):
        return self.manager.display

    @property
    def inp(self):
        return self.manager.inp

    @property
    def window(self):
        return self.manager.window

    def on_enter(self):
        """Called once when this scene becomes active."""

    def on_exit(self):
        """Called once when this scene is replaced."""

    def update(self, dt: float):
        """Update logic. dt = seconds since last frame."""

    def draw(self):
        """Draw to display.surface."""


class Transition:
    """Iris-wipe transition between scenes."""

    OPEN  = "open"   # circle grows from centre (new scene appears)
    CLOSE = "close"  # circle shrinks to centre (old scene disappears)

    def __init__(self, direction, duration=0.3, callback=None):
        self.direction = direction
        self.duration  = duration
        self.callback  = callback
        self.elapsed   = 0.0
        self.done      = False

    def update(self, dt):
        self.elapsed = min(self.elapsed + dt, self.duration)
        if self.elapsed >= self.duration:
            self.done = True
            if self.callback:
                self.callback()

    def draw(self, surface):
        progress = self.elapsed / self.duration
        cx = config.SCREEN_W // 2
        cy = config.SCREEN_H // 2
        max_r = int((config.SCREEN_W**2 + config.SCREEN_H**2) ** 0.5) // 2 + 2

        if self.direction == self.OPEN:
            r = int(max_r * progress)
            # Black overlay with growing white circle cut-out achieved by
            # drawing a black rect then punching a circle hole via a mask
            overlay = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
            overlay.fill(config.BLACK)
            pygame.draw.circle(overlay, (1, 1, 1), (cx, cy), r)
            overlay.set_colorkey((1, 1, 1))
            surface.blit(overlay, (0, 0))
        else:  # CLOSE
            r = int(max_r * (1.0 - progress))
            overlay = pygame.Surface((config.SCREEN_W, config.SCREEN_H))
            overlay.fill(config.BLACK)
            pygame.draw.circle(overlay, (1, 1, 1), (cx, cy), r)
            overlay.set_colorkey((1, 1, 1))
            surface.blit(overlay, (0, 0))


class SceneManager:
    """
    Manages scene stack and transitions.
    Usage:
        manager.go_to(SCENE_HOME)            # immediate switch
        manager.go_to(SCENE_HOME, transition=True)  # with iris wipe
    """

    def __init__(self, display, inp, window=None):
        self.display    = display
        self.inp        = inp
        self.window     = window
        self._scenes    = {}          # registered scene factories
        self._current   = None        # active Scene instance
        self._transition = None       # active Transition or None
        self._next_scene_id = None    # queued after close transition

    def register(self, scene_id: str, scene_class):
        self._scenes[scene_id] = scene_class

    def go_to(self, scene_id: str, transition: bool = False):
        if transition and self._current is not None:
            # Close current, then open new
            self._next_scene_id = scene_id
            self._transition = Transition(
                Transition.CLOSE, duration=0.25,
                callback=self._on_close_done
            )
        else:
            self._switch(scene_id)

    def _on_close_done(self):
        self._switch(self._next_scene_id)
        self._transition = Transition(Transition.OPEN, duration=0.25)

    def _switch(self, scene_id: str):
        if self._current:
            self._current.on_exit()
        cls = self._scenes[scene_id]
        self._current = cls(self)
        self._current.on_enter()

    def update(self, dt: float):
        if self._current:
            self._current.update(dt)
        if self._transition:
            self._transition.update(dt)
            if self._transition.done and self._transition.direction == Transition.OPEN:
                self._transition = None

    def draw(self):
        if self._current:
            self._current.draw()
        if self._transition:
            self._transition.draw(self.display.surface)
