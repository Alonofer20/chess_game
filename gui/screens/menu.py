"""Main menu screen."""

import pygame
from gui.screens.base import BaseScreen


class MenuScreen(BaseScreen):
    """Main menu with game mode selection."""

    def __init__(self, app):
        super().__init__(app)
        self.buttons = {}
        self.labels = {
            'host': 'Host Game',
            'join': 'Join Game',
            'ai': 'Play vs AI',
            'ai_vs_ai': 'AI vs AI',
        }
        self.hints = {
            'host': 'Start a game and share your IP',
            'join': "Connect to a friend's game",
            'ai': 'Play against the computer',
            'ai_vs_ai': 'Watch two AIs battle it out',
        }
        self.hovered_button = None
        self._rebuild_buttons()

    def _rebuild_buttons(self):
        """Rebuild button positions based on current layout."""
        # Center buttons in the available space
        layout = self.app.layout
        center_x = layout.win_w // 2
        btn_w = min(300, layout.win_w - 60)
        btn_h = max(40, int(58 * layout.sq / 80))
        spacing = max(60, int(80 * layout.sq / 80))

        start_y = max(110, int(layout.win_h * 0.2))

        self.buttons = {
            'host': pygame.Rect(center_x - btn_w // 2, start_y, btn_w, btn_h),
            'join': pygame.Rect(center_x - btn_w // 2, start_y + spacing, btn_w, btn_h),
            'ai': pygame.Rect(center_x - btn_w // 2, start_y + spacing * 2, btn_w, btn_h),
            'ai_vs_ai': pygame.Rect(center_x - btn_w // 2, start_y + spacing * 3, btn_w, btn_h),
        }

    def on_enter(self):
        """Reset game state when entering menu."""
        self.app.reset_game_state()
        self._rebuild_buttons()

    def on_resize(self):
        """Rebuild buttons on resize."""
        self._rebuild_buttons()

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            for key, rect in self.buttons.items():
                if rect.collidepoint(event.pos):
                    self._select_option(key)
                    return

    def _select_option(self, choice):
        """Handle menu option selection."""
        from gui.screens.setup import SetupScreen
        from gui.screens.ip_input import IPInputScreen

        if choice == 'host':
            self.app.switch_screen(SetupScreen, mode='host')
        elif choice == 'join':
            self.app.switch_screen(IPInputScreen)
        elif choice == 'ai':
            self.app.switch_screen(SetupScreen, mode='ai')
        elif choice == 'ai_vs_ai':
            self.app.switch_screen(SetupScreen, mode='ai_vs_ai')

    def update(self, dt):
        mouse = pygame.mouse.get_pos()
        self.hovered_button = None
        for key, rect in self.buttons.items():
            if rect.collidepoint(mouse):
                self.hovered_button = key
                break

    def draw(self, surface):
        surface.fill(self.app.C_BG)

        # Title
        font_title = self.app.get_font('title')
        title = font_title.render("Chess", True, self.app.C_TEXT)
        title_y = max(30, int(self.app.layout.win_h * 0.08))
        surface.blit(title, title.get_rect(centerx=self.app.layout.win_w // 2, top=title_y))

        # Buttons
        for key, rect in self.buttons.items():
            hovered = (key == self.hovered_button)
            self.draw_button(surface, rect, self.labels[key], hovered)

        # Hint for hovered button
        if self.hovered_button:
            font_hint = self.app.get_font('hint')
            hint = font_hint.render(self.hints[self.hovered_button], True, (150, 150, 160))
            hint_y = self.app.layout.win_h - 40
            surface.blit(hint, hint.get_rect(centerx=self.app.layout.win_w // 2, top=hint_y))
