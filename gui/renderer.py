"""Pygame GUI — board, pieces, selection highlights, side panel, promotion picker."""

import os

import pygame
import threading
import queue

from core.game  import Game
from core.move  import Move
from core.pieces import Queen, Rook, Bishop, Knight
from core.clock import ChessClock
from gui.ai_controller import AIController


class ChessGUI:
    # --- layout constants ----------------------------------------------
    BOARD_SIZE = 640
    SQ         = BOARD_SIZE // 8       # 80 px per square
    PANEL_W    = 220
    STATUS_H   = 50
    WIN_W      = BOARD_SIZE + PANEL_W  # 860
    WIN_H      = BOARD_SIZE + STATUS_H # 690

    # --- palette -------------------------------------------------------
    C_BG        = ( 28,  28,  35)
    C_LIGHT_SQ  = (240, 217, 181)
    C_DARK_SQ   = (181, 136,  99)
    C_PANEL     = ( 38,  38,  48)
    C_TEXT      = (230, 230, 230)
    C_ACCENT    = ( 80, 140, 220)

    def __init__(self, network, player_color, play_ai=False, ai_vs_ai=False,
                 clock=None, white_opening=None, black_opening=None):
        self.network      = network
        self.player_color = player_color
        self.play_ai      = play_ai
        self.ai_vs_ai     = ai_vs_ai
        self.flip_board   = (player_color == 'black')
        self.game         = Game()

        # Chess clock (None for unlimited)
        self.clock = clock

        # Opening preferences (passed to AI controllers)
        self.white_opening = white_opening
        self.black_opening = black_opening

        # selection state
        self.selected_pos       = None
        self.valid_moves        = []
        self.valid_dest_set     = set()
        self.pending_promotion  = None   # (base_move, [promo_moves]) or None

        # history-review state
        self.view_index         = None   # None = live; int = viewing after move[i]
        self.display_game       = None   # replayed Game for the viewed position
        self.move_rects         = []     # [(Rect, abs_index), …] rebuilt each frame
        self.history_scroll     = 0      # scroll offset for move history (0 = show from start)
        self.history_panel_rect = None   # rect for scroll detection

        # AI state
        self.ai_thinking        = False
        self.ai_move_result     = None

        # AI controllers (separate for each color)
        if ai_vs_ai:
            self.white_controller = AIController(color="white")
            self.black_controller = AIController(color="black")
            # Apply opening preferences
            if white_opening:
                self.white_controller._opening = white_opening
            if black_opening:
                self.black_controller._opening = black_opening
        elif play_ai:
            # AI plays the opposite color of the player
            if player_color == 'white':
                # Player is white, AI is black
                self.white_controller = None
                self.black_controller = AIController(color="black")
                if black_opening:
                    self.black_controller._opening = black_opening
            else:
                # Player is black, AI is white
                self.white_controller = AIController(color="white")
                self.black_controller = None
                if white_opening:
                    self.white_controller._opening = white_opening
        else:
            self.white_controller = None
            self.black_controller = None

        # network receive queue (filled by background thread)
        self.move_queue         = queue.Queue()
        self.running            = True
        self.return_to_menu     = False  # True = go back to menu instead of quitting

    # ==================================================================
    # Coordinate helpers
    # ==================================================================
    def _board_to_screen(self, row, col):
        if self.flip_board:
            return (7 - col) * self.SQ, (7 - row) * self.SQ
        return col * self.SQ, row * self.SQ

    def _screen_to_board(self, mx, my):
        if mx < 0 or mx >= self.BOARD_SIZE or my < 0 or my >= self.BOARD_SIZE:
            return None
        sc, sr = mx // self.SQ, my // self.SQ
        if self.flip_board:
            return (7 - sr, 7 - sc)
        return (sr, sc)

    # ==================================================================
    # History-review helpers
    # ==================================================================
    def _is_live(self):
        """True if viewing the current live position (not reviewing history)."""
        return self.view_index is None

    def _board_game(self):
        """Return the Game to use for board/highlight rendering."""
        return self.game if self._is_live() else self.display_game

    def _set_view(self, index):
        """Navigate to history[index], or back to live if it's the latest move."""
        if index is None or index >= len(self.game.move_history) - 1:
            self._go_live()
        else:
            self.view_index = index
            # replay moves to reconstruct the board at that point
            g = Game()
            for move in self.game.move_history[:index + 1]:
                g.execute_move(move)
            self.display_game = g
            self._clear_selection()

    def _go_live(self):
        """Return to the current live position."""
        self.view_index   = None
        self.display_game = None
        self._clear_selection()

    # ==================================================================
    # Main loop
    # ==================================================================
    def run(self):
        pygame.init()
        self.screen = pygame.display.set_mode((self.WIN_W, self.WIN_H))
        pygame.display.set_caption("Chess")

        self.font_status = pygame.font.SysFont('arial', 22, bold=True)
        self.font_small  = pygame.font.SysFont('arial', 18)
        self.font_label  = pygame.font.SysFont('arial', 14)

        self._load_piece_images()

        # Start AI controller windows
        if self.white_controller:
            self.white_controller.start()
        if self.black_controller:
            self.black_controller.start()

        self._start_network_listener()
        frame_clock = pygame.time.Clock()

        # Start the chess clock for white
        if self.clock:
            self.clock.start('white')

        while self.running:
            self._handle_events()
            self._check_network_moves()
            self._tick_clock()
            self._tick_ai()
            self._draw()
            frame_clock.tick(60)

        # Cleanup
        if self.white_controller:
            self.white_controller.stop()
        if self.black_controller:
            self.black_controller.stop()

        pygame.quit()

    # ==================================================================
    # Piece image loading
    # ==================================================================
    def _load_piece_images(self):
        """Load and scale all 12 piece PNGs.

        self.piece_images       — board size (SQ x SQ), keyed (color, name)
        self.piece_images_small — panel size (22 x 22), keyed (color, name)
        """
        _INITIALS = {'Pawn': 'P', 'Knight': 'N', 'Bishop': 'B',
                     'Rook': 'R', 'Queen': 'Q', 'King': 'K'}
        _COLORS   = {'white': 'W', 'black': 'B'}
        img_dir   = os.path.join(os.path.dirname(__file__), 'images')

        self.piece_images       = {}
        self.piece_images_small = {}

        for color in ('white', 'black'):
            for name, initial in _INITIALS.items():
                path = os.path.join(img_dir, f"Piece_{_COLORS[color]}{initial}.png")
                raw  = pygame.image.load(path).convert_alpha()
                self.piece_images[(color, name)]       = pygame.transform.smoothscale(raw, (self.SQ, self.SQ))
                self.piece_images_small[(color, name)] = pygame.transform.smoothscale(raw, (22, 22))

    # ==================================================================
    # Network listener  (background thread -> queue)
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
                        break   # disconnect
                except Exception:
                    break

        threading.Thread(target=_listen, daemon=True).start()

    def _check_network_moves(self):
        try:
            while not self.move_queue.empty():
                msg  = self.move_queue.get_nowait()
                move = Move.from_dict(msg)
                self.game.execute_move(move)
                # Press clock for opponent's move
                if self.clock:
                    self.clock.press()
                self._go_live()   # snap back to live position
        except queue.Empty:
            pass

    def _tick_clock(self):
        """Update chess clock and check for time forfeit."""
        if not self.clock or self.game.is_game_over():
            return

        # Only tick if we're in live view (not reviewing history)
        if not self._is_live():
            return

        # Update the clock
        flagged = self.clock.tick()

        # Check if someone ran out of time
        if flagged:
            self.game.game_over = True
            # The player who flagged loses
            self.game.winner = 'black' if flagged == 'white' else 'white'

    # ==================================================================
    # AI tick  (non-blocking: spawns thread, reads result next frame)
    # ==================================================================
    def _tick_ai(self):
        # Determine which controller to use based on current turn
        current_turn = self.game.current_turn

        if self.ai_vs_ai:
            # AI vs AI: use appropriate controller for current turn
            if self.game.is_game_over():
                return
            controller = self.white_controller if current_turn == 'white' else self.black_controller
        elif self.play_ai:
            # Play vs AI: AI plays the opposite color of the player
            if self.game.is_game_over():
                return
            # Check if it's the AI's turn (not the player's turn)
            if current_turn == self.player_color:
                return  # Player's turn, not AI's
            # Get the appropriate controller
            controller = self.white_controller if current_turn == 'white' else self.black_controller
            if controller is None:
                return  # No AI for this color
        else:
            # No AI mode
            return

        # result ready from previous frame?
        if self.ai_move_result is not None:
            self.game.execute_move(self.ai_move_result)
            # Press clock after AI move
            if self.clock:
                self.clock.press()
            self.ai_move_result = None
            self._go_live()   # snap back to live position
            return

        # kick off search
        if not self.ai_thinking:
            self.ai_thinking = True
            # Copy game state with history for opening book lookup
            game_copy = self.game.copy(include_history=True)

            # Get persistent AI instance from controller
            ai = controller.get_ai_instance()

            # Cap AI thinking time based on remaining clock time
            if self.clock and not self.clock.unlimited:
                remaining = self.clock.get_time(current_turn)
                # Reserve 0.5s buffer for move execution
                available = max(0.1, remaining - 0.5)
                # Use min of configured max_time and available time
                if ai.max_time:
                    effective_time = min(ai.max_time, available)
                else:
                    # No configured max_time, use smart allocation (10% of remaining)
                    effective_time = min(available, remaining * 0.1)
                original_max_time = ai.max_time
                ai.max_time = effective_time
            else:
                original_max_time = None

            def _compute():
                self.ai_move_result = ai.get_best_move(game_copy)
                # Restore original max_time
                if original_max_time is not None:
                    ai.max_time = original_max_time
                self.ai_thinking = False

            threading.Thread(target=_compute, daemon=True).start()

    # ==================================================================
    # Events
    # ==================================================================
    def _handle_events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.running = False
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                self._on_click(ev.pos)
            elif ev.type == pygame.MOUSEWHEEL:
                self._on_scroll(ev.y)
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_r:
                    self._restart()
                elif ev.key == pygame.K_ESCAPE:
                    # Return to main menu
                    self.running = False
                    self.return_to_menu = True

    def _on_scroll(self, direction):
        """Handle mouse wheel scroll for move history."""
        # Check if mouse is over the history panel
        mx, my = pygame.mouse.get_pos()
        if self.history_panel_rect and self.history_panel_rect.collidepoint(mx, my):
            # Scroll: direction > 0 = scroll up, < 0 = scroll down
            self.history_scroll -= direction * 3  # 3 moves per scroll tick
            # Clamp to valid range
            max_scroll = max(0, len(self.game.move_history) - 1)
            self.history_scroll = max(0, min(self.history_scroll, max_scroll))

    def _on_click(self, pos):
        mx, my = pos

        # --- promotion picker active? ---
        if self.pending_promotion is not None:
            self._handle_promo_click(mx, my)
            return

        # --- restart button? ---
        btn = pygame.Rect(self.BOARD_SIZE + 10, self.WIN_H - 40, 200, 30)
        if btn.collidepoint(mx, my):
            self._restart()
            return

        # --- move history click? ---
        for rect, abs_idx in self.move_rects:
            if rect.collidepoint(mx, my):
                self._set_view(abs_idx)
                return

        # --- board click ---
        sq = self._screen_to_board(mx, my)
        if sq is None:
            return

        # block all board interaction while reviewing history
        if not self._is_live():
            return

        if self.game.is_game_over():
            return

        # not your turn in network mode?
        if self.network and self.game.current_turn != self.player_color:
            return
        # AI's turn? (block when it's not the player's turn)
        if self.play_ai and self.game.current_turn != self.player_color:
            return
        if self.ai_vs_ai:
            return  # No human moves in AI vs AI mode

        row, col = sq

        # --- click on a valid destination ---
        if sq in self.valid_dest_set:
            matching = [m for m in self.valid_moves if m.to_pos == sq]
            promos   = [m for m in matching if m.promotion]
            if promos:
                # open promotion picker instead of moving immediately
                self.pending_promotion = (matching[0], promos)
                return
            self._execute_local(matching[0])
            return

        # --- click on own piece ---
        piece = self.game.board.get_piece(row, col)
        if piece and piece.color == self.game.current_turn:
            if self.network and piece.color != self.player_color:
                return
            self.selected_pos   = sq
            self.valid_moves    = self.game.get_legal_moves_for(piece)
            self.valid_dest_set = {m.to_pos for m in self.valid_moves}
        else:
            self._clear_selection()

    def _execute_local(self, move):
        self.game.execute_move(move)
        # Press clock after move
        if self.clock:
            self.clock.press()
        if self.network:
            self.network.send_move(move)
        self._clear_selection()

    def _handle_promo_click(self, mx, my):
        _, promos = self.pending_promotion
        pw = 4 * self.SQ
        px = (self.WIN_W - pw) // 2
        py = (self.WIN_H - self.SQ) // 2

        for i, move in enumerate(promos):
            rect = pygame.Rect(px + i * self.SQ, py, self.SQ, self.SQ)
            if rect.collidepoint(mx, my):
                self._execute_local(move)
                return

        # clicked outside — cancel
        self.pending_promotion = None
        self._clear_selection()

    def _clear_selection(self):
        self.selected_pos      = None
        self.valid_moves       = []
        self.valid_dest_set    = set()
        self.pending_promotion = None

    def _restart(self):
        self.game           = Game()
        self.ai_thinking    = False
        self.ai_move_result = None
        self.view_index     = None
        self.display_game   = None
        self.history_scroll = 0
        self._clear_selection()

        # Reset clock
        if self.clock:
            self.clock.reset()
            self.clock.start('white')

        # Reset AI instances so they pick fresh openings
        if self.white_controller:
            self.white_controller.reset_ai()
        if self.black_controller:
            self.black_controller.reset_ai()

    # ==================================================================
    # Drawing
    # ==================================================================
    def _draw(self):
        self.screen.fill(self.C_BG)
        self._draw_board()
        self._draw_highlights()
        self._draw_pieces()
        self._draw_valid_move_dots()
        if self.pending_promotion:
            self._draw_promotion_picker()
        self._draw_panel()
        self._draw_status_bar()
        pygame.display.flip()

    # --- board grid + labels -------------------------------------------
    def _draw_board(self):
        for r in range(8):
            for c in range(8):
                color = self.C_LIGHT_SQ if (r + c) % 2 == 0 else self.C_DARK_SQ
                px, py = self._board_to_screen(r, c)
                pygame.draw.rect(self.screen, color, (px, py, self.SQ, self.SQ))

        # file letters (a-h) and rank numbers (1-8)
        for i in range(8):
            fi     = (7 - i) if self.flip_board else i
            letter = chr(ord('a') + fi)
            surf   = self.font_label.render(letter, True, (180, 180, 180))
            self.screen.blit(surf, (i * self.SQ + self.SQ - 14, self.BOARD_SIZE - 16))

            num  = str(i + 1) if self.flip_board else str(8 - i)
            surf = self.font_label.render(num, True, (180, 180, 180))
            self.screen.blit(surf, (2, i * self.SQ + 2))

    # --- selection + check highlights ----------------------------------
    def _draw_highlights(self):
        bg = self._board_game()

        # selected square — green tint (only when live)
        if self.selected_pos and self._is_live():
            px, py = self._board_to_screen(*self.selected_pos)
            overlay = pygame.Surface((self.SQ, self.SQ), pygame.SRCALPHA)
            overlay.fill((100, 180, 80, 90))
            self.screen.blit(overlay, (px, py))

        # king in check — red tint
        if not bg.is_game_over():
            if bg.is_in_check(bg.current_turn):
                king_pos = bg.board.find_king(bg.current_turn)
                if king_pos:
                    px, py = self._board_to_screen(*king_pos)
                    overlay = pygame.Surface((self.SQ, self.SQ), pygame.SRCALPHA)
                    overlay.fill((200, 50, 50, 100))
                    self.screen.blit(overlay, (px, py))

    # --- piece images --------------------------------------------------
    def _draw_pieces(self):
        bg = self._board_game()
        for r in range(8):
            for c in range(8):
                piece = bg.board.get_piece(r, c)
                if piece is None:
                    continue
                px, py = self._board_to_screen(r, c)
                self.screen.blit(self.piece_images[(piece.color, piece.name)], (px, py))

    # --- valid-move indicators -----------------------------------------
    def _draw_valid_move_dots(self):
        if not self._is_live():
            return   # no move hints while reviewing history
        drawn = set()
        for move in self.valid_moves:
            if move.to_pos in drawn:
                continue
            drawn.add(move.to_pos)

            px, py  = self._board_to_screen(*move.to_pos)
            target  = self.game.board.get_piece(*move.to_pos)
            cx, cy  = px + self.SQ // 2, py + self.SQ // 2

            if target is not None or move.en_passant:
                # capture — semi-transparent red border ring
                overlay = pygame.Surface((self.SQ, self.SQ), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 0))
                pygame.draw.rect(overlay, (210, 70, 70, 140),
                                 (3, 3, self.SQ - 6, self.SQ - 6), 4, border_radius=4)
                self.screen.blit(overlay, (px, py))
            else:
                # quiet move — small blue dot
                pygame.draw.circle(self.screen, (60, 130, 210), (cx, cy), 12)

    # --- promotion picker overlay --------------------------------------
    def _draw_promotion_picker(self):
        _, promos = self.pending_promotion
        pw = 4 * self.SQ
        px = (self.WIN_W - pw) // 2
        py = (self.WIN_H - self.SQ) // 2

        # dark backdrop
        overlay = pygame.Surface((self.WIN_W, self.WIN_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))

        # title
        title = self.font_status.render("Choose Promotion", True, (255, 255, 255))
        self.screen.blit(title, title.get_rect(centerx=self.WIN_W // 2, bottom=py - 10))

        # figure out pawn colour from the move source
        p  = self.game.board.get_piece(*promos[0].from_pos)
        pc = p.color if p else 'white'

        for i, move in enumerate(promos):
            rx = px + i * self.SQ
            bg = self.C_LIGHT_SQ if i % 2 == 0 else self.C_DARK_SQ
            pygame.draw.rect(self.screen, bg, (rx, py, self.SQ, self.SQ))
            pygame.draw.rect(self.screen, (255, 255, 255),
                             (rx, py, self.SQ, self.SQ), 2)

            self.screen.blit(self.piece_images[(pc, move.promotion.name)], (rx, py))

            # piece name label below the square
            label = self.font_small.render(move.promotion.name, True, self.C_TEXT)
            self.screen.blit(label, label.get_rect(centerx=rx + self.SQ // 2,
                                                   top=py + self.SQ + 4))

    # --- right-side panel (turn, captures, move history) ---------------
    def _draw_panel(self):
        px = self.BOARD_SIZE
        pygame.draw.rect(self.screen, self.C_PANEL,
                         (px, 0, self.PANEL_W, self.BOARD_SIZE))

        y = 10

        # --- chess clock display (if active) ---
        if self.clock and not self.clock.unlimited:
            self._draw_clock_display(px, y)
            y += 90  # Space for both clocks

        # --- turn indicator ---
        if self._is_live():
            is_white_turn  = (self.game.current_turn == 'white')
            turn_bg        = (235, 235, 235) if is_white_turn else (50, 50, 55)
            turn_txt_color = ( 30,  30,  30) if is_white_turn else (220, 220, 220)
            turn_text      = f"{self.game.current_turn.capitalize()}'s Turn"
        else:
            turn_bg        = (60, 55, 80)
            turn_txt_color = (180, 160, 220)
            turn_text      = "Reviewing..."
        pygame.draw.rect(self.screen, turn_bg,
                         (px + 10, y, self.PANEL_W - 20, 36), border_radius=6)
        label = self.font_small.render(turn_text, True, turn_txt_color)
        self.screen.blit(label, label.get_rect(centerx=px + self.PANEL_W // 2,
                                               centery=y + 18))
        y += 52

        # --- captured pieces ---
        white_lost, black_lost = self._get_captured()

        self.screen.blit(
            self.font_label.render("Captured:", True, (160, 160, 160)),
            (px + 14, y))
        y += 20

        self.screen.blit(
            self.font_label.render("Black lost:", True, (140, 140, 140)),
            (px + 14, y))
        y += 18
        cx = px + 14
        for color, name in black_lost:
            self.screen.blit(self.piece_images_small[(color, name)], (cx, y - 2))
            cx += 24
        y += 24

        self.screen.blit(
            self.font_label.render("White lost:", True, (140, 140, 140)),
            (px + 14, y))
        y += 18
        cx = px + 14
        for color, name in white_lost:
            self.screen.blit(self.piece_images_small[(color, name)], (cx, y - 2))
            cx += 24
        y += 30

        # --- move history (scrollable, clickable) ---
        move_count = len(self.game.move_history)
        header_text = f"Moves ({move_count}):" if move_count else "Moves:"
        self.screen.blit(
            self.font_label.render(header_text, True, (160, 160, 160)),
            (px + 14, y))
        y += 20

        # Calculate visible area for move history
        history_top = y
        history_bottom = self.BOARD_SIZE - 35  # leave room for AI indicator
        visible_rows = (history_bottom - history_top) // 17
        self.history_panel_rect = pygame.Rect(px, history_top, self.PANEL_W, history_bottom - history_top)

        # Auto-scroll to latest move when live
        if self._is_live() and move_count > 0:
            # Keep the latest move visible
            self.history_scroll = max(0, move_count - visible_rows)
        elif not self._is_live() and self.view_index is not None:
            # When reviewing, keep viewed move visible
            if self.view_index < self.history_scroll:
                self.history_scroll = self.view_index
            elif self.view_index >= self.history_scroll + visible_rows:
                self.history_scroll = self.view_index - visible_rows + 1

        # Clamp scroll
        max_scroll = max(0, move_count - visible_rows)
        self.history_scroll = max(0, min(self.history_scroll, max_scroll))

        self.move_rects = []
        history = self.game.move_history

        # Draw visible moves
        for i in range(self.history_scroll, min(self.history_scroll + visible_rows, move_count)):
            move = history[i]
            move_num = i + 1
            text = f"{move_num}. {self._move_to_str(move)}"

            # highlight the move we're currently viewing
            if self._is_live():
                is_current = (i == move_count - 1)
            else:
                is_current = (i == self.view_index)

            row_rect = pygame.Rect(px + 6, y - 1, self.PANEL_W - 12, 17)
            if is_current:
                pygame.draw.rect(self.screen, (50, 60, 85), row_rect, border_radius=3)
                color = self.C_ACCENT
            else:
                color = self.C_TEXT

            surf = self.font_label.render(text, True, color)
            self.screen.blit(surf, (px + 14, y))

            # store rect for click detection
            self.move_rects.append((row_rect, i))
            y += 17

        # Draw scroll indicators if needed
        if self.history_scroll > 0:
            # Up arrow indicator
            arrow = self.font_label.render("^ more ^", True, (120, 120, 130))
            self.screen.blit(arrow, arrow.get_rect(centerx=px + self.PANEL_W // 2, top=history_top - 16))
        if self.history_scroll + visible_rows < move_count:
            # Down arrow indicator
            arrow = self.font_label.render("v more v", True, (120, 120, 130))
            self.screen.blit(arrow, arrow.get_rect(centerx=px + self.PANEL_W // 2, top=history_bottom))

        # --- "AI thinking…" indicator ---
        if self.ai_thinking:
            if self.ai_vs_ai:
                color = self.game.current_turn.capitalize()
                text = f"{color} AI thinking..."
            else:
                text = "AI thinking..."
            t = self.font_small.render(text, True, (220, 180, 60))
            self.screen.blit(t, (px + 14, self.BOARD_SIZE - 30))

    # --- chess clock display ---------------------------------------------
    def _draw_clock_display(self, px, y):
        """Draw the chess clock for both players."""
        clock_font = pygame.font.SysFont('consolas', 24, bold=True)

        for color in ('white', 'black'):
            remaining = self.clock.get_time(color)
            time_str = ChessClock.format_time(remaining)
            is_active = (self.clock.active_color == color and self._is_live())
            is_low = self.clock.is_low_time(color)
            is_flagged = self.clock.is_flagged(color)

            # Background color based on state
            if is_flagged:
                bg_color = (180, 40, 40)  # Red for flagged
            elif is_low:
                # Flash red background when low on time
                import time
                flash = int(time.time() * 4) % 2 == 0
                bg_color = (180, 50, 50) if flash else (120, 40, 40)
            elif is_active:
                bg_color = (50, 120, 60)  # Green for active
            else:
                bg_color = (50, 50, 55)  # Gray for inactive

            # Text color
            if is_flagged:
                txt_color = (255, 255, 255)
            elif is_low:
                txt_color = (255, 220, 220)
            elif is_active:
                txt_color = (220, 255, 220)
            else:
                txt_color = (180, 180, 180)

            # Draw clock box
            box_rect = pygame.Rect(px + 10, y, self.PANEL_W - 20, 38)
            pygame.draw.rect(self.screen, bg_color, box_rect, border_radius=6)
            pygame.draw.rect(self.screen, (80, 80, 90), box_rect, 1, border_radius=6)

            # Draw piece icon
            piece_icon = self.piece_images_small[(color, 'King')]
            self.screen.blit(piece_icon, (px + 18, y + 8))

            # Draw time
            time_surf = clock_font.render(time_str, True, txt_color)
            self.screen.blit(time_surf, time_surf.get_rect(right=px + self.PANEL_W - 18, centery=y + 19))

            y += 42

    # --- bottom status bar + restart button ----------------------------
    def _draw_status_bar(self):
        y = self.BOARD_SIZE
        pygame.draw.rect(self.screen, (22, 22, 28),
                         (0, y, self.WIN_W, self.STATUS_H))

        bg = self._board_game()

        # Check for time forfeit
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
            color = self.C_TEXT

        surf = self.font_status.render(status, True, color)
        self.screen.blit(surf, surf.get_rect(left=16, centery=y + self.STATUS_H // 2))

        # restart button
        btn   = pygame.Rect(self.BOARD_SIZE + 10, y + 10, 200, 30)
        mouse = pygame.mouse.get_pos()
        btn_color = (70, 110, 180) if btn.collidepoint(mouse) else (55, 85, 140)
        pygame.draw.rect(self.screen, btn_color, btn, border_radius=5)
        pygame.draw.rect(self.screen, (100, 140, 220), btn, 1, border_radius=5)
        label = self.font_small.render("Restart  [R]", True, (255, 255, 255))
        self.screen.blit(label, label.get_rect(center=btn.center))

    # ==================================================================
    # Helpers
    # ==================================================================
    def _get_captured(self):
        """Diff viewed board vs starting counts to find captured pieces."""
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
