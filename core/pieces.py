from core.move import Move

# Unicode chess symbols keyed by colour and piece name
SYMBOLS = {
    'white': {
        'King': '\u2654', 'Queen': '\u2655', 'Rook': '\u2656',
        'Bishop': '\u2657', 'Knight': '\u2658', 'Pawn': '\u2659',
    },
    'black': {
        'King': '\u265a', 'Queen': '\u265b', 'Rook': '\u265c',
        'Bishop': '\u265d', 'Knight': '\u265e', 'Pawn': '\u265f',
    },
}


# -------------------------------------------------------------------
# Base class
# -------------------------------------------------------------------
class Piece:
    name = ''
    value = 0

    def __init__(self, color, row, col):
        self.color = color       # 'white' | 'black'
        self.row = row
        self.col = col
        self.has_moved = False

    @property
    def pos(self):
        return (self.row, self.col)

    def get_symbol(self):
        return SYMBOLS[self.color].get(self.name, '?')

    def get_raw_moves(self, board, en_passant_target=None):
        """Pseudo-legal moves (does NOT filter for check)."""
        raise NotImplementedError

    def get_attack_squares(self, board):
        """Squares this piece attacks — used for check detection.
        Default is the set of move destinations; overridden by Pawn and King."""
        return [m.to_pos for m in self.get_raw_moves(board)]

    # -- helpers --------------------------------------------------------
    def _in_bounds(self, r, c):
        return 0 <= r < 8 and 0 <= c < 8

    def _slide_moves(self, board, directions):
        """Sliding moves along the given direction vectors."""
        moves = []
        for dr, dc in directions:
            r, c = self.row + dr, self.col + dc
            while self._in_bounds(r, c):
                target = board.get_piece(r, c)
                if target is None:
                    moves.append(Move((self.row, self.col), (r, c)))
                elif target.color != self.color:
                    moves.append(Move((self.row, self.col), (r, c)))
                    break   # capture — can't go further
                else:
                    break   # own piece blocks
                r += dr
                c += dc
        return moves


# -------------------------------------------------------------------
# Pawn
# -------------------------------------------------------------------
class Pawn(Piece):
    name = 'Pawn'
    value = 1

    def __init__(self, color, row, col):
        super().__init__(color, row, col)
        self.direction     = -1 if color == 'white' else 1
        self.start_row     = 6  if color == 'white' else 1
        self.promotion_row = 0  if color == 'white' else 7

    def get_raw_moves(self, board, en_passant_target=None):
        moves = []
        nr = self.row + self.direction

        # --- forward one ---
        if self._in_bounds(nr, self.col) and board.get_piece(nr, self.col) is None:
            if nr == self.promotion_row:
                for promo in (Queen, Rook, Bishop, Knight):
                    moves.append(Move((self.row, self.col), (nr, self.col), promotion=promo))
            else:
                moves.append(Move((self.row, self.col), (nr, self.col)))

            # --- forward two (only from start, and only if one-square is clear) ---
            if self.row == self.start_row:
                nr2 = self.row + 2 * self.direction
                if self._in_bounds(nr2, self.col) and board.get_piece(nr2, self.col) is None:
                    moves.append(Move((self.row, self.col), (nr2, self.col)))

        # --- diagonal captures + en passant ---
        for dc in (-1, 1):
            cr, cc = self.row + self.direction, self.col + dc
            if not self._in_bounds(cr, cc):
                continue
            target = board.get_piece(cr, cc)
            if target and target.color != self.color:
                if cr == self.promotion_row:
                    for promo in (Queen, Rook, Bishop, Knight):
                        moves.append(Move((self.row, self.col), (cr, cc), promotion=promo))
                else:
                    moves.append(Move((self.row, self.col), (cr, cc)))
            elif en_passant_target and (cr, cc) == en_passant_target:
                moves.append(Move((self.row, self.col), (cr, cc), en_passant=True))

        return moves

    def get_attack_squares(self, board):
        """Pawns attack diagonally regardless of occupancy."""
        squares = []
        nr = self.row + self.direction
        for dc in (-1, 1):
            cr, cc = nr, self.col + dc
            if self._in_bounds(cr, cc):
                squares.append((cr, cc))
        return squares


