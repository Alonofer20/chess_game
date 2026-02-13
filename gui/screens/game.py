"""Game screen - the main chess game UI."""

import os
import threading
import queue
import time

import pygame

from gui.screens.base import BaseScreen
from core.game import Game
from core.move import Move
from core.clock import ChessClock
from gui.ai_controller import AIController


class GameScreen(BaseScreen):
    """Main chess game screen with board, pieces, and side panel."""

    def __init__(self, app):
        super().__init__(app)

        # Game state
        self.game = Game()
        self.clock = app.game_clock
        self.network = app.network
        self.player_color = app.player_color
        self.play_ai = app.play_ai
        self.ai_vs_ai = app.ai_vs_ai
        self.flip_board = (app.player_color == 'black')

        # Selection state
        self.selected_pos = None
        self.valid_moves = []
        self.valid_dest_set = set()
        self.pending_promotion = None

        # Last move highlighting (Feature 2)
        self.last_move_from = None
        self.last_move_to = None

        # History review state
        self.view_index = None
        self.display_game = None
        self.move_rects = []
        self.history_scroll = 0
        self.history_panel_rect = None

        # AI state
        self.ai_thinking = False
        self.ai_move_result = None

        # AI controllers
        self._setup_ai_controllers()

        # Network receive queue
        self.move_queue = queue.Queue()
        self.running = True

        # Piece images (loaded on enter)
        self.piece_images = {}
        self.piece_images_small = {}
        self.piece_images_raw = {}
        self._current_piece_size = None

    def _setup_ai_controllers(self):
        """Set up AI controllers based on game mode."""
        if self.ai_vs_ai:
            self.white_controller = AIController(color="white")
            self.black_controller = AIController(color="black")
            if self.app.white_opening:
                self.white_controller._opening = self.app.white_opening
            if self.app.black_opening:
                self.black_controller._opening = self.app.black_opening
        elif self.play_ai:
            if self.player_color == 'white':
                self.white_controller = None
                self.black_controller = AIController(color="black")
                if self.app.black_opening:
                    self.black_controller._opening = self.app.black_opening
            else:
                self.white_controller = AIController(color="white")
                self.black_controller = None
                if self.app.white_opening:
                    self.white_controller._opening = self.app.white_opening
        else:
            self.white_controller = None
            self.black_controller = None

    def on_enter(self):
        """Initialize the game screen."""
        self._load_piece_images()

        # Start AI controller windows
        if self.white_controller:
            self.white_controller.start()
        if self.black_controller:
            self.black_controller.start()

        self._start_network_listener()

        # Start the chess clock for white
        if self.clock:
            self.clock.start('white')

        self.running = True

    def on_exit(self):
        """Clean up resources."""
        self.running = False
        if self.white_controller:
            self.white_controller.stop()
        if self.black_controller:
            self.black_controller.stop()
        if self.network:
            self.network.close()
            self.app.network = None

    def on_resize(self):
        """Handle window resize - invalidate image caches."""
        self._current_piece_size = None

    # ==================================================================
    # Coordinate helpers
    # ==================================================================
    def _board_to_screen(self, row, col):
        sq = self.app.layout.sq
        if self.flip_board:
            return (7 - col) * sq, (7 - row) * sq
        return col * sq, row * sq

    def _screen_to_board(self, mx, my):
        sq = self.app.layout.sq
        board_size = self.app.layout.board_size
        if mx < 0 or mx >= board_size or my < 0 or my >= board_size:
            return None
        sc, sr = mx // sq, my // sq
        if self.flip_board:
            return (7 - sr, 7 - sc)
        return (sr, sc)

    # ==================================================================
    # History navigation
    # ==================================================================
    def _is_live(self):
        return self.view_index is None

    def _board_game(self):
        return self.game if self._is_live() else self.display_game

    def _set_view(self, index):
        if index is None or index >= len(self.game.move_history) - 1:
            self._go_live()
        else:
            self.view_index = index
            # Create a new game replaying moves up to the given index
            self.display_game = Game.replay_to(self.game.move_history, index)

            # Update last move highlights for viewed position
            if index >= 0:
                viewed_move = self.game.move_history[index]
                self.last_move_from = viewed_move.from_pos
                self.last_move_to = viewed_move.to_pos
            else:
                self.last_move_from = None
                self.last_move_to = None

    def _go_live(self):
        self.view_index = None
        self.display_game = None
        self._clear_selection()

        # Update last move to current game's last move
        if self.game.move_history:
            last = self.game.move_history[-1]
            self.last_move_from = last.from_pos
            self.last_move_to = last.to_pos
        else:
            self.last_move_from = None
            self.last_move_to = None

    # ==================================================================
    # Piece image loading
    # ==================================================================
    def _load_piece_images(self):
        """Load piece images and cache at current size."""
        _INITIALS = {'Pawn': 'P', 'Knight': 'N', 'Bishop': 'B',
                     'Rook': 'R', 'Queen': 'Q', 'King': 'K'}
        _COLORS = {'white': 'W', 'black': 'B'}
        img_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'images')

        self.piece_images_raw = {}

        for color in ('white', 'black'):
            for name, initial in _INITIALS.items():
                path = os.path.join(img_dir, f"Piece_{_COLORS[color]}{initial}.png")
                raw = pygame.image.load(path).convert_alpha()
                self.piece_images_raw[(color, name)] = raw

        self._update_piece_cache()

    def _update_piece_cache(self):
        """Update the scaled piece image cache for current square size."""
        sq = self.app.layout.sq
        if sq == self._current_piece_size:
            return

        self._current_piece_size = sq
        self.piece_images = {}
        self.piece_images_small = {}

        for key, raw in self.piece_images_raw.items():
            self.piece_images[key] = pygame.transform.smoothscale(raw, (sq, sq))
            self.piece_images_small[key] = pygame.transform.smoothscale(raw, (22, 22))

    # ==================================================================
    # Network
    # ==================================================================
    def _start_network_listener(self):
        if not self.network:
            return

        def _listen():
            while self.running:
                try:
                    msg = self.network.receive_move()
                    if msg:
                        self.move_queue.put(msg)
                    else:
                        break
                except Exception:
                    break

        threading.Thread(target=_listen, daemon=True).start()

    def _check_network_moves(self):
        try:
            while not self.move_queue.empty():
                msg = self.move_queue.get_nowait()
                move = Move.from_dict(msg)
                # Store last move positions
                self.last_move_from = move.from_pos
                self.last_move_to = move.to_pos
                self.game.execute_move(move)
                if self.clock:
                    self.clock.press()
                self._go_live()
        except queue.Empty:
            pass

    # ==================================================================
    # Clock
    # ==================================================================
    def _tick_clock(self):
        if not self.clock or self.game.is_game_over():
            return
        if not self._is_live():
            return

        flagged = self.clock.tick()
        if flagged:
            self.game.game_over = True
            self.game.winner = 'black' if flagged == 'white' else 'white'

    # ==================================================================
    # AI
    # ==================================================================
    def _tick_ai(self):
        current_turn = self.game.current_turn

        if self.ai_vs_ai:
            if self.game.is_game_over():
                return
            controller = self.white_controller if current_turn == 'white' else self.black_controller
        elif self.play_ai:
            if self.game.is_game_over():
                return
            if current_turn == self.player_color:
                return
            controller = self.white_controller if current_turn == 'white' else self.black_controller
            if controller is None:
                return
        else:
            return

        # Result ready from previous frame?
        if self.ai_move_result is not None:
            # Store last move positions
            self.last_move_from = self.ai_move_result.from_pos
            self.last_move_to = self.ai_move_result.to_pos
            self.game.execute_move(self.ai_move_result)
            if self.clock:
                self.clock.press()
            self.ai_move_result = None
            self._go_live()
            return

        # Kick off search
        if not self.ai_thinking:
            self.ai_thinking = True
            game_copy = self.game.copy(include_history=True)
            ai = controller.get_ai_instance()

            if self.clock and not self.clock.unlimited:
                remaining = self.clock.get_time(current_turn)
                available = max(0.1, remaining - 0.5)
                if ai.max_time:
                    effective_time = min(ai.max_time, available)
                else:
                    effective_time = min(available, remaining * 0.1)
                original_max_time = ai.max_time
                ai.max_time = effective_time
            else:
                original_max_time = None

            def _compute():
                self.ai_move_result = ai.get_best_move(game_copy)
                if original_max_time is not None:
                    ai.max_time = original_max_time
                self.ai_thinking = False

            threading.Thread(target=_compute, daemon=True).start()

    # ==================================================================
    # Event handling
    # ==================================================================
    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._on_click(event.pos)
        elif event.type == pygame.MOUSEWHEEL:
            self._on_scroll(event.y)
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                self._restart()
            elif event.key == pygame.K_ESCAPE:
                self._return_to_menu()

    def _return_to_menu(self):
        from gui.screens.menu import MenuScreen
        self.app.switch_screen(MenuScreen)

    def _on_scroll(self, direction):
        mx, my = pygame.mouse.get_pos()
        if self.history_panel_rect and self.history_panel_rect.collidepoint(mx, my):
            self.history_scroll -= direction * 3
            max_scroll = max(0, len(self.game.move_history) - 1)
            self.history_scroll = max(0, min(self.history_scroll, max_scroll))

    def _on_click(self, pos):
        mx, my = pos
        layout = self.app.layout

        # Promotion picker active?
        if self.pending_promotion is not None:
            self._handle_promo_click(mx, my)
            return

        # Restart button?
        btn = pygame.Rect(layout.board_size + 10, layout.board_size + 10, 200, 30)
        if btn.collidepoint(mx, my):
            self._restart()
            return

        # Move history click?
        for rect, abs_idx in self.move_rects:
            if rect.collidepoint(mx, my):
                self._set_view(abs_idx)
                return

        # Board click
        sq = self._screen_to_board(mx, my)
        if sq is None:
            return

        if not self._is_live():
            return
        if self.game.is_game_over():
            return
        if self.network and self.game.current_turn != self.player_color:
            return
        if self.play_ai and self.game.current_turn != self.player_color:
            return
        if self.ai_vs_ai:
            return

        row, col = sq

        # Click on valid destination
        if sq in self.valid_dest_set:
            matching = [m for m in self.valid_moves if m.to_pos == sq]
            promos = [m for m in matching if m.promotion]
            if promos:
                self.pending_promotion = (matching[0], promos)
                return
            self._execute_local(matching[0])
            return

        # Click on own piece
        piece = self.game.board.get_piece(row, col)
        if piece and piece.color == self.game.current_turn:
            if self.network and piece.color != self.player_color:
                return
            self.selected_pos = sq
            self.valid_moves = self.game.get_legal_moves_for(piece)
            self.valid_dest_set = {m.to_pos for m in self.valid_moves}
        else:
            self._clear_selection()

    def _execute_local(self, move):
        # Store last move positions
        self.last_move_from = move.from_pos
        self.last_move_to = move.to_pos
        self.game.execute_move(move)
        if self.clock:
            self.clock.press()
        if self.network:
            self.network.send_move(move)
        self._clear_selection()

    def _handle_promo_click(self, mx, my):
        _, promos = self.pending_promotion
        layout = self.app.layout
        sq = layout.sq
        pw = 4 * sq
        px = (layout.win_w - pw) // 2
        py = (layout.win_h - sq) // 2

        for i, move in enumerate(promos):
            rect = pygame.Rect(px + i * sq, py, sq, sq)
            if rect.collidepoint(mx, my):
                self._execute_local(move)
                return

        self.pending_promotion = None
        self._clear_selection()

    def _clear_selection(self):
        self.selected_pos = None
        self.valid_moves = []
        self.valid_dest_set = set()
        self.pending_promotion = None

    def _restart(self):
        self.game = Game()
        self.ai_thinking = False
        self.ai_move_result = None
        self.view_index = None
        self.display_game = None
        self.history_scroll = 0
        self.last_move_from = None
        self.last_move_to = None
        self._clear_selection()

        if self.clock:
            self.clock.reset()
            self.clock.start('white')

        if self.white_controller:
            self.white_controller.reset_ai()
        if self.black_controller:
            self.black_controller.reset_ai()

    # ==================================================================
    # Update
    # ==================================================================
    def update(self, dt):
        self._update_piece_cache()
        self._check_network_moves()
        self._tick_clock()
        self._tick_ai()

    # ==================================================================
    # Drawing
    # ==================================================================
    def draw(self, surface):
        surface.fill(self.app.C_BG)
        self._draw_board(surface)
        self._draw_last_move_highlights(surface)
        self._draw_highlights(surface)
        self._draw_pieces(surface)
        self._draw_valid_move_dots(surface)
        if self.pending_promotion:
            self._draw_promotion_picker(surface)
        self._draw_panel(surface)
        self._draw_status_bar(surface)

    def _draw_board(self, surface):
        layout = self.app.layout
        sq = layout.sq

        for r in range(8):
            for c in range(8):
                color = self.app.C_LIGHT_SQ if (r + c) % 2 == 0 else self.app.C_DARK_SQ
                px, py = self._board_to_screen(r, c)
                pygame.draw.rect(surface, color, (px, py, sq, sq))

        # File letters and rank numbers
        font = self.app.get_font('label')
        for i in range(8):
            fi = (7 - i) if self.flip_board else i
            letter = chr(ord('a') + fi)
            surf = font.render(letter, True, (180, 180, 180))
            surface.blit(surf, (i * sq + sq - 14, layout.board_size - 16))

            num = str(i + 1) if self.flip_board else str(8 - i)
            surf = font.render(num, True, (180, 180, 180))
            surface.blit(surf, (2, i * sq + 2))

    def _draw_last_move_highlights(self, surface):
        """Draw yellow highlights for last move (Feature 2)."""
        if not self.last_move_from or not self.last_move_to:
            return

        sq = self.app.layout.sq
        for pos in (self.last_move_from, self.last_move_to):
            px, py = self._board_to_screen(*pos)
            overlay = pygame.Surface((sq, sq), pygame.SRCALPHA)
            overlay.fill(self.app.C_LAST_MOVE)
            surface.blit(overlay, (px, py))

    def _draw_highlights(self, surface):
        bg = self._board_game()
        sq = self.app.layout.sq

        # Selected square - green tint
        if self.selected_pos and self._is_live():
            px, py = self._board_to_screen(*self.selected_pos)
            overlay = pygame.Surface((sq, sq), pygame.SRCALPHA)
            overlay.fill((100, 180, 80, 90))
            surface.blit(overlay, (px, py))

        # King in check - red tint
        if not bg.is_game_over():
            if bg.is_in_check(bg.current_turn):
                king_pos = bg.board.find_king(bg.current_turn)
                if king_pos:
                    px, py = self._board_to_screen(*king_pos)
                    overlay = pygame.Surface((sq, sq), pygame.SRCALPHA)
                    overlay.fill((200, 50, 50, 100))
                    surface.blit(overlay, (px, py))

    def _draw_pieces(self, surface):
        bg = self._board_game()
        for r in range(8):
            for c in range(8):
                piece = bg.board.get_piece(r, c)
                if piece is None:
                    continue
                px, py = self._board_to_screen(r, c)
                surface.blit(self.piece_images[(piece.color, piece.name)], (px, py))

    def _draw_valid_move_dots(self, surface):
        if not self._is_live():
            return
        sq = self.app.layout.sq
        drawn = set()
        for move in self.valid_moves:
            if move.to_pos in drawn:
                continue
            drawn.add(move.to_pos)

            px, py = self._board_to_screen(*move.to_pos)
            target = self.game.board.get_piece(*move.to_pos)
            cx, cy = px + sq // 2, py + sq // 2

            if target is not None or move.en_passant:
                overlay = pygame.Surface((sq, sq), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 0))
                pygame.draw.rect(overlay, (210, 70, 70, 140),
                                (3, 3, sq - 6, sq - 6), 4, border_radius=4)
                surface.blit(overlay, (px, py))
            else:
                pygame.draw.circle(surface, (60, 130, 210), (cx, cy), max(8, sq // 7))

    def _draw_promotion_picker(self, surface):
        _, promos = self.pending_promotion
        layout = self.app.layout
        sq = layout.sq
        pw = 4 * sq
        px = (layout.win_w - pw) // 2
        py = (layout.win_h - sq) // 2

        # Dark backdrop
        overlay = pygame.Surface((layout.win_w, layout.win_h), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        surface.blit(overlay, (0, 0))

        # Title
        font = self.app.get_font('status')
        title = font.render("Choose Promotion", True, (255, 255, 255))
        surface.blit(title, title.get_rect(centerx=layout.win_w // 2, bottom=py - 10))

        p = self.game.board.get_piece(*promos[0].from_pos)
        pc = p.color if p else 'white'

        for i, move in enumerate(promos):
            rx = px + i * sq
            bg = self.app.C_LIGHT_SQ if i % 2 == 0 else self.app.C_DARK_SQ
            pygame.draw.rect(surface, bg, (rx, py, sq, sq))
            pygame.draw.rect(surface, (255, 255, 255), (rx, py, sq, sq), 2)
            surface.blit(self.piece_images[(pc, move.promotion.name)], (rx, py))

            font_small = self.app.get_font('small')
            label = font_small.render(move.promotion.name, True, self.app.C_TEXT)
            surface.blit(label, label.get_rect(centerx=rx + sq // 2, top=py + sq + 4))

    def _draw_panel(self, surface):
        layout = self.app.layout
        px = layout.board_size
        pygame.draw.rect(surface, self.app.C_PANEL,
                        (px, 0, layout.panel_w, layout.board_size))

        # Determine perspective: who is "me" and who is "opponent"
        if self.ai_vs_ai:
            top_color = 'black'
            bottom_color = 'white'
        else:
            top_color = 'black' if self.player_color == 'white' else 'white'
            bottom_color = self.player_color

        white_lost, black_lost = self._get_captured()

        # === TOP: Opponent info ===
        y_top = 8
        y_top = self._draw_player_bar(surface, px, y_top, top_color,
                                       is_player=False,
                                       white_lost=white_lost,
                                       black_lost=black_lost)

        # === BOTTOM: Player info (draw from bottom up) ===
        bottom_h = self._calc_player_bar_height(bottom_color)
        y_bottom = layout.board_size - bottom_h - 4
        # Separator line above bottom section
        pygame.draw.line(surface, (60, 60, 70),
                        (px + 10, y_bottom - 4), (px + layout.panel_w - 10, y_bottom - 4))
        self._draw_player_bar(surface, px, y_bottom, bottom_color,
                              is_player=True,
                              white_lost=white_lost,
                              black_lost=black_lost)

        # === MIDDLE: Move history ===
        # Separator line below top section
        pygame.draw.line(surface, (60, 60, 70),
                        (px + 10, y_top + 4), (px + layout.panel_w - 10, y_top + 4))
        self._draw_move_history(surface, px, y_top + 10, y_bottom - 10)

    def _draw_player_bar(self, surface, px, y, color, is_player=False,
                          white_lost=None, black_lost=None):
        """Draw a player info bar: profile + name + clock + captured pieces."""
        layout = self.app.layout
        font_label = self.app.get_font('label')
        font_small = self.app.get_font('small')
        profile_size = (40, 44)

        # Profile picture
        profile = self.app.white_profile if color == 'white' else self.app.black_profile
        pygame.draw.rect(surface, (50, 55, 65),
                        (px + 10, y, profile_size[0] + 6, profile_size[1] + 6), border_radius=4)
        if profile:
            face = self.app.profile_manager.get_face(profile, profile_size)
            if face:
                surface.blit(face, (px + 13, y + 3))

        # Name label
        label_text = "You" if is_player else "Opponent"
        if self.ai_vs_ai:
            label_text = f"{color.capitalize()} AI"
        elif not is_player and (self.play_ai):
            label_text = "AI"
        name_surf = font_small.render(f"{label_text} ({color.capitalize()})", True, self.app.C_TEXT)
        surface.blit(name_surf, (px + profile_size[0] + 22, y + 4))

        # Captured pieces inline (pieces this player has captured = opponent's lost pieces)
        opponent_color = 'black' if color == 'white' else 'white'
        captured = black_lost if opponent_color == 'black' else white_lost
        if captured:
            cx = px + profile_size[0] + 22
            cy = y + 24
            for piece_color, name in captured:
                surface.blit(self.piece_images_small[(piece_color, name)], (cx, cy))
                cx += 20
                if cx > px + layout.panel_w - 30:
                    break  # Don't overflow panel

        # Clock
        if self.clock and not self.clock.unlimited:
            remaining = self.clock.get_time(color)
            time_str = ChessClock.format_time(remaining)
            is_active = (self.clock.active_color == color and self._is_live())
            is_low = self.clock.is_low_time(color)
            is_flagged = self.clock.is_flagged(color)

            if is_flagged:
                bg_color = (180, 40, 40)
                txt_color = (255, 255, 255)
            elif is_low:
                flash = int(time.time() * 4) % 2 == 0
                bg_color = (180, 50, 50) if flash else (120, 40, 40)
                txt_color = (255, 220, 220)
            elif is_active:
                bg_color = (50, 120, 60)
                txt_color = (220, 255, 220)
            else:
                bg_color = (50, 50, 55)
                txt_color = (180, 180, 180)

            clock_font = pygame.font.SysFont('consolas', 22, bold=True)
            clock_w = 100
            clock_h = 32
            clock_x = px + layout.panel_w - clock_w - 10
            clock_y = y + (profile_size[1] + 6 - clock_h) // 2
            box_rect = pygame.Rect(clock_x, clock_y, clock_w, clock_h)
            pygame.draw.rect(surface, bg_color, box_rect, border_radius=5)
            pygame.draw.rect(surface, (80, 80, 90), box_rect, 1, border_radius=5)

            time_surf = clock_font.render(time_str, True, txt_color)
            surface.blit(time_surf, time_surf.get_rect(center=box_rect.center))

        return y + profile_size[1] + 14

    def _calc_player_bar_height(self, color):
        """Calculate height needed for a player bar."""
        return 58  # Profile (44+6) + padding

    def _draw_move_history(self, surface, px, y, history_bottom):
        layout = self.app.layout
        font_label = self.app.get_font('label')
        font_small = self.app.get_font('small')

        move_count = len(self.game.move_history)

        # Turn indicator
        if self._is_live():
            is_white_turn = (self.game.current_turn == 'white')
            turn_bg = (235, 235, 235) if is_white_turn else (50, 50, 55)
            turn_txt_color = (30, 30, 30) if is_white_turn else (220, 220, 220)
            turn_text = f"{self.game.current_turn.capitalize()}'s Turn"
        else:
            turn_bg = (60, 55, 80)
            turn_txt_color = (180, 160, 220)
            turn_text = "Reviewing..."

        pygame.draw.rect(surface, turn_bg,
                        (px + 10, y, layout.panel_w - 20, 28), border_radius=5)
        label = font_small.render(turn_text, True, turn_txt_color)
        surface.blit(label, label.get_rect(centerx=px + layout.panel_w // 2, centery=y + 14))
        y += 34

        # Move list header
        header_text = f"Moves ({move_count}):" if move_count else "Moves:"
        surface.blit(font_label.render(header_text, True, (160, 160, 160)), (px + 14, y))
        y += 20

        # Reserve space for AI thinking indicator at bottom
        ai_reserve = 22 if self.ai_thinking else 0
        list_bottom = history_bottom - ai_reserve

        history_top = y
        row_height = 19
        visible_rows = max(1, (list_bottom - history_top) // row_height)
        self.history_panel_rect = pygame.Rect(px, history_top, layout.panel_w, list_bottom - history_top)

        # Auto-scroll
        if self._is_live() and move_count > 0:
            self.history_scroll = max(0, move_count - visible_rows)
        elif not self._is_live() and self.view_index is not None:
            if self.view_index < self.history_scroll:
                self.history_scroll = self.view_index
            elif self.view_index >= self.history_scroll + visible_rows:
                self.history_scroll = self.view_index - visible_rows + 1

        max_scroll = max(0, move_count - visible_rows)
        self.history_scroll = max(0, min(self.history_scroll, max_scroll))

        self.move_rects = []
        history = self.game.move_history
        max_text_width = layout.panel_w - 30

        for i in range(self.history_scroll, min(self.history_scroll + visible_rows, move_count)):
            move = history[i]
            move_num = i + 1
            text = f"{move_num}. {self._move_to_str(move)}"

            if self._is_live():
                is_current = (i == move_count - 1)
            else:
                is_current = (i == self.view_index)

            row_rect = pygame.Rect(px + 6, y - 1, layout.panel_w - 12, row_height)
            if is_current:
                pygame.draw.rect(surface, (50, 60, 85), row_rect, border_radius=3)
                color = self.app.C_ACCENT
            else:
                color = self.app.C_TEXT

            # Truncate text if too wide
            surf = font_label.render(text, True, color)
            if surf.get_width() > max_text_width:
                while len(text) > 4 and font_label.render(text + "…", True, color).get_width() > max_text_width:
                    text = text[:-1]
                surf = font_label.render(text + "…", True, color)

            surface.blit(surf, (px + 14, y))
            self.move_rects.append((row_rect, i))
            y += row_height

        # Scroll indicators
        if self.history_scroll > 0:
            arrow = font_label.render("^ more ^", True, (120, 120, 130))
            surface.blit(arrow, arrow.get_rect(centerx=px + layout.panel_w // 2, top=history_top - 16))
        if self.history_scroll + visible_rows < move_count:
            arrow = font_label.render("v more v", True, (120, 120, 130))
            surface.blit(arrow, arrow.get_rect(centerx=px + layout.panel_w // 2, top=list_bottom))

        # AI thinking indicator
        if self.ai_thinking:
            if self.ai_vs_ai:
                color_name = self.game.current_turn.capitalize()
                text = f"{color_name} AI thinking..."
            else:
                text = "AI thinking..."
            t = font_small.render(text, True, (220, 180, 60))
            surface.blit(t, (px + 14, history_bottom - 18))

    def _draw_status_bar(self, surface):
        layout = self.app.layout
        y = layout.board_size
        pygame.draw.rect(surface, (22, 22, 28), (0, y, layout.win_w, layout.status_h))

        bg = self._board_game()

        # Status text
        if self.clock and bg.is_game_over():
            if self.clock.is_flagged('white'):
                status = "White flagged! Black wins on time!"
                color = (100, 200, 100)
            elif self.clock.is_flagged('black'):
                status = "Black flagged! White wins on time!"
                color = (100, 200, 100)
            else:
                status = bg.get_status()
                color = (100, 200, 100)
        elif bg.is_game_over():
            status = bg.get_status()
            color = (100, 200, 100)
        elif bg.is_in_check(bg.current_turn):
            status = bg.get_status()
            color = (220, 80, 80)
        else:
            status = bg.get_status()
            color = self.app.C_TEXT

        font_status = self.app.get_font('status')
        surf = font_status.render(status, True, color)
        surface.blit(surf, surf.get_rect(left=16, centery=y + layout.status_h // 2))

        # Restart button
        btn = pygame.Rect(layout.board_size + 10, y + 10, min(200, layout.panel_w - 20), 30)
        mouse = pygame.mouse.get_pos()
        btn_color = (70, 110, 180) if btn.collidepoint(mouse) else (55, 85, 140)
        pygame.draw.rect(surface, btn_color, btn, border_radius=5)
        pygame.draw.rect(surface, (100, 140, 220), btn, 1, border_radius=5)
        font_small = self.app.get_font('small')
        label = font_small.render("Restart  [R]", True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=btn.center))

    # ==================================================================
    # Helpers
    # ==================================================================
    def _get_captured(self):
        bg = self._board_game()
        initial = {'Pawn': 8, 'Knight': 2, 'Bishop': 2, 'Rook': 2, 'Queen': 1, 'King': 1}
        current = {'white': {}, 'black': {}}
        for r in range(8):
            for c in range(8):
                p = bg.board.get_piece(r, c)
                if p:
                    current[p.color][p.name] = current[p.color].get(p.name, 0) + 1

        white_lost, black_lost = [], []
        for name in ('Queen', 'Rook', 'Bishop', 'Knight', 'Pawn'):
            for _ in range(initial[name] - current['white'].get(name, 0)):
                white_lost.append(('white', name))
            for _ in range(initial[name] - current['black'].get(name, 0)):
                black_lost.append(('black', name))
        return white_lost, black_lost

    @staticmethod
    def _move_to_str(move):
        files = 'abcdefgh'

        def sq(pos):
            return files[pos[1]] + str(8 - pos[0])

        if move.castling:
            return 'O-O' if move.castling == 'kingside' else 'O-O-O'
        s = sq(move.from_pos) + '-' + sq(move.to_pos)
        if move.promotion:
            s += '=' + move.promotion.name[0]
        return s
