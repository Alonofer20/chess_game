"""Joiner confirmation screen to accept/decline host's game settings."""

import pygame
from gui.screens.base import BaseScreen


class JoinerConfirmScreen(BaseScreen):
    """Shows host's settings for joiner to accept or decline."""

    def __init__(self, app, setup_config=None):
        super().__init__(app)
        self.setup_config = setup_config or {}
        self.accept_btn = None
        self.decline_btn = None
        self._rebuild_buttons()

    def _rebuild_buttons(self):
        layout = self.app.layout
        center_x = layout.win_w // 2
        center_y = layout.win_h // 2
        btn_w = min(140, (layout.win_w - 100) // 2)
        btn_h = 44

        self.accept_btn = pygame.Rect(center_x - btn_w - 20, center_y + 60, btn_w, btn_h)
        self.decline_btn = pygame.Rect(center_x + 20, center_y + 60, btn_w, btn_h)

    def on_resize(self):
        self._rebuild_buttons()

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._decline()
            elif event.key == pygame.K_RETURN:
                self._accept()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.accept_btn and self.accept_btn.collidepoint(event.pos):
                self._accept()
            elif self.decline_btn and self.decline_btn.collidepoint(event.pos):
                self._decline()

    def _accept(self):
        from core.clock import get_time_control, ChessClock

        # Create clock from received time control
        tc = self.setup_config.get('time_control', 'Unlimited')
        initial_time, increment = get_time_control(tc)
        if initial_time is not None:
            self.app.game_clock = ChessClock(initial_time, increment)

        # Send ready to host
        if self.app.network:
            self.app.network.send_ready()

        from gui.screens.countdown import CountdownScreen
        self.app.switch_screen(CountdownScreen, is_host=False, client=self.app.network)

    def _decline(self):
        if self.app.network:
            self.app.network.close()
            self.app.network = None
        from gui.screens.menu import MenuScreen
        self.app.switch_screen(MenuScreen)

    def update(self, dt):
        pass

    def draw(self, surface):
        surface.fill(self.app.C_BG)

        layout = self.app.layout
        center_x = layout.win_w // 2
        center_y = layout.win_h // 2
        mouse = pygame.mouse.get_pos()

        # Title
        font_title = self.app.get_font('status')
        title = font_title.render("Host's Game Settings", True, self.app.C_TEXT)
        surface.blit(title, title.get_rect(centerx=center_x, centery=center_y - 80))

        # Time control info
        font_label = self.app.get_font('small')
        label = font_label.render("Time Control:", True, (160, 160, 160))
        surface.blit(label, (center_x - 100, center_y - 30))

        tc = self.setup_config.get('time_control', 'Unlimited')
        value = font_label.render(tc, True, (100, 180, 230))
        surface.blit(value, (center_x + 20, center_y - 30))

        # Hint
        font_hint = self.app.get_font('hint')
        hint = font_hint.render("You will play as Black", True, (140, 140, 150))
        surface.blit(hint, hint.get_rect(centerx=center_x, centery=center_y + 15))

        # Accept button
        font_btn = self.app.get_font('small')
        hovered = self.accept_btn.collidepoint(mouse)
        bg = (70, 130, 70) if hovered else (50, 100, 50)
        pygame.draw.rect(surface, bg, self.accept_btn, border_radius=8)
        pygame.draw.rect(surface, (80, 160, 80), self.accept_btn, 2, border_radius=8)
        btn_text = font_btn.render("Accept", True, (255, 255, 255))
        surface.blit(btn_text, btn_text.get_rect(center=self.accept_btn.center))

        # Decline button
        hovered = self.decline_btn.collidepoint(mouse)
        bg = (130, 60, 60) if hovered else (100, 50, 50)
        pygame.draw.rect(surface, bg, self.decline_btn, border_radius=8)
        pygame.draw.rect(surface, (160, 80, 80), self.decline_btn, 2, border_radius=8)
        btn_text = font_btn.render("Decline", True, (255, 255, 255))
        surface.blit(btn_text, btn_text.get_rect(center=self.decline_btn.center))

        # Key hints
        hint = font_hint.render("Enter = Accept    Esc = Decline", True, (120, 120, 130))
        surface.blit(hint, hint.get_rect(centerx=center_x, centery=center_y + 120))
