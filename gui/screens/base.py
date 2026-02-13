"""Base screen interface for all game screens."""

from abc import ABC, abstractmethod


class BaseScreen(ABC):
    """Abstract base class for all screen states.

    Screens manage their own rendering and event handling while
    the GameApp manages the window and screen transitions.
    """

    def __init__(self, app):
        """Initialize the screen with a reference to the app.

        Args:
            app: The GameApp instance for accessing shared state and screen switching.
        """
        self.app = app

    def on_enter(self):
        """Called when this screen becomes active.

        Override to initialize screen-specific state.
        """
        pass

    def on_exit(self):
        """Called when leaving this screen.

        Override to cleanup screen-specific resources.
        """
        pass

    def on_resize(self):
        """Called when the window is resized.

        Override to handle resize-specific updates (e.g., invalidating caches).
        """
        pass

    @abstractmethod
    def handle_event(self, event):
        """Handle a pygame event.

        Args:
            event: The pygame event to handle.
        """
        pass

    @abstractmethod
    def update(self, dt):
        """Update screen state.

        Args:
            dt: Delta time in seconds since last update.
        """
        pass

    @abstractmethod
    def draw(self, surface):
        """Draw the screen.

        Args:
            surface: The pygame surface to draw on.
        """
        pass

    # Helper methods for common UI elements

    def draw_button(self, surface, rect, text, hovered=False, font_name='button'):
        """Draw a standard button.

        Args:
            surface: Surface to draw on.
            rect: pygame.Rect for button bounds.
            text: Button label text.
            hovered: Whether the button is hovered.
            font_name: Name of font to use.

        Returns:
            The rect used for click detection.
        """
        bg = (70, 115, 185) if hovered else (48, 68, 100)
        import pygame
        pygame.draw.rect(surface, bg, rect, border_radius=8)
        pygame.draw.rect(surface, self.app.C_ACCENT, rect, 2, border_radius=8)

        font = self.app.get_font(font_name)
        label = font.render(text, True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=rect.center))

        return rect

    def draw_text_centered(self, surface, text, y, font_name='small', color=None):
        """Draw centered text at a given y position.

        Args:
            surface: Surface to draw on.
            text: Text to draw.
            y: Y position for the text center.
            font_name: Name of font to use.
            color: Text color (default: C_TEXT).
        """
        if color is None:
            color = self.app.C_TEXT
        font = self.app.get_font(font_name)
        rendered = font.render(text, True, color)
        x = surface.get_width() // 2
        surface.blit(rendered, rendered.get_rect(centerx=x, centery=y))
