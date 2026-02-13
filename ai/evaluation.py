"""Static position evaluation for the chess AI.

Score is in centipawns, from White's perspective:
    positive  ->  White is better
    negative  ->  Black is better

Components
----------
1. Material balance
2. Piece-square tables  (positional bonuses)

Piece-square-table index convention
------------------------------------
    idx = row * 8 + col          for White  (row 0 = rank 8)
    idx = (7 - row) * 8 + col   for Black  (mirror vertically)

The tables below are written from White's point of view.
"""

# -------------------------------------------------------------------
# Material values  (centipawns)
# -------------------------------------------------------------------
MATERIAL = {
    'Pawn':   100,
    'Knight': 320,
    'Bishop': 330,
    'Rook':   500,
    'Queen':  900,
    'King':     0,
}

# -------------------------------------------------------------------
# Piece-square tables
# -------------------------------------------------------------------
PAWN_TABLE = [
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 25, 25, 10,  5,  5,
     0,  0,  0, 20, 20,  0,  0,  0,
     5, -5,-10,  0,  0,-10, -5,  5,
     5, 10, 10,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
]

KNIGHT_TABLE = [
   -50,-40,-30,-30,-30,-30,-40,-50,
   -40,-20,  0,  0,  0,  0,-20,-40,
   -40,  0, 10, 15, 15, 10,  0,-40,
   -40,  5, 15, 20, 20, 15,  5,-40,
   -40,  0, 15, 20, 20, 15,  0,-40,
   -40,  5, 10, 15, 15, 10,  5,-40,
   -40,-20,  0,  5,  5,  0,-20,-40,
   -50,-40,-30,-30,-30,-30,-40,-50,
]

BISHOP_TABLE = [
   -20,-10,-10,-10,-10,-10,-10,-20,
   -10,  0,  0,  0,  0,  0,  0,-10,
   -10,  0, 10, 10, 10, 10,  0,-10,
   -10,  5,  5, 10, 10,  5,  5,-10,
   -10,  0,  5, 10, 10,  5,  0,-10,
   -10, 10, 10, 10, 10, 10, 10,-10,
   -10,  5,  0,  0,  0,  0,  5,-10,
   -20,-10,-10,-10,-10,-10,-10,-20,
]

ROOK_TABLE = [
     0,  0,  0,  0,  0,  0,  0,  0,
     5, 10, 10, 10, 10, 10, 10,  5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
     0,  0,  0,  5,  5,  0,  0,  0,
]

QUEEN_TABLE = [
   -20,-10,-10, -5, -5,-10,-10,-20,
   -10,  0,  0,  0,  0,  0,  0,-10,
   -10,  0,  5,  5,  5,  5,  0,-10,
    -5,  0,  5,  5,  5,  5,  0, -5,
     0,  0,  5,  5,  5,  5,  0, -5,
   -10,  5,  5,  5,  5,  5,  0,-10,
   -10,  0,  5,  0,  0,  0,  0,-10,
   -20,-10,-10, -5, -5,-10,-10,-20,
]

# King — middlegame: stay safe behind pawns / castled
KING_MG_TABLE = [
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -30,-40,-40,-50,-50,-40,-40,-30,
   -20,-30,-30,-40,-40,-30,-30,-20,
   -10,-20,-20,-20,-20,-20,-20,-10,
    20, 20,  0,  0,  0,  0, 20, 20,
    20, 30, 10,  0,  0, 10, 30, 20,
]

# King — endgame: centralise
KING_EG_TABLE = [
   -50,-40,-30,-20,-20,-30,-40,-50,
   -30,-20,-10,  0,  0,-10,-20,-30,
   -30,-10, 20, 30, 30, 20,-10,-30,
   -30,-10, 30, 40, 40, 30,-10,-30,
   -30,-10, 30, 40, 40, 30,-10,-30,
   -30,-10, 20, 30, 30, 20,-10,-30,
   -30,-30,  0,  0,  0,  0,-30,-30,
   -50,-30,-30,-30,-30,-30,-30,-50,
]

PST = {
    'Pawn':   PAWN_TABLE,
    'Knight': KNIGHT_TABLE,
    'Bishop': BISHOP_TABLE,
    'Rook':   ROOK_TABLE,
    'Queen':  QUEEN_TABLE,
}

# Use endgame king table when this many non-pawn, non-king pieces remain
ENDGAME_THRESHOLD = 12


def _is_endgame(board):
    count = 0
    for r in range(8):
        for c in range(8):
            p = board.get_piece(r, c)
            if p and p.name not in ('King', 'Pawn'):
                count += 1
    return count <= ENDGAME_THRESHOLD


def evaluate(game):
    """Return a centipawn score (positive = White advantage)."""
    board   = game.board
    endgame = _is_endgame(board)
    score   = 0

    for r in range(8):
        for c in range(8):
            p = board.get_piece(r, c)
            if p is None:
                continue

            sign = 1 if p.color == 'white' else -1
            idx  = (r * 8 + c) if p.color == 'white' else ((7 - r) * 8 + c)

            # material
            score += sign * MATERIAL.get(p.name, 0)

            # positional
            if p.name == 'King':
                table = KING_EG_TABLE if endgame else KING_MG_TABLE
            else:
                table = PST.get(p.name)

            if table:
                score += sign * table[idx]

    return score
