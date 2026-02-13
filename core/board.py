import copy

from core.pieces import Pawn, Knight, Bishop, Rook, Queen, King


class Board:
    """The 8x8 grid.  row 0 = rank 8 (black back rank)."""

    def __init__(self):
        self.grid = [[None] * 8 for _ in range(8)]
        self._setup()

    # --- initial position ----------------------------------------------
    def _setup(self):
        back_rank = [Rook, Knight, Bishop, Queen, King, Bishop, Knight, Rook]
        # Black pieces (rows 0-1)
        for col, cls in enumerate(back_rank):
            self.grid[0][col] = cls('black', 0, col)
        for col in range(8):
            self.grid[1][col] = Pawn('black', 1, col)
        # White pieces (rows 6-7)
        for col in range(8):
            self.grid[6][col] = Pawn('white', 6, col)
        for col, cls in enumerate(back_rank):
            self.grid[7][col] = cls('white', 7, col)

    # --- accessors -----------------------------------------------------
    def get_piece(self, row, col):
        if 0 <= row < 8 and 0 <= col < 8:
            return self.grid[row][col]
        return None

    def find_king(self, color):
        for r in range(8):
            for c in range(8):
                p = self.grid[r][c]
                if p and p.name == 'King' and p.color == color:
                    return (r, c)
        return None

    # --- move application ----------------------------------------------
    def apply_move(self, move):
        fr, fc = move.from_pos
        tr, tc = move.to_pos
        piece  = self.grid[fr][fc]

        # en passant capture — remove the enemy pawn beside us
        if move.en_passant:
            self.grid[fr][tc] = None

        # castling — shuttle the rook
        if move.castling:
            if move.castling == 'kingside':
                rook = self.grid[fr][7]
                self.grid[fr][5] = rook
                self.grid[fr][7] = None
                if rook:
                    rook.col = 5
                    rook.has_moved = True
            else:
                rook = self.grid[fr][0]
                self.grid[fr][3] = rook
                self.grid[fr][0] = None
                if rook:
                    rook.col = 3
                    rook.has_moved = True

        # move the piece
        self.grid[tr][tc] = piece
        self.grid[fr][fc] = None
        piece.row = tr
        piece.col = tc
        piece.has_moved = True

        # pawn promotion
        if move.promotion:
            promoted = move.promotion(piece.color, tr, tc)
            promoted.has_moved = True
            self.grid[tr][tc] = promoted

    # --- deep copy -----------------------------------------------------
    def copy(self):
        new = Board.__new__(Board)
        new.grid = [[None] * 8 for _ in range(8)]
        for r in range(8):
            for c in range(8):
                p = self.grid[r][c]
                if p:
                    new.grid[r][c] = copy.copy(p)
        return new
