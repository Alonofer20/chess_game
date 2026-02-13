"""Error display screen."""

import pygame
from gui.screens.base import BaseScreen


class ErrorScreen(BaseScreen):
    """Displays an error message and waits for key press."""

    def __init__(self, app, message='An error occurred'):
        super().__init__(app)
        self.message = message

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN or event.type == pygame.MOUSEBUTTONDOWN:
            self._go_back()

    def _go_back(self):
        from gui.screens.menu import MenuScreen
        self.app.switch_screen(MenuScreen)

    def update(self, dt):
        pass

    def draw(self, surface):
        surface.fill(self.app.C_BG)

        layout = self.app.layout
        center_x = layout.win_w // 2
        center_y = layout.win_h // 2

        # Error message
        font = self.app.get_font('button')
        text = font.render(self.message, True, (220, 80, 80))
        surface.blit(text, text.get_rect(centerx=center_x, centery=center_y - 20))

        # Hint
        font_hint = self.app.get_font('hint')
        hint = font_hint.render("Press any key...", True, (150, 150, 150))
        surface.blit(hint, hint.get_rect(centerx=center_x, centery=center_y + 30))
