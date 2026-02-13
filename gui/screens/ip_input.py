"""IP input screen for joining a game."""

import pygame
from gui.screens.base import BaseScreen


class IPInputScreen(BaseScreen):
    """Text input screen for entering host IP address."""

    def __init__(self, app):
        super().__init__(app)
        self.text = ''
        self.caret_visible = True
        self.frame = 0

    def on_enter(self):
        self.text = ''
        self.caret_visible = True
        self.frame = 0

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN and self.text:
                self._connect()
            elif event.key == pygame.K_ESCAPE:
                self._go_back()
            elif event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.unicode and event.unicode.isprintable() and len(self.text) < 45:
                self.text += event.unicode

    def _connect(self):
        from gui.screens.connecting import ConnectingScreen
        self.app.switch_screen(ConnectingScreen, host_ip=self.text)

    def _go_back(self):
        from gui.screens.menu import MenuScreen
        self.app.switch_screen(MenuScreen)

    def update(self, dt):
        self.frame += 1
        if self.frame % 30 == 0:
            self.caret_visible = not self.caret_visible

    def draw(self, surface):
        surface.fill(self.app.C_BG)

        layout = self.app.layout
        center_x = layout.win_w // 2
        center_y = layout.win_h // 2

        # Prompt
        font = self.app.get_font('button')
        prompt = font.render("Enter Host IP Address", True, (220, 220, 220))
        surface.blit(prompt, prompt.get_rect(centerx=center_x, centery=center_y - 60))

        # Input box
        box_w = min(360, layout.win_w - 120)
        box_h = 48
        box = pygame.Rect(center_x - box_w // 2, center_y - 24, box_w, box_h)
        pygame.draw.rect(surface, (45, 45, 58), box, border_radius=6)
        pygame.draw.rect(surface, self.app.C_ACCENT, box, 2, border_radius=6)

        # Text with caret
        display = self.text + ('|' if self.caret_visible else ' ')
        text_surf = font.render(display, True, self.app.C_TEXT)
        surface.blit(text_surf, (box.left + 12, box.top + 10))

        # Hint
        font_hint = self.app.get_font('hint')
        hint = font_hint.render("Enter -> connect     Esc -> cancel", True, (130, 130, 140))
        surface.blit(hint, hint.get_rect(centerx=center_x, centery=center_y + 60))
