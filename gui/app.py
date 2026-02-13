"""Main application controller for the chess game.

Manages a single persistent pygame window with state-based screen switching.
"""

import os
import random
import pygame


class LayoutManager:
    """Dynamic layout calculations for resizable window support."""

    MIN_BOARD = 320   # Minimum board size (40px squares)
    MIN_PANEL = 180   # Minimum panel width
    MIN_STATUS = 50   # Status bar height (fixed)

    DEFAULT_BOARD = 640
    DEFAULT_PANEL = 220

    def __init__(self):
        self.win_w = self.DEFAULT_BOARD + self.DEFAULT_PANEL
        self.win_h = self.DEFAULT_BOARD + self.MIN_STATUS
        self._recalculate()

    def resize(self, w, h):
        """Handle window resize, enforcing minimum constraints."""
        self.win_w = max(w, self.MIN_BOARD + self.MIN_PANEL)
        self.win_h = max(h, self.MIN_BOARD + self.MIN_STATUS)
        self._recalculate()
        return self.win_w, self.win_h

    def _recalculate(self):
        """Recalculate all layout values based on current window size."""
        # Board gets priority and must remain square
        available_for_board = min(
            self.win_w - self.MIN_PANEL,
            self.win_h - self.MIN_STATUS
        )
        # Round down to multiple of 8 for clean squares
        self.board_size = (available_for_board // 8) * 8
        self.sq = self.board_size // 8
        self.panel_w = self.win_w - self.board_size
        self.status_h = self.MIN_STATUS

    @property
    def board_rect(self):
        return pygame.Rect(0, 0, self.board_size, self.board_size)

    @property
    def panel_rect(self):
        return pygame.Rect(self.board_size, 0, self.panel_w, self.board_size)

    @property
    def status_rect(self):
        return pygame.Rect(0, self.board_size, self.win_w, self.status_h)


class ProfilePic:
    """Represents a profile picture selection."""

    def __init__(self, gender, row, col):
        self.gender = gender  # 'male' or 'female'
        self.row = row        # 0-10
        self.col = col        # 0-7

    def to_dict(self):
        return {'gender': self.gender, 'row': self.row, 'col': self.col}

    @classmethod
    def from_dict(cls, d):
        if d is None:
            return None
        return cls(d['gender'], d['row'], d['col'])


class ProfilePicManager:
    """Manages loading and extracting profile pictures from sprite sheets."""

    CELL_W = 104   # Width of each face in sprite sheet
    CELL_H = 113   # Height of each face in sprite sheet
    FACE_H = 111   # Actual face height (clip bottom 2px to avoid bleeding)
    COLS = 8       # Columns in sprite sheet
    ROWS = 11      # Rows in sprite sheet

    def __init__(self):
        self.sheets = {}
        self._cache = {}
        self._loaded = False

    def load(self):
        """Load sprite sheets. Call after pygame.init()."""
        if self._loaded:
            return
        img_dir = os.path.join(os.path.dirname(__file__), 'images')
        self.sheets = {
            'male': pygame.image.load(
                os.path.join(img_dir, 'chars_male.png')
            ).convert_alpha(),
            'female': pygame.image.load(
                os.path.join(img_dir, 'chars_female.png')
            ).convert_alpha(),
        }
        self._loaded = True

    def get_face(self, profile, size=(60, 68)):
        """Extract and scale a face from the sprite sheet."""
        if profile is None:
            return None

        cache_key = (profile.gender, profile.row, profile.col, size)
        if cache_key in self._cache:
            return self._cache[cache_key]

        if not self._loaded:
            self.load()

        sheet = self.sheets[profile.gender]
        x = profile.col * self.CELL_W
        y = profile.row * self.CELL_H

        # Extract subsurface (clip bottom 2px to avoid next row bleeding in)
        face_rect = pygame.Rect(x, y, self.CELL_W, self.FACE_H)
        face = sheet.subsurface(face_rect).copy()

        # Scale to desired size
        scaled = pygame.transform.smoothscale(face, size)
        self._cache[cache_key] = scaled
        return scaled

    def get_random(self):
        """Return a random profile selection."""
        return ProfilePic(
            gender=random.choice(['male', 'female']),
            row=random.randint(0, self.ROWS - 1),
            col=random.randint(0, self.COLS - 1)
        )

    def clear_cache(self):
        """Clear the image cache (call on resize)."""
        self._cache.clear()


class GameApp:
    """Main application controller managing the single game window."""

    # Color palette (shared across screens)
    C_BG = (28, 28, 35)
    C_LIGHT_SQ = (240, 217, 181)
    C_DARK_SQ = (181, 136, 99)
    C_PANEL = (38, 38, 48)
    C_TEXT = (230, 230, 230)
    C_ACCENT = (80, 140, 220)
    C_LAST_MOVE = (255, 255, 100, 70)  # Yellow tint for last move

    def __init__(self):
        pygame.init()

        self.layout = LayoutManager()
        self.profile_manager = ProfilePicManager()

        # Create resizable window
        self.screen = pygame.display.set_mode(
            (self.layout.win_w, self.layout.win_h),
            pygame.RESIZABLE
        )
        pygame.display.set_caption("Chess")

        # Screen state management
        self.current_screen = None
        self.running = True

        # Shared state accessible by all screens
        self.network = None
        self.game_clock = None
        self.player_color = 'white'
        self.play_ai = False
        self.ai_vs_ai = False
        self.white_opening = None
        self.black_opening = None
        self.setup_config = {}  # Stores setup options for network sync

        # Profile pictures for each player
        self.white_profile = None
        self.black_profile = None

        # Font cache (regenerated on resize)
        self._fonts = {}
        self._font_scale = 1.0
        self._init_fonts()

    def _init_fonts(self):
        """Initialize or reinitialize fonts based on current scale."""
        scale = self.layout.sq / 80.0
        if scale == self._font_scale and self._fonts:
            return

        self._font_scale = scale
        self._fonts = {
            'title': pygame.font.SysFont('arial', max(24, int(42 * scale)), bold=True),
            'button': pygame.font.SysFont('arial', max(16, int(28 * scale))),
            'status': pygame.font.SysFont('arial', max(14, int(22 * scale)), bold=True),
            'small': pygame.font.SysFont('arial', max(12, int(18 * scale))),
            'label': pygame.font.SysFont('arial', max(10, int(14 * scale))),
            'hint': pygame.font.SysFont('arial', max(10, int(16 * scale))),
        }

    def get_font(self, name):
        """Get a font by name."""
        return self._fonts.get(name, self._fonts['small'])

    def switch_screen(self, screen_class, **kwargs):
        """Switch to a new screen."""
        if self.current_screen:
            self.current_screen.on_exit()
        self.current_screen = screen_class(self, **kwargs)
        self.current_screen.on_enter()

    def handle_resize(self, w, h):
        """Handle window resize event."""
        new_w, new_h = self.layout.resize(w, h)
        self.screen = pygame.display.set_mode(
            (new_w, new_h),
            pygame.RESIZABLE
        )
        self._init_fonts()
        self.profile_manager.clear_cache()

        # Notify current screen of resize
        if self.current_screen and hasattr(self.current_screen, 'on_resize'):
            self.current_screen.on_resize()

    def reset_game_state(self):
        """Reset shared game state for a new game."""
        self.network = None
        self.game_clock = None
        self.player_color = 'white'
        self.play_ai = False
        self.ai_vs_ai = False
        self.white_opening = None
        self.black_opening = None
        self.setup_config = {}

    def run(self):
        """Main application loop."""
        # Import here to avoid circular imports
        from gui.screens.menu import MenuScreen

        # Load profile manager
        self.profile_manager.load()

        # Start with menu screen
        self.switch_screen(MenuScreen)

        clock = pygame.time.Clock()

        while self.running:
            dt = clock.tick(60) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.VIDEORESIZE:
                    self.handle_resize(event.w, event.h)
                else:
                    if self.current_screen:
                        self.current_screen.handle_event(event)

            if self.current_screen:
                self.current_screen.update(dt)
                self.current_screen.draw(self.screen)

            pygame.display.flip()

        # Cleanup
        if self.network:
            self.network.close()
        pygame.quit()
