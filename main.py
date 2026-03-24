"""
Nike Handheld Simulator — 320×240 @ 3× scale
Playdate-clone UI. No games loaded yet — fresh start.

Controls:
  Arrow keys   D-pad    |  Z = A button   X = B button
  Mouse scroll Crank    |  ESC = Menu
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import pygame
import config
from engine.display       import Display
from engine.input         import InputState
from engine.scene_manager import SceneManager

from scenes.boot        import BootScene
from scenes.home        import HomeScene
from scenes.game_list   import GameListScene
from scenes.system_menu import SystemMenuScene
from scenes.quick_menu  import QuickMenuScene
from scenes.placeholder import PlaceholderScene, SettingsScene
from scenes.rootbear    import RootBearScene
from scenes.saber       import SaberScene
from scenes.force       import ForceScene
from scenes.pomodoro    import PomodoroScene


def main():
    pygame.init()
    pygame.display.set_caption("Nike Handheld  |  320×240  |  Playdate UI")
    window = pygame.display.set_mode((config.WIN_W, config.WIN_H))
    clock  = pygame.time.Clock()
    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

    display = Display(window)
    inp     = InputState()
    manager = SceneManager(display, inp, window=window)

    manager.register(config.SCENE_BOOT,      BootScene)
    manager.register(config.SCENE_HOME,      HomeScene)
    manager.register(config.SCENE_GAME_LIST, GameListScene)
    manager.register(config.SCENE_SYSTEM,    SystemMenuScene)
    manager.register(config.SCENE_QUICK,     QuickMenuScene)
    manager.register(config.SCENE_SETTINGS,  SettingsScene)
    manager.register(config.SCENE_ROOTBEAR,  RootBearScene)
    manager.register(config.SCENE_SABER,     SaberScene)
    manager.register(config.SCENE_FORCE,     ForceScene)
    manager.register(config.SCENE_POMODORO,  PomodoroScene)

    manager.go_to(config.SCENE_BOOT)

    hud_font = pygame.font.SysFont("monospace", 11)
    running  = True

    while running:
        dt     = clock.tick(config.FPS) / 1000.0
        events = pygame.event.get()
        for ev in events:
            if ev.type == pygame.QUIT: running = False
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_q and (pygame.key.get_mods() & pygame.KMOD_META):
                    running = False

        inp.update(events)
        manager.update(dt)
        display.clear(config.PD_DARK)
        manager.draw()
        display.present()
        _hud(window, hud_font, inp, clock)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


def _hud(window, font, inp, clock):
    fps   = clock.get_fps()
    lines = [
        f"FPS:{fps:4.0f}  Crank:{inp.crank_angle:5.1f}°",
        "Arrows=D-pad  Z=A  X=B  Scroll=Crank  ESC=Menu",
    ]
    pad = 4
    y   = config.WIN_H - len(lines)*14 - pad
    window.fill((15,14,12), (0, config.WIN_H-len(lines)*14-pad*2, config.WIN_W, len(lines)*14+pad*2))
    for line in lines:
        s = font.render(line, True, (140,132,118))
        window.blit(s, (pad, y)); y += 14


if __name__ == "__main__":
    main()
