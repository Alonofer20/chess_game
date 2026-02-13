"""Chess Clock — Time control for chess games.

Supports standard time controls with optional increment:
- Bullet (1+0, 2+1)
- Blitz (3+0, 3+2, 5+0, 5+3)
- Rapid (10+0, 15+10)
- Classical (30+0)
- Unlimited (no clock)
"""

import time


# Predefined time controls: (name, initial_seconds, increment_seconds)
TIME_CONTROLS = [
    ("Bullet 1+0", 60, 0),
    ("Bullet 2+1", 120, 1),
    ("Blitz 3+0", 180, 0),
    ("Blitz 3+2", 180, 2),
    ("Blitz 5+0", 300, 0),
    ("Blitz 5+3", 300, 3),
    ("Rapid 10+0", 600, 0),
    ("Rapid 15+10", 900, 10),
    ("Classical 30+0", 1800, 0),
    ("Unlimited", None, 0),
]


def get_time_control_names():
    """Return list of time control display names."""
    return [tc[0] for tc in TIME_CONTROLS]


def get_time_control(name):
    """Get (initial_time, increment) for a time control name."""
    for tc_name, initial, increment in TIME_CONTROLS:
        if tc_name == name:
            return (initial, increment)
    return (None, 0)  # Default to unlimited


class ChessClock:
    """Chess clock with support for increment time controls."""

    def __init__(self, initial_time, increment=0):
        """Initialize the chess clock.

        Args:
            initial_time: Starting time in seconds for each player, or None for unlimited
            increment: Seconds added after each move (Fischer increment)
        """
        self.initial_time = initial_time
        self.increment = increment

        # Time remaining for each player (in seconds)
        self.white_time = initial_time if initial_time else float('inf')
        self.black_time = initial_time if initial_time else float('inf')

        # Which clock is currently running
        self.active_color = None  # 'white' | 'black' | None (paused/not started)

        # Timestamp of last tick update
        self.last_tick = None

        # Has the clock been started?
        self.started = False

        # Is this an unlimited game?
        self.unlimited = initial_time is None

    def start(self, first_color='white'):
        """Start the clock for the first player.

        Args:
            first_color: Which color moves first ('white' or 'black')
        """
        if self.unlimited:
            return

        self.active_color = first_color
        self.last_tick = time.time()
        self.started = True

    def tick(self):
        """Update the running clock. Call this every frame.

        Returns:
            The color that flagged (ran out of time), or None
        """
        if self.unlimited or self.active_color is None:
            return None

        now = time.time()
        elapsed = now - self.last_tick
        self.last_tick = now

        # Decrement active player's time
        if self.active_color == 'white':
            self.white_time -= elapsed
            if self.white_time <= 0:
                self.white_time = 0
                return 'white'
        else:
            self.black_time -= elapsed
            if self.black_time <= 0:
                self.black_time = 0
                return 'black'

        return None

    def press(self):
        """Player made a move — switch clocks and apply increment.

        Call this after a move is executed to:
        1. Stop the current player's clock
        2. Add increment to the player who just moved
        3. Start the opponent's clock
        """
        if self.unlimited or self.active_color is None:
            return

        # Apply increment to the player who just moved
        if self.active_color == 'white':
            self.white_time += self.increment
            self.active_color = 'black'
        else:
            self.black_time += self.increment
            self.active_color = 'white'

        self.last_tick = time.time()

    def pause(self):
        """Pause the clock (e.g., during game review or pause)."""
        if self.unlimited:
            return

        # Update time one last time before pausing
        if self.active_color:
            self.tick()
        self.active_color = None

    def resume(self, color):
        """Resume the clock for a specific color."""
        if self.unlimited:
            return

        self.active_color = color
        self.last_tick = time.time()

    def get_time(self, color):
        """Get remaining time for a color in seconds.

        Args:
            color: 'white' or 'black'

        Returns:
            Remaining time in seconds, or float('inf') for unlimited
        """
        if self.unlimited:
            return float('inf')

        return self.white_time if color == 'white' else self.black_time

    def set_time(self, color, seconds):
        """Set the remaining time for a color (used for network sync).

        Args:
            color: 'white' or 'black'
            seconds: New time in seconds
        """
        if self.unlimited:
            return

        if color == 'white':
            self.white_time = seconds
        else:
            self.black_time = seconds

    def is_flagged(self, color):
        """Check if a color has run out of time.

        Args:
            color: 'white' or 'black'

        Returns:
            True if the player has flagged (time <= 0)
        """
        if self.unlimited:
            return False

        t = self.white_time if color == 'white' else self.black_time
        return t <= 0

    def is_low_time(self, color, threshold=10.0):
        """Check if a color is in time trouble.

        Args:
            color: 'white' or 'black'
            threshold: Time in seconds considered "low" (default 10s)

        Returns:
            True if time is below threshold
        """
        if self.unlimited:
            return False

        return self.get_time(color) < threshold

    def reset(self):
        """Reset the clock to initial state."""
        self.white_time = self.initial_time if self.initial_time else float('inf')
        self.black_time = self.initial_time if self.initial_time else float('inf')
        self.active_color = None
        self.last_tick = None
        self.started = False

    def to_dict(self):
        """Serialize clock state for network transmission."""
        return {
            'initial_time': self.initial_time,
            'increment': self.increment,
            'white_time': self.white_time if not self.unlimited else None,
            'black_time': self.black_time if not self.unlimited else None,
            'active_color': self.active_color,
            'started': self.started,
        }

    @classmethod
    def from_dict(cls, data):
        """Create a ChessClock from serialized data."""
        clock = cls(data['initial_time'], data.get('increment', 0))
        if data['white_time'] is not None:
            clock.white_time = data['white_time']
        if data['black_time'] is not None:
            clock.black_time = data['black_time']
        clock.active_color = data.get('active_color')
        clock.started = data.get('started', False)
        if clock.active_color:
            clock.last_tick = time.time()
        return clock

    @staticmethod
    def format_time(seconds):
        """Format time as a display string.

        Args:
            seconds: Time in seconds

        Returns:
            Formatted string:
            - "MM:SS" for times >= 10 seconds
            - "M:SS.t" for times < 10 seconds (shows tenths)
            - "FLAG" for time <= 0
            - "--:--" for unlimited
        """
        if seconds == float('inf'):
            return "--:--"

        if seconds <= 0:
            return "FLAG"

        if seconds < 10:
            # Show tenths for low time
            mins = int(seconds) // 60
            secs = seconds % 60
            return f"{mins}:{secs:04.1f}"

        # Standard MM:SS format
        mins = int(seconds) // 60
        secs = int(seconds) % 60
        return f"{mins}:{secs:02d}"
