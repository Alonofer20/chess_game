"""Opening book database for the chess AI.

Each opening is a sequence of moves in coordinate notation: (from_pos, to_pos)
where positions are (row, col) with row 0 = rank 8.
"""

import random

# Opening book: name -> list of (from_pos, to_pos) tuples
# Each opening includes multiple variations
OPENINGS = {
    "Random": [],  # Special: pick randomly from all openings

    # === e4 OPENINGS (White) ===
    "Italian Game": [
        # 1. e4 e5 2. Nf3 Nc6 3. Bc4
        ((6, 4), (4, 4)),  # e4
        ((1, 4), (3, 4)),  # e5
        ((7, 6), (5, 5)),  # Nf3
        ((0, 1), (2, 2)),  # Nc6
        ((7, 5), (4, 2)),  # Bc4
    ],

    "Ruy Lopez": [
        # 1. e4 e5 2. Nf3 Nc6 3. Bb5
        ((6, 4), (4, 4)),  # e4
        ((1, 4), (3, 4)),  # e5
        ((7, 6), (5, 5)),  # Nf3
        ((0, 1), (2, 2)),  # Nc6
        ((7, 5), (3, 1)),  # Bb5
    ],

    "Scotch Game": [
        # 1. e4 e5 2. Nf3 Nc6 3. d4
        ((6, 4), (4, 4)),  # e4
        ((1, 4), (3, 4)),  # e5
        ((7, 6), (5, 5)),  # Nf3
        ((0, 1), (2, 2)),  # Nc6
        ((6, 3), (4, 3)),  # d4
    ],

    "King's Gambit": [
        # 1. e4 e5 2. f4
        ((6, 4), (4, 4)),  # e4
        ((1, 4), (3, 4)),  # e5
        ((6, 5), (4, 5)),  # f4
    ],

    "Vienna Game": [
        # 1. e4 e5 2. Nc3
        ((6, 4), (4, 4)),  # e4
        ((1, 4), (3, 4)),  # e5
        ((7, 1), (5, 2)),  # Nc3
    ],

    # === d4 OPENINGS (White) ===
    "Queen's Gambit": [
        # 1. d4 d5 2. c4
        ((6, 3), (4, 3)),  # d4
        ((1, 3), (3, 3)),  # d5
        ((6, 2), (4, 2)),  # c4
    ],

    "London System": [
        # 1. d4 d5 2. Nf3 Nf6 3. Bf4
        ((6, 3), (4, 3)),  # d4
        ((1, 3), (3, 3)),  # d5
        ((7, 6), (5, 5)),  # Nf3
        ((0, 6), (2, 5)),  # Nf6
        ((7, 2), (4, 5)),  # Bf4
    ],

    "Colle System": [
        # 1. d4 d5 2. Nf3 Nf6 3. e3
        ((6, 3), (4, 3)),  # d4
        ((1, 3), (3, 3)),  # d5
        ((7, 6), (5, 5)),  # Nf3
        ((0, 6), (2, 5)),  # Nf6
        ((6, 4), (5, 4)),  # e3
    ],

    "Catalan Opening": [
        # 1. d4 Nf6 2. c4 e6 3. g3
        ((6, 3), (4, 3)),  # d4
        ((0, 6), (2, 5)),  # Nf6
        ((6, 2), (4, 2)),  # c4
        ((1, 4), (2, 4)),  # e6
        ((6, 6), (5, 6)),  # g3
    ],

    # === FLANK OPENINGS (White) ===
    "English Opening": [
        # 1. c4
        ((6, 2), (4, 2)),  # c4
    ],

    "Reti Opening": [
        # 1. Nf3 d5 2. c4
        ((7, 6), (5, 5)),  # Nf3
        ((1, 3), (3, 3)),  # d5
        ((6, 2), (4, 2)),  # c4
    ],

    "Bird's Opening": [
        # 1. f4
        ((6, 5), (4, 5)),  # f4
    ],

    # === DEFENSES (Black responses) ===
    "Sicilian Defense": [
        # 1. e4 c5
        ((6, 4), (4, 4)),  # e4
        ((1, 2), (3, 2)),  # c5
    ],

    "French Defense": [
        # 1. e4 e6 2. d4 d5
        ((6, 4), (4, 4)),  # e4
        ((1, 4), (2, 4)),  # e6
        ((6, 3), (4, 3)),  # d4
        ((1, 3), (3, 3)),  # d5
    ],

    "Caro-Kann Defense": [
        # 1. e4 c6 2. d4 d5
        ((6, 4), (4, 4)),  # e4
        ((1, 2), (2, 2)),  # c6
        ((6, 3), (4, 3)),  # d4
        ((1, 3), (3, 3)),  # d5
    ],

    "Pirc Defense": [
        # 1. e4 d6 2. d4 Nf6
        ((6, 4), (4, 4)),  # e4
        ((1, 3), (2, 3)),  # d6
        ((6, 3), (4, 3)),  # d4
        ((0, 6), (2, 5)),  # Nf6
    ],

    "Scandinavian Defense": [
        # 1. e4 d5
        ((6, 4), (4, 4)),  # e4
        ((1, 3), (3, 3)),  # d5
    ],

    "King's Indian Defense": [
        # 1. d4 Nf6 2. c4 g6 3. Nc3 Bg7
        ((6, 3), (4, 3)),  # d4
        ((0, 6), (2, 5)),  # Nf6
        ((6, 2), (4, 2)),  # c4
        ((1, 6), (2, 6)),  # g6
        ((7, 1), (5, 2)),  # Nc3
        ((0, 5), (1, 6)),  # Bg7
    ],

    "Nimzo-Indian Defense": [
        # 1. d4 Nf6 2. c4 e6 3. Nc3 Bb4
        ((6, 3), (4, 3)),  # d4
        ((0, 6), (2, 5)),  # Nf6
        ((6, 2), (4, 2)),  # c4
        ((1, 4), (2, 4)),  # e6
        ((7, 1), (5, 2)),  # Nc3
        ((0, 5), (4, 1)),  # Bb4
    ],

    "Dutch Defense": [
        # 1. d4 f5
        ((6, 3), (4, 3)),  # d4
        ((1, 5), (3, 5)),  # f5
    ],

    "Slav Defense": [
        # 1. d4 d5 2. c4 c6
        ((6, 3), (4, 3)),  # d4
        ((1, 3), (3, 3)),  # d5
        ((6, 2), (4, 2)),  # c4
        ((1, 2), (2, 2)),  # c6
    ],
}

