import pygame
import config


class InputState:
    """Tracks all input state for one frame."""

    def __init__(self):
        # D-pad — held this frame
        self.up    = False
        self.down  = False
        self.left  = False
        self.right = False

        # Buttons — pressed this frame (single-frame trigger)
        self.a_pressed    = False
        self.b_pressed    = False
        self.menu_pressed = False

        # Buttons — held this frame
        self.a_held = False
        self.b_held = False

        # Crank — continuous angle (0–359) and delta this frame
        self.crank_angle = 0.0
        self.crank_delta = 0.0   # positive = clockwise

        # Tilt — -90 to +90 on each axis
        self.tilt_x = 0.0   # left/right
        self.tilt_y = 0.0   # forward/back

        self._prev_keys = set()

    def update(self, events):
        """Call once per frame with pygame event list."""
        keys = pygame.key.get_pressed()
        shift = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]

        # Reset per-frame states
        self.crank_delta  = 0.0
        self.a_pressed    = False
        self.b_pressed    = False
        self.menu_pressed = False

        # Process events for single-frame presses and crank scroll
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == config.KEY_A:
                    self.a_pressed = True
                elif event.key == config.KEY_B:
                    self.b_pressed = True
                elif event.key == config.KEY_MENU:
                    self.menu_pressed = True

            elif event.type == pygame.MOUSEWHEEL:
                delta = event.y * config.CRANK_DEGREES_PER_TICK
                self.crank_delta  += delta          # accumulate multi-tick frames
                self.crank_angle   = (self.crank_angle + delta) % 360

        # D-pad and tilt (held state)
        if shift:
            # Shift + arrows = tilt simulation
            self.up    = False
            self.down  = False
            self.left  = False
            self.right = False
            if keys[config.KEY_UP]:
                self.tilt_y = max(-config.TILT_MAX,
                                  self.tilt_y - config.TILT_SPEED)
            elif keys[config.KEY_DOWN]:
                self.tilt_y = min(config.TILT_MAX,
                                  self.tilt_y + config.TILT_SPEED)
            else:
                # Drift back to centre
                self.tilt_y *= 0.85
            if keys[config.KEY_LEFT]:
                self.tilt_x = max(-config.TILT_MAX,
                                  self.tilt_x - config.TILT_SPEED)
            elif keys[config.KEY_RIGHT]:
                self.tilt_x = min(config.TILT_MAX,
                                  self.tilt_x + config.TILT_SPEED)
            else:
                self.tilt_x *= 0.85
        else:
            self.up    = bool(keys[config.KEY_UP])
            self.down  = bool(keys[config.KEY_DOWN])
            self.left  = bool(keys[config.KEY_LEFT])
            self.right = bool(keys[config.KEY_RIGHT])
            # Tilt drifts to centre when not held
            self.tilt_x *= 0.85
            self.tilt_y *= 0.85

        self.a_held = bool(keys[config.KEY_A])
        self.b_held = bool(keys[config.KEY_B])

    # ── Convenience helpers ───────────────────────────────────────────────────

    @property
    def any_dpad(self):
        return self.up or self.down or self.left or self.right

    @property
    def crank_value_0_1(self):
        """Normalised crank angle 0→1."""
        return self.crank_angle / 360.0

    def crank_int(self, lo, hi):
        """Map crank angle to an integer in [lo, hi]."""
        span = hi - lo
        return lo + int(self.crank_value_0_1 * span) % (span + 1)
