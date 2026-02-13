"""Connecting screen while attempting to join a host."""

import threading
import pygame
from gui.screens.base import BaseScreen


class ConnectingScreen(BaseScreen):
    """Animated screen shown while connecting to host."""

    def __init__(self, app, host_ip=''):
        super().__init__(app)
        self.host_ip = host_ip
        self.dot_count = 0
        self.frame = 0
        self.result = [None]  # [True | False | None]
        self.done = threading.Event()
        self.client = None

    def on_enter(self):
        from network.client import ChessClient

        # Parse host:port
        host_input = self.host_ip.strip()
        if ':' in host_input:
            host, port_str = host_input.rsplit(':', 1)
            try:
                port = int(port_str)
            except ValueError:
                port = ChessClient.DEFAULT_PORT
        else:
            host = host_input
            port = ChessClient.DEFAULT_PORT

        self.client = ChessClient()

        def _connect():
            self.result[0] = self.client.connect(host, port)
            self.done.set()

        threading.Thread(target=_connect, daemon=True).start()

    def handle_event(self, event):
        # Can't cancel during connection attempt
        pass

    def update(self, dt):
        self.frame += 1
        if self.frame % 25 == 0:
            self.dot_count = (self.dot_count + 1) % 4

        if self.done.is_set():
            if self.result[0]:
                # Connection successful - wait for setup from host
                from gui.screens.joiner_confirm import JoinerConfirmScreen
                self.app.network = self.client
                self.app.player_color = 'black'

                # Receive setup from host
                setup_msg = self.client.receive_setup()
                if setup_msg is None:
                    from gui.screens.error import ErrorScreen
                    self.app.switch_screen(ErrorScreen, message="Failed to receive game settings!")
                    return

                self.app.switch_screen(JoinerConfirmScreen, setup_config=setup_msg)
            else:
                from gui.screens.error import ErrorScreen
                self.app.switch_screen(ErrorScreen, message="Connection failed! Check the IP and try again.")

    def draw(self, surface):
        surface.fill(self.app.C_BG)

        layout = self.app.layout
        center_x = layout.win_w // 2
        center_y = layout.win_h // 2

        font = self.app.get_font('button')
        text = font.render("Connecting" + '.' * self.dot_count, True, (200, 200, 200))
        surface.blit(text, text.get_rect(centerx=center_x, centery=center_y - 20))

        font_hint = self.app.get_font('hint')
        hint = font_hint.render(f"-> {self.host_ip}", True, (130, 130, 140))
        surface.blit(hint, hint.get_rect(centerx=center_x, centery=center_y + 30))
