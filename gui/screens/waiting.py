"""Waiting screen for host waiting for opponent."""

import threading
import pygame
from gui.screens.base import BaseScreen


class WaitingScreen(BaseScreen):
    """Animated screen while host waits for opponent to connect."""

    def __init__(self, app, server=None):
        super().__init__(app)
        self.server = server
        self.connected = threading.Event()
        self.dot_count = 0
        self.frame = 0

    def on_enter(self):
        def _accept():
            if self.server.wait_for_connection():
                self.connected.set()

        threading.Thread(target=_accept, daemon=True).start()

    def on_exit(self):
        # If leaving without connection, close server
        if not self.connected.is_set() and self.server:
            self.server.close()

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._cancel()

    def _cancel(self):
        if self.server:
            self.server.close()
        from gui.screens.menu import MenuScreen
        self.app.switch_screen(MenuScreen)

    def update(self, dt):
        self.frame += 1
        if self.frame % 25 == 0:
            self.dot_count = (self.dot_count + 1) % 4

        if self.connected.is_set():
            # Send setup to client
            self.server.send_setup({
                'time_control': self.app.setup_config.get('time_control', 'Unlimited')
            })

            # Wait for client ready
            if not self.server.receive_ready():
                from gui.screens.error import ErrorScreen
                self.server.close()
                self.app.switch_screen(ErrorScreen, message="Opponent declined or disconnected!")
                return

            self.app.network = self.server
            self.app.player_color = 'white'

            from gui.screens.countdown import CountdownScreen
            self.app.switch_screen(CountdownScreen, is_host=True, server=self.server)

    def draw(self, surface):
        surface.fill(self.app.C_BG)

        layout = self.app.layout
        center_x = layout.win_w // 2
        center_y = layout.win_h // 2

        # IP address - larger and more prominent
        font_ip = self.app.get_font('status')
        ip = self.server.get_ip() if self.server else "N/A"
        port = self.server.port if self.server else "N/A"
        ip_str = f"{ip}:{port}"
        ip_label = font_ip.render("Your IP Address:", True, (180, 180, 180))
        ip_value = font_ip.render(ip_str, True, (100, 220, 120))

        # Draw IP in a prominent box
        box_w = max(ip_label.get_width(), ip_value.get_width()) + 40
        box_h = 80
        box_x = center_x - box_w // 2
        box_y = center_y - 120
        pygame.draw.rect(surface, (40, 50, 60), (box_x, box_y, box_w, box_h), border_radius=8)
        pygame.draw.rect(surface, (80, 140, 100), (box_x, box_y, box_w, box_h), 2, border_radius=8)

        surface.blit(ip_label, ip_label.get_rect(centerx=center_x, top=box_y + 10))
        surface.blit(ip_value, ip_value.get_rect(centerx=center_x, top=box_y + 42))

        # Waiting text
        font = self.app.get_font('status')
        wait_text = font.render("Waiting for opponent" + '.' * self.dot_count, True, self.app.C_TEXT)
        surface.blit(wait_text, wait_text.get_rect(centerx=center_x, centery=center_y + 20))

        # Hint
        font_hint = self.app.get_font('hint')
        hint = font_hint.render("Share your IP with your opponent", True, (140, 140, 150))
        surface.blit(hint, hint.get_rect(centerx=center_x, centery=center_y + 60))

        esc_hint = font_hint.render("Esc to cancel", True, (120, 120, 130))
        surface.blit(esc_hint, esc_hint.get_rect(centerx=center_x, centery=center_y + 100))