# List of opening names (excluding "Random")
OPENING_NAMES = [name for name in OPENINGS.keys() if name != "Random"]


class OpeningBook:
    """Manages opening book lookups."""

    def __init__(self, opening_name="Random"):
        self.opening_name = opening_name
        self.selected_opening = None
        self._select_opening()

    def _select_opening(self):
        """Select the opening to use."""
        if self.opening_name == "Random":
            # Pick a random opening
            name = random.choice(OPENING_NAMES)
            self.selected_opening = OPENINGS[name]
            self.actual_name = name
        else:
            self.selected_opening = OPENINGS.get(self.opening_name, [])
            self.actual_name = self.opening_name

    def set_opening(self, name):
        """Change the selected opening."""
        self.opening_name = name
        self._select_opening()

    def get_book_move(self, game):
        """Return a book move if the current position matches, else None.

        Args:
            game: The current Game object

        Returns:
            A Move object if in book, else None
        """
        if not self.selected_opening:
            return None

        move_count = len(game.move_history)

        # Check if we're still in book range
        if move_count >= len(self.selected_opening):
            return None

        # Verify all previous moves match the book
        for i, (expected_from, expected_to) in enumerate(self.selected_opening[:move_count]):
            actual_move = game.move_history[i]
            if actual_move.from_pos != expected_from or actual_move.to_pos != expected_to:
                # Deviated from book
                return None

        # Get the next book move
        book_from, book_to = self.selected_opening[move_count]

        # Find the matching legal move
        color = game.current_turn
        legal_moves = game.get_all_legal_moves(color)

        for move in legal_moves:
            if move.from_pos == book_from and move.to_pos == book_to:
                return move

        # Book move not legal (shouldn't happen with valid book)
        return None

    def is_in_book(self, game):
        """Check if the current position is still in the opening book."""
        return self.get_book_move(game) is not None

    def get_opening_name(self):
        """Return the name of the currently selected opening."""
        return self.actual_name


def get_opening_names():
    """Return list of available opening names."""
    return ["Random"] + sorted(OPENING_NAMES)
