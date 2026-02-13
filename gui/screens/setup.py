"""Game setup screen with time control, color selection, openings, and profile pictures."""

import pygame
from gui.screens.base import BaseScreen
from gui.app import ProfilePic


class SetupScreen(BaseScreen):
    """Setup screen for time control, color selection, AI openings, and profile pictures."""

    MAX_TIME_ITEMS = 10
    MAX_OPENING_ITEMS = 8

    def __init__(self, app, mode='ai'):
        super().__init__(app)
        self.mode = mode  # 'ai', 'ai_vs_ai', or 'host'

        # Load available options
        from core.clock import get_time_control_names
        from ai.openings import get_opening_names

        self.time_controls = get_time_control_names()
        self.openings = get_opening_names()

        # Current selections
        self.time_idx = 4  # Default: Blitz 5+0
        self.player_color = 'white'
        self.white_opening_idx = 0
        self.black_opening_idx = 0

        # Profile picture selections
        self.white_profile = None
        self.black_profile = None

        # Dropdown states
        self.time_dropdown_open = False
        self.white_dropdown_open = False
        self.black_dropdown_open = False
        self.time_scroll = 0
        self.white_scroll = 0
        self.black_scroll = 0

        # Profile selection modal
        self.profile_modal_open = False
        self.profile_modal_target = None  # 'white' or 'black'
        self.profile_modal_gender = 'male'
        self.profile_modal_scroll = 0

        # UI elements (rebuilt on resize)
        self._rebuild_ui()

    def _rebuild_ui(self):
        """Rebuild UI element positions based on current layout."""
        layout = self.app.layout
        center_x = layout.win_w // 2
        box_w = min(260, layout.win_w - 200)

        # Calculate y positions
        y = 90
        self.time_box = pygame.Rect(center_x - box_w // 2 + 50, y, box_w, 36)
        y += 60

        self.color_white_btn = pygame.Rect(center_x - 70, y, 60, 36)
        self.color_black_btn = pygame.Rect(center_x + 10, y, 60, 36)
        y += 50

        # Profile buttons (new)
        self.white_profile_btn = pygame.Rect(center_x - box_w // 2 + 50, y, 70, 70)
        self.white_profile_label_y = y
        y += 90

        self.white_opening_box = pygame.Rect(center_x - box_w // 2 + 50, y, box_w, 36)
        y += 60

        self.black_profile_btn = pygame.Rect(center_x - box_w // 2 + 50, y, 70, 70)
        self.black_profile_label_y = y
        y += 90

        self.black_opening_box = pygame.Rect(center_x - box_w // 2 + 50, y, box_w, 36)
        y += 60

        self.start_btn = pygame.Rect(center_x - 100, min(y + 20, layout.win_h - 80), 200, 48)

    def on_enter(self):
        # Reset selections
        self.time_dropdown_open = False
        self.white_dropdown_open = False
        self.black_dropdown_open = False
        self.profile_modal_open = False

    def on_resize(self):
        self._rebuild_ui()

    def handle_event(self, event):
        if self.profile_modal_open:
            self._handle_profile_modal_event(event)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._go_back()

        elif event.type == pygame.MOUSEWHEEL:
            self._handle_scroll(event.y)

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._handle_click(event.pos)

    def _handle_scroll(self, direction):
        if self.time_dropdown_open:
            self.time_scroll = max(0, min(
                self.time_scroll - direction,
                len(self.time_controls) - self.MAX_TIME_ITEMS
            ))
        elif self.white_dropdown_open:
            self.white_scroll = max(0, min(
                self.white_scroll - direction,
                len(self.openings) - self.MAX_OPENING_ITEMS
            ))
        elif self.black_dropdown_open:
            self.black_scroll = max(0, min(
                self.black_scroll - direction,
                len(self.openings) - self.MAX_OPENING_ITEMS
            ))

    def _handle_click(self, pos):
        clicked_dropdown = False

        # Color buttons (AI mode only)
        if self.mode == 'ai':
            if self.color_white_btn.collidepoint(pos):
                self.player_color = 'white'
                self._close_dropdowns()
                return
            elif self.color_black_btn.collidepoint(pos):
                self.player_color = 'black'
                self._close_dropdowns()
                return

        # Profile picture buttons
        if self._show_white_profile() and self.white_profile_btn.collidepoint(pos):
            self._open_profile_modal('white')
            return
        if self._show_black_profile() and self.black_profile_btn.collidepoint(pos):
            self._open_profile_modal('black')
            return

        # Time control dropdown
        if self.time_box.collidepoint(pos):
            self.time_dropdown_open = not self.time_dropdown_open
            self.white_dropdown_open = False
            self.black_dropdown_open = False
            clicked_dropdown = True
        elif self.time_dropdown_open:
            for i in range(min(self.MAX_TIME_ITEMS, len(self.time_controls) - self.time_scroll)):
                item_rect = pygame.Rect(
                    self.time_box.x, self.time_box.bottom + i * 26,
                    self.time_box.width, 26
                )
                if item_rect.collidepoint(pos):
                    self.time_idx = i + self.time_scroll
                    self.time_dropdown_open = False
                    clicked_dropdown = True
                    break

        # White opening dropdown
        if self._show_white_opening() and self.white_opening_box.collidepoint(pos):
            self.white_dropdown_open = not self.white_dropdown_open
            self.time_dropdown_open = False
            self.black_dropdown_open = False
            clicked_dropdown = True
        elif self.white_dropdown_open:
            for i in range(min(self.MAX_OPENING_ITEMS, len(self.openings) - self.white_scroll)):
                item_rect = pygame.Rect(
                    self.white_opening_box.x, self.white_opening_box.bottom + i * 24,
                    self.white_opening_box.width, 24
                )
                if item_rect.collidepoint(pos):
                    self.white_opening_idx = i + self.white_scroll
                    self.white_dropdown_open = False
                    clicked_dropdown = True
                    break

        # Black opening dropdown
        if self._show_black_opening() and self.black_opening_box.collidepoint(pos):
            self.black_dropdown_open = not self.black_dropdown_open
            self.time_dropdown_open = False
            self.white_dropdown_open = False
            clicked_dropdown = True
        elif self.black_dropdown_open:
            for i in range(min(self.MAX_OPENING_ITEMS, len(self.openings) - self.black_scroll)):
                item_rect = pygame.Rect(
                    self.black_opening_box.x, self.black_opening_box.bottom + i * 24,
                    self.black_opening_box.width, 24
                )
                if item_rect.collidepoint(pos):
                    self.black_opening_idx = i + self.black_scroll
                    self.black_dropdown_open = False
                    clicked_dropdown = True
                    break

        # Start button
        if self.start_btn.collidepoint(pos) and not clicked_dropdown:
            self._start_game()
            return

        # Close dropdowns if clicked elsewhere
        if not clicked_dropdown:
            self._close_dropdowns()

    def _close_dropdowns(self):
        self.time_dropdown_open = False
        self.white_dropdown_open = False
        self.black_dropdown_open = False

    def _show_white_opening(self):
        if self.mode == 'ai_vs_ai':
            return True
        if self.mode == 'ai':
            return self.player_color == 'black'
        return False

    def _show_black_opening(self):
        if self.mode == 'ai_vs_ai':
            return True
        if self.mode == 'ai':
            return self.player_color == 'white'
        return False

    def _show_white_profile(self):
        # Show profile selection for human player or AI vs AI
        if self.mode == 'ai_vs_ai':
            return True
        if self.mode == 'ai':
            return self.player_color == 'white'
        if self.mode == 'host':
            return True  # Host is always white
        return False

    def _show_black_profile(self):
        if self.mode == 'ai_vs_ai':
            return True
        if self.mode == 'ai':
            return self.player_color == 'black'
        return False  # In host mode, black is opponent

    def _open_profile_modal(self, target):
        self.profile_modal_open = True
        self.profile_modal_target = target
        self.profile_modal_scroll = 0
        self.profile_modal_gender = 'male'

    def _handle_profile_modal_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.profile_modal_open = False
            return

        if event.type == pygame.MOUSEWHEEL:
            # Scroll the face grid
            max_scroll = max(0, 11 - 5)  # 11 rows, 5 visible
            self.profile_modal_scroll = max(0, min(
                self.profile_modal_scroll - event.y,
                max_scroll
            ))
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._handle_profile_modal_click(event.pos)

    def _handle_profile_modal_click(self, pos):
        layout = self.app.layout
        modal_w, modal_h = min(450, layout.win_w - 40), min(380, layout.win_h - 40)
        modal_x = (layout.win_w - modal_w) // 2
        modal_y = (layout.win_h - modal_h) // 2

        # Check if click is outside modal
        modal_rect = pygame.Rect(modal_x, modal_y, modal_w, modal_h)
        if not modal_rect.collidepoint(pos):
            self.profile_modal_open = False
            return

        # Gender tabs (must match draw positions at modal_y + 40)
        tab_y = modal_y + 40
        male_tab = pygame.Rect(modal_x + 20, tab_y, 80, 28)
        female_tab = pygame.Rect(modal_x + 110, tab_y, 80, 28)

        if male_tab.collidepoint(pos):
            self.profile_modal_gender = 'male'
            return
        if female_tab.collidepoint(pos):
            self.profile_modal_gender = 'female'
            return

        # Face grid (must match draw position at modal_y + 80)
        grid_x = modal_x + 20
        grid_y = modal_y + 80
        face_w, face_h = 48, 52
        padding = 4

        for row in range(5):  # Visible rows
            for col in range(8):
                actual_row = row + self.profile_modal_scroll
                if actual_row >= 11:
                    continue

                x = grid_x + col * (face_w + padding)
                y = grid_y + row * (face_h + padding)
                face_rect = pygame.Rect(x, y, face_w, face_h)

                if face_rect.collidepoint(pos):
                    profile = ProfilePic(self.profile_modal_gender, actual_row, col)
                    if self.profile_modal_target == 'white':
                        self.white_profile = profile
                    else:
                        self.black_profile = profile
                    self.profile_modal_open = False
                    return

    def _go_back(self):
        from gui.screens.menu import MenuScreen
        self.app.switch_screen(MenuScreen)

    def _start_game(self):
        from core.clock import get_time_control, ChessClock

        # Build setup config
        setup = {
            'time_control': self.time_controls[self.time_idx],
            'player_color': self.player_color if self.mode == 'ai' else 'white',
        }

        if self._show_white_opening():
            setup['white_opening'] = self.openings[self.white_opening_idx]
        if self._show_black_opening():
            setup['black_opening'] = self.openings[self.black_opening_idx]

        # Create clock
        initial_time, increment = get_time_control(setup['time_control'])
        if initial_time is not None:
            self.app.game_clock = ChessClock(initial_time, increment)

        # Store in app state
        self.app.player_color = setup['player_color']
        self.app.white_opening = setup.get('white_opening')
        self.app.black_opening = setup.get('black_opening')
        self.app.play_ai = (self.mode == 'ai')
        self.app.ai_vs_ai = (self.mode == 'ai_vs_ai')
        self.app.setup_config = setup

        # Set profile pictures (random if not selected)
        pm = self.app.profile_manager
        if self._show_white_profile():
            self.app.white_profile = self.white_profile or pm.get_random()
        else:
            self.app.white_profile = pm.get_random()

        if self._show_black_profile():
            self.app.black_profile = self.black_profile or pm.get_random()
        else:
            self.app.black_profile = pm.get_random()

        # Next screen depends on mode
        if self.mode == 'host':
            from network.server import ChessServer
            from gui.screens.waiting import WaitingScreen
            from gui.screens.error import ErrorScreen

            server = ChessServer()
            if not server.start():
                self.app.switch_screen(ErrorScreen, message="Failed to start server!")
                return

            self.app.switch_screen(WaitingScreen, server=server)
        else:
            # AI or AI vs AI - go to countdown
            from gui.screens.countdown import CountdownScreen
            self.app.switch_screen(CountdownScreen)

    def update(self, dt):
        pass

    def draw(self, surface):
        surface.fill(self.app.C_BG)
        mouse = pygame.mouse.get_pos()

        layout = self.app.layout
        center_x = layout.win_w // 2

        # Title
        font_title = self.app.get_font('status')
        title = font_title.render("Game Setup", True, self.app.C_TEXT)
        surface.blit(title, title.get_rect(centerx=center_x, top=25))

        # Time Control
        font_label = self.app.get_font('small')
        label = font_label.render("Time Control:", True, (180, 180, 180))
        surface.blit(label, (self.time_box.x - 110, self.time_box.y + 8))
        self._draw_dropdown_box(surface, self.time_box, self.time_controls[self.time_idx],
                                mouse, self.time_dropdown_open)

        # Color selection (AI mode only)
        if self.mode == 'ai':
            label = font_label.render("Play as:", True, (180, 180, 180))
            surface.blit(label, (self.color_white_btn.x - 70, self.color_white_btn.y + 8))

            # White button
            is_white = (self.player_color == 'white')
            bg = (80, 130, 80) if is_white else (50, 55, 65)
            pygame.draw.rect(surface, bg, self.color_white_btn, border_radius=6)
            border_color = (120, 180, 120) if is_white else (70, 80, 100)
            pygame.draw.rect(surface, border_color, self.color_white_btn, 2, border_radius=6)
            txt = font_label.render("W", True, (255, 255, 255) if is_white else (180, 180, 180))
            surface.blit(txt, txt.get_rect(center=self.color_white_btn.center))

            # Black button
            is_black = (self.player_color == 'black')
            bg = (80, 130, 80) if is_black else (50, 55, 65)
            pygame.draw.rect(surface, bg, self.color_black_btn, border_radius=6)
            border_color = (120, 180, 120) if is_black else (70, 80, 100)
            pygame.draw.rect(surface, border_color, self.color_black_btn, 2, border_radius=6)
            txt = font_label.render("B", True, (255, 255, 255) if is_black else (180, 180, 180))
            surface.blit(txt, txt.get_rect(center=self.color_black_btn.center))

        # White section
        self._draw_player_section(surface, 'white', mouse)

        # Black section
        self._draw_player_section(surface, 'black', mouse)

        # Start button
        hovered = self.start_btn.collidepoint(mouse)
        bg = (70, 130, 70) if hovered else (50, 100, 50)
        pygame.draw.rect(surface, bg, self.start_btn, border_radius=8)
        pygame.draw.rect(surface, (80, 160, 80), self.start_btn, 2, border_radius=8)
        font_btn = self.app.get_font('small')
        btn_text = font_btn.render("Start Game", True, (255, 255, 255))
        surface.blit(btn_text, btn_text.get_rect(center=self.start_btn.center))

        # Hint
        font_hint = self.app.get_font('hint')
        hint = font_hint.render("Esc to go back", True, (120, 120, 130))
        surface.blit(hint, hint.get_rect(centerx=center_x, top=self.start_btn.bottom + 10))

        # Draw dropdowns last (highest z-index)
        if self.time_dropdown_open:
            self._draw_dropdown_items(surface, self.time_box, self.time_controls,
                                      self.time_idx, self.time_scroll, self.MAX_TIME_ITEMS, mouse)
        if self.white_dropdown_open and self._show_white_opening():
            self._draw_dropdown_items(surface, self.white_opening_box, self.openings,
                                      self.white_opening_idx, self.white_scroll, self.MAX_OPENING_ITEMS, mouse)
        if self.black_dropdown_open and self._show_black_opening():
            self._draw_dropdown_items(surface, self.black_opening_box, self.openings,
                                      self.black_opening_idx, self.black_scroll, self.MAX_OPENING_ITEMS, mouse)

        # Profile selection modal (topmost)
        if self.profile_modal_open:
            self._draw_profile_modal(surface, mouse)

    def _draw_player_section(self, surface, color, mouse):
        font_label = self.app.get_font('small')
        font_hint = self.app.get_font('hint')

        if color == 'white':
            profile_btn = self.white_profile_btn
            label_y = self.white_profile_label_y
            opening_box = self.white_opening_box
            opening_idx = self.white_opening_idx
            show_opening = self._show_white_opening()
            show_profile = self._show_white_profile()
            profile = self.white_profile

            if self.mode == 'ai':
                if self.player_color == 'white':
                    header = "White: You"
                    header_color = (180, 220, 180)
                else:
                    header = "White AI"
                    header_color = self.app.C_TEXT
            elif self.mode == 'ai_vs_ai':
                header = "White AI"
                header_color = self.app.C_TEXT
            else:
                header = "White: You (Host)"
                header_color = (180, 220, 180)
        else:
            profile_btn = self.black_profile_btn
            label_y = self.black_profile_label_y
            opening_box = self.black_opening_box
            opening_idx = self.black_opening_idx
            show_opening = self._show_black_opening()
            show_profile = self._show_black_profile()
            profile = self.black_profile

            if self.mode == 'ai':
                if self.player_color == 'black':
                    header = "Black: You"
                    header_color = (180, 220, 180)
                else:
                    header = "Black AI"
                    header_color = self.app.C_TEXT
            elif self.mode == 'ai_vs_ai':
                header = "Black AI"
                header_color = self.app.C_TEXT
            else:
                header = "Black: Opponent"
                header_color = (180, 180, 220)

        # Header
        header_surf = font_label.render(header, True, header_color)
        surface.blit(header_surf, (profile_btn.x - 110, label_y))

        # Profile picture button
        if show_profile:
            pygame.draw.rect(surface, (50, 55, 65), profile_btn, border_radius=6)
            pygame.draw.rect(surface, self.app.C_ACCENT, profile_btn, 2, border_radius=6)

            if profile:
                face = self.app.profile_manager.get_face(profile, (60, 65))
                if face:
                    surface.blit(face, (profile_btn.x + 5, profile_btn.y + 2))
            else:
                # Placeholder
                txt = font_hint.render("Choose", True, (150, 150, 160))
                surface.blit(txt, txt.get_rect(center=profile_btn.center))

        # Opening dropdown
        if show_opening:
            label = font_label.render("Opening:", True, (160, 160, 160))
            surface.blit(label, (opening_box.x - 80, opening_box.y + 8))
            self._draw_dropdown_box(surface, opening_box, self.openings[opening_idx],
                                    mouse, (self.white_dropdown_open if color == 'white' else self.black_dropdown_open))

    def _draw_dropdown_box(self, surface, box, selected, mouse, is_open):
        font = self.app.get_font('hint')
        hovered = box.collidepoint(mouse)
        bg = (55, 60, 75) if hovered else (45, 50, 60)
        pygame.draw.rect(surface, bg, box, border_radius=6)
        pygame.draw.rect(surface, (80, 100, 140), box, 2, border_radius=6)

        text = font.render(selected[:25], True, (220, 220, 220))
        surface.blit(text, (box.x + 10, box.y + 10))

        arrow = font.render("v" if not is_open else "^", True, (150, 150, 160))
        surface.blit(arrow, (box.right - 20, box.y + 10))

    def _draw_dropdown_items(self, surface, box, options, selected_idx, scroll, max_visible, mouse):
        font = self.app.get_font('hint')
        visible_count = min(max_visible, len(options) - scroll)
        item_h = 24
        dropdown_h = visible_count * item_h + 4

        # Background
        pygame.draw.rect(surface, (35, 40, 50), (box.x - 2, box.bottom - 2, box.width + 4, dropdown_h + 4))
        pygame.draw.rect(surface, (70, 90, 120), (box.x - 2, box.bottom - 2, box.width + 4, dropdown_h + 4), 1)

        for i in range(visible_count):
            actual_idx = i + scroll
            item_rect = pygame.Rect(box.x, box.bottom + i * item_h, box.width, item_h)

            if item_rect.collidepoint(mouse):
                pygame.draw.rect(surface, (60, 70, 90), item_rect)
            elif actual_idx == selected_idx:
                pygame.draw.rect(surface, (50, 60, 75), item_rect)

            item_text = font.render(options[actual_idx][:30], True, (200, 200, 200))
            surface.blit(item_text, (item_rect.x + 10, item_rect.y + 4))

    def _draw_profile_modal(self, surface, mouse):
        layout = self.app.layout
        modal_w, modal_h = min(450, layout.win_w - 40), min(380, layout.win_h - 40)
        modal_x = (layout.win_w - modal_w) // 2
        modal_y = (layout.win_h - modal_h) // 2

        # Dark overlay
        overlay = pygame.Surface((layout.win_w, layout.win_h), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        surface.blit(overlay, (0, 0))

        # Modal background
        pygame.draw.rect(surface, (40, 40, 50), (modal_x, modal_y, modal_w, modal_h), border_radius=10)
        pygame.draw.rect(surface, self.app.C_ACCENT, (modal_x, modal_y, modal_w, modal_h), 2, border_radius=10)

        font = self.app.get_font('small')
        font_hint = self.app.get_font('hint')

        # Title
        title = font.render("Choose Profile Picture", True, self.app.C_TEXT)
        surface.blit(title, title.get_rect(centerx=modal_x + modal_w // 2, top=modal_y + 10))

        # Gender tabs
        tab_y = modal_y + 40
        for gender, x_off in [('male', 20), ('female', 110)]:
            tab = pygame.Rect(modal_x + x_off, tab_y, 80, 28)
            is_selected = (self.profile_modal_gender == gender)
            bg = (70, 100, 140) if is_selected else (50, 55, 65)
            pygame.draw.rect(surface, bg, tab, border_radius=4)
            txt = font_hint.render(gender.capitalize(), True, self.app.C_TEXT)
            surface.blit(txt, txt.get_rect(center=tab.center))

        # Face grid
        grid_x = modal_x + 20
        grid_y = modal_y + 80
        face_w, face_h = 48, 52
        padding = 4

        for row in range(5):
            for col in range(8):
                actual_row = row + self.profile_modal_scroll
                if actual_row >= 11:
                    continue

                x = grid_x + col * (face_w + padding)
                y = grid_y + row * (face_h + padding)

                profile = ProfilePic(self.profile_modal_gender, actual_row, col)
                face = self.app.profile_manager.get_face(profile, (face_w, face_h))

                face_rect = pygame.Rect(x, y, face_w, face_h)
                if face_rect.collidepoint(mouse):
                    pygame.draw.rect(surface, self.app.C_ACCENT, face_rect.inflate(4, 4), 2, border_radius=2)

                if face:
                    surface.blit(face, (x, y))

        # Scroll hint
        if self.profile_modal_scroll > 0 or self.profile_modal_scroll < 6:
            hint = font_hint.render("Scroll to see more", True, (120, 120, 130))
            surface.blit(hint, hint.get_rect(centerx=modal_x + modal_w // 2, bottom=modal_y + modal_h - 10))
