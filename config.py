# Simulator Configuration

# Virtual device resolution (matches real hardware)
SCREEN_W = 320
SCREEN_H = 240

# Display scale — window will be SCREEN_W*SCALE x SCREEN_H*SCALE
SCALE = 3

# Window dimensions
WIN_W = SCREEN_W * SCALE
WIN_H = SCREEN_H * SCALE

# Frame rate
FPS = 30

# Legacy palette (kept for game scenes)
BLACK  = (0, 0, 0)
WHITE  = (255, 255, 255)
GRAY   = (40, 40, 40)
ACCENT = (255, 200, 50)

# ── Playdate 1-bit Memory LCD palette ─────────────────────────────────────────
# Simulates the warm paper-like appearance of the Sharp Memory LCD display.
PD_DARK  = (28,  27,  25)   # "black" — very dark brownish
PD_CREAM = (198, 189, 167)  # "white" — warm cream LCD surface
PD_SCAN  = (170, 162, 143)  # scanline stripe on cream areas
PD_LINE  = (23,  22,  20)   # scanline stripe on dark areas
PD_MID   = (95,  91,  81)   # mid-tone for decorative elements

# Mutable global — quick menu saves screenshot here before switching scenes
quick_menu_bg = None

# Crank sensitivity (degrees per mouse scroll tick)
CRANK_DEGREES_PER_TICK = 15

# Tilt sensitivity (units per key hold)
TILT_SPEED = 2.0
TILT_MAX   = 90.0

# Input key mappings (can be changed here)
import pygame
KEY_UP    = pygame.K_UP
KEY_DOWN  = pygame.K_DOWN
KEY_LEFT  = pygame.K_LEFT
KEY_RIGHT = pygame.K_RIGHT
KEY_A     = pygame.K_z
KEY_B     = pygame.K_x
KEY_MENU  = pygame.K_ESCAPE
# Hold SHIFT + arrow keys = tilt simulation

# Game/scene identifiers
SCENE_BOOT      = "boot"
SCENE_HOME      = "home"        # 4-tile Playdate launcher grid
SCENE_GAME_LIST = "game_list"   # scrolling game card list
SCENE_SYSTEM    = "system_menu" # system sub-menu (Game Library / Settings)
SCENE_SETTINGS  = "settings"
SCENE_QUICK     = "quick_menu"  # in-game quick menu overlay
SCENE_ROOTBEAR  = "rootbear"    # RootBear — precision pouring game
SCENE_SABER     = "saber"       # Lightsaber Duel — crank-angle parry game
SCENE_FORCE     = "force"       # Force Slash — tilt+crank space shooter
SCENE_POMODORO  = "pomodoro"   # Pomodoro Timer — crank to set duration