# -------------------------------------------------------------------
# Knight
# -------------------------------------------------------------------
class Knight(Piece):
    name = 'Knight'
    value = 3
    OFFSETS = [(-2, -1), (-2, 1), (-1, -2), (-1, 2),
               ( 1, -2), ( 1, 2), ( 2, -1), ( 2, 1)]

    def get_raw_moves(self, board, en_passant_target=None):
        moves = []
        for dr, dc in self.OFFSETS:
            r, c = self.row + dr, self.col + dc
            if self._in_bounds(r, c):
                target = board.get_piece(r, c)
                if target is None or target.color != self.color:
                    moves.append(Move((self.row, self.col), (r, c)))
        return moves


# -------------------------------------------------------------------
# Bishop
# -------------------------------------------------------------------
class Bishop(Piece):
    name = 'Bishop'
    value = 3
    DIRECTIONS = [(-1, -1), (-1, 1), (1, -1), (1, 1)]

    def get_raw_moves(self, board, en_passant_target=None):
        return self._slide_moves(board, self.DIRECTIONS)


# -------------------------------------------------------------------
# Rook
# -------------------------------------------------------------------
class Rook(Piece):
    name = 'Rook'
    value = 5
    DIRECTIONS = [(-1, 0), (1, 0), (0, -1), (0, 1)]

    def get_raw_moves(self, board, en_passant_target=None):
        return self._slide_moves(board, self.DIRECTIONS)


# -------------------------------------------------------------------
# Queen
# -------------------------------------------------------------------
class Queen(Piece):
    name = 'Queen'
    value = 9
    DIRECTIONS = [(-1, -1), (-1, 0), (-1, 1), (0, -1),
                  ( 0,  1), ( 1, -1), ( 1, 0), ( 1, 1)]

    def get_raw_moves(self, board, en_passant_target=None):
        return self._slide_moves(board, self.DIRECTIONS)


# -------------------------------------------------------------------
# King
# -------------------------------------------------------------------
class King(Piece):
    name = 'King'
    value = 0
    OFFSETS = [(-1, -1), (-1, 0), (-1, 1), (0, -1),
               ( 0,  1), ( 1, -1), ( 1, 0), ( 1, 1)]

    def get_raw_moves(self, board, en_passant_target=None):
        moves = []
        for dr, dc in self.OFFSETS:
            r, c = self.row + dr, self.col + dc
            if self._in_bounds(r, c):
                target = board.get_piece(r, c)
                if target is None or target.color != self.color:
                    moves.append(Move((self.row, self.col), (r, c)))

        # --- castling (basic path-clear check; full validation in Game) ---
        if not self.has_moved:
            if self._can_castle_kingside(board):
                moves.append(Move((self.row, self.col), (self.row, self.col + 2),
                                  castling='kingside'))
            if self._can_castle_queenside(board):
                moves.append(Move((self.row, self.col), (self.row, self.col - 2),
                                  castling='queenside'))
        return moves

    def get_attack_squares(self, board):
        """King attacks adjacent squares only — castling is NOT an attack."""
        squares = []
        for dr, dc in self.OFFSETS:
            r, c = self.row + dr, self.col + dc
            if self._in_bounds(r, c):
                squares.append((r, c))
        return squares

    def _can_castle_kingside(self, board):
        rook = board.get_piece(self.row, 7)
        if not rook or not isinstance(rook, Rook) or rook.has_moved:
            return False
        return board.get_piece(self.row, 5) is None and board.get_piece(self.row, 6) is None

    def _can_castle_queenside(self, board):
        rook = board.get_piece(self.row, 0)
        if not rook or not isinstance(rook, Rook) or rook.has_moved:
            return False
        return (board.get_piece(self.row, 1) is None
                and board.get_piece(self.row, 2) is None
                and board.get_piece(self.row, 3) is None)


# -------------------------------------------------------------------
# Lookup table for network deserialization
# -------------------------------------------------------------------
PIECE_CLASSES = {
    'Pawn': Pawn, 'Knight': Knight, 'Bishop': Bishop,
    'Rook': Rook, 'Queen': Queen,   'King': King,
}
