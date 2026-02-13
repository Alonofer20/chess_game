"""Countdown screen before game starts."""

import time
import pygame
from gui.screens.base import BaseScreen


class CountdownScreen(BaseScreen):
    """3-2-1-GO countdown animation before game starts."""

    def __init__(self, app, is_host=False, server=None, client=None):
        super().__init__(app)
        self.is_host = is_host
        self.server = server
        self.client = client

        self.countdown = ["3", "2", "1", "GO!"]
        self.colors = [(80, 140, 220), (100, 180, 100), (220, 180, 60), (60, 200, 100)]
        self.current_index = 0
        self.phase_start = None
        self.waiting_for_tick = False

    def on_enter(self):
        self.current_index = 0
        self.phase_start = time.time()

        # For network games, host sends countdown, client receives
        if self.is_host and self.server:
            self.server.send_countdown(3)
        elif self.client:
            self.waiting_for_tick = True

    def handle_event(self, event):
        pass  # Can't skip countdown

    def update(self, dt):
        if self.waiting_for_tick and self.client:
            # Client mode: receive countdown ticks
            value = self.client.receive_countdown()
            if value is not None:
                # Map value to index: 3->0, 2->1, 1->2, 0->3
                self.current_index = 3 - value
                self.phase_start = time.time()
                self.waiting_for_tick = False
                if value == 0:
                    # GO! - transition to game after animation
                    pass
            return

        if self.phase_start is None:
            return

        text = self.countdown[self.current_index]
        duration = 0.8 if text != "GO!" else 0.5
        elapsed = time.time() - self.phase_start

        if elapsed >= duration:
            self.current_index += 1

            if self.current_index >= len(self.countdown):
                # Countdown complete - start game
                self._start_game()
                return

            self.phase_start = time.time()

            # For network host, send next tick
            if self.is_host and self.server:
                value = 3 - self.current_index  # 3, 2, 1, 0
                self.server.send_countdown(value)

            # For client, wait for next tick
            if self.client:
                self.waiting_for_tick = True

    def _start_game(self):
        from gui.screens.game import GameScreen
        self.app.switch_screen(GameScreen)

    def draw(self, surface):
        surface.fill(self.app.C_BG)

        if self.current_index >= len(self.countdown):
            return

        layout = self.app.layout
        center_x = layout.win_w // 2
        center_y = layout.win_h // 2

        text = self.countdown[self.current_index]
        color = self.colors[self.current_index]
        duration = 0.8 if text != "GO!" else 0.5

        # Calculate animation progress
        if self.phase_start:
            elapsed = time.time() - self.phase_start
            progress = min(elapsed / duration, 1.0)
        else:
            progress = 0

        # Scale animation: start big, shrink to normal
        scale = 1.0 + 0.3 * (1 - progress)

        # Render text
        font_big = pygame.font.SysFont('arial', 120, bold=True)
        rendered = font_big.render(text, True, color)

        # Scale the rendered text
        new_w = int(rendered.get_width() * scale)
        new_h = int(rendered.get_height() * scale)
        if new_w > 0 and new_h > 0:
            scaled = pygame.transform.smoothscale(rendered, (new_w, new_h))
            surface.blit(scaled, scaled.get_rect(center=(center_x, center_y - 30)))

        # Hint text
        font_hint = self.app.get_font('small')
        hint = font_hint.render("Game starting...", True, (140, 140, 150))
        surface.blit(hint, hint.get_rect(centerx=center_x, centery=center_y + 100))
