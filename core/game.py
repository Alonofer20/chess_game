import random

from core.pieces import Pawn

# ======================================================================
# Zobrist Hashing — deterministic random keys for position fingerprinting
# ======================================================================
_ZOBRIST_SEED = 0xDEADBEEF
_rng = random.Random(_ZOBRIST_SEED)

PIECE_TYPES = ['Pawn', 'Knight', 'Bishop', 'Rook', 'Queen', 'King']
COLORS = ['white', 'black']

# ZOBRIST_PIECES[color][piece_type][square] -> 64-bit key
ZOBRIST_PIECES = {
    color: {
        ptype: [_rng.getrandbits(64) for _ in range(64)]
        for ptype in PIECE_TYPES
    }
    for color in COLORS
}

# Castling rights: [white_kingside, white_queenside, black_kingside, black_queenside]
ZOBRIST_CASTLING = [_rng.getrandbits(64) for _ in range(4)]

# En passant file (0-7) — only hash if en passant is actually possible
ZOBRIST_EP = [_rng.getrandbits(64) for _ in range(8)]

# Side to move (XOR when black to move)
ZOBRIST_SIDE = _rng.getrandbits(64)


def _square_index(row, col):
    """Convert (row, col) to 0-63 index."""
    return row * 8 + col


class Game:
    """Central game-state manager: move generation, check detection, turns."""

    def __init__(self):
        from core.board import Board
        self.board             = Board()
        self.current_turn      = 'white'
        self.en_passant_target = None       # (row, col) or None
        self.move_history      = []
        self.game_over         = False
        self.winner            = None       # 'white' | 'black' | 'draw'

        # Castling rights tracking (for Zobrist hashing)
        self.castling_rights   = {
            'white': {'kingside': True, 'queenside': True},
            'black': {'kingside': True, 'queenside': True},
        }

        # Zobrist hash for transposition table
        self.zobrist_hash = self._compute_zobrist()

    # ==================================================================
    # Zobrist hash computation
    # ==================================================================

    def _compute_zobrist(self):
        """Compute full Zobrist hash from scratch (used at init)."""
        h = 0

        # Hash all pieces
        for r in range(8):
            for c in range(8):
                piece = self.board.get_piece(r, c)
                if piece:
                    sq = _square_index(r, c)
                    h ^= ZOBRIST_PIECES[piece.color][piece.name][sq]

        # Hash castling rights
        if self.castling_rights['white']['kingside']:
            h ^= ZOBRIST_CASTLING[0]
        if self.castling_rights['white']['queenside']:
            h ^= ZOBRIST_CASTLING[1]
        if self.castling_rights['black']['kingside']:
            h ^= ZOBRIST_CASTLING[2]
        if self.castling_rights['black']['queenside']:
            h ^= ZOBRIST_CASTLING[3]

        # Hash en passant file (only if there's actually a target)
        if self.en_passant_target:
            h ^= ZOBRIST_EP[self.en_passant_target[1]]

        # Hash side to move
        if self.current_turn == 'black':
            h ^= ZOBRIST_SIDE

        return h

    # ==================================================================
    # Legal move generation
    # ==================================================================

    def get_all_legal_moves(self, color):
        """Return every legal move available to *color*."""
        legal = []
        for r in range(8):
            for c in range(8):
                piece = self.board.get_piece(r, c)
                if piece and piece.color == color:
                    for move in piece.get_raw_moves(self.board, self.en_passant_target):
                        if move.castling:
                            if self._is_valid_castle(move, color):
                                legal.append(move)
                        else:
                            if not self._would_be_in_check(color, move):
                                legal.append(move)
        return legal

    def get_legal_moves_for(self, piece):
        """Legal moves for a single piece."""
        legal = []
        for move in piece.get_raw_moves(self.board, self.en_passant_target):
            if move.castling:
                if self._is_valid_castle(move, piece.color):
                    legal.append(move)
            else:
                if not self._would_be_in_check(piece.color, move):
                    legal.append(move)
        return legal

    # ==================================================================
    # Check / castling helpers  (all in-place — no board copies)
    # ==================================================================

    def is_in_check(self, color):
        king_pos = self.board.find_king(color)
        if king_pos is None:
            return False
        opponent = 'black' if color == 'white' else 'white'
        return self._is_square_attacked(king_pos, opponent)

    def _is_square_attacked(self, square, by_color):
        for r in range(8):
            for c in range(8):
                p = self.board.get_piece(r, c)
                if p and p.color == by_color:
                    if square in p.get_attack_squares(self.board):
                        return True
        return False

    def _would_be_in_check(self, color, move):
        """Make *move* on the live board, test check, then undo.  No copies."""
        fr, fc = move.from_pos
        tr, tc = move.to_pos
        piece    = self.board.grid[fr][fc]
        captured = self.board.grid[tr][tc]
        orig_row, orig_col = piece.row, piece.col

        # --- en passant: temporarily remove the captured pawn ---
        ep_captured = None
        if move.en_passant:
            ep_captured = self.board.grid[fr][tc]
            self.board.grid[fr][tc] = None

        # --- castling: temporarily move the rook ---
        rook            = None
        rook_orig_col   = None
        rook_orig_moved = None
        new_rook_col    = None
        if move.castling:
            if move.castling == 'kingside':
                rook = self.board.grid[fr][7]
                rook_orig_col = 7
                new_rook_col  = 5
            else:
                rook = self.board.grid[fr][0]
                rook_orig_col = 0
                new_rook_col  = 3
            if rook:
                rook_orig_moved = rook.has_moved
                self.board.grid[fr][new_rook_col] = rook
                self.board.grid[fr][rook_orig_col] = None
                rook.col       = new_rook_col
                rook.has_moved = True

        # --- make ---
        self.board.grid[tr][tc] = piece
        self.board.grid[fr][fc] = None
        piece.row, piece.col = tr, tc

        # --- check ---
        in_check = self.is_in_check(color)

        # --- undo ---
        self.board.grid[fr][fc] = piece
        self.board.grid[tr][tc] = captured
        piece.row, piece.col = orig_row, orig_col

        if move.en_passant and ep_captured is not None:
            self.board.grid[fr][tc] = ep_captured

        if move.castling and rook:
            self.board.grid[fr][rook_orig_col] = rook
            self.board.grid[fr][new_rook_col]  = None
            rook.col       = rook_orig_col
            rook.has_moved = rook_orig_moved

        return in_check

    def _is_valid_castle(self, move, color):
        """Full castling legality: not in check, pass-through safe, dest safe."""
        if self.is_in_check(color):
            return False
        opponent = 'black' if color == 'white' else 'white'
        king_row = move.from_pos[0]
        pass_col = 5 if move.castling == 'kingside' else 3
        if self._is_square_attacked((king_row, pass_col), opponent):
            return False
        return not self._would_be_in_check(color, move)

    # ==================================================================
    # Execute a move (update full state + Zobrist hash)
    # ==================================================================

    def execute_move(self, move):
        fr, fc = move.from_pos
        tr, tc = move.to_pos
        piece = self.board.get_piece(fr, fc)
        captured = self.board.get_piece(tr, tc)

        h = self.zobrist_hash

        # --- XOR out old en passant (if any) ---
        if self.en_passant_target:
            h ^= ZOBRIST_EP[self.en_passant_target[1]]

        # --- XOR out piece at from_pos ---
        h ^= ZOBRIST_PIECES[piece.color][piece.name][_square_index(fr, fc)]

        # --- XOR out captured piece (if any) ---
        if captured:
            h ^= ZOBRIST_PIECES[captured.color][captured.name][_square_index(tr, tc)]

        # --- En passant capture: XOR out the captured pawn ---
        if move.en_passant:
            ep_pawn_sq = _square_index(fr, tc)
            h ^= ZOBRIST_PIECES['black' if piece.color == 'white' else 'white']['Pawn'][ep_pawn_sq]

        # --- Castling: move the rook too ---
        if move.castling:
            if move.castling == 'kingside':
                rook_from, rook_to = 7, 5
            else:
                rook_from, rook_to = 0, 3
            h ^= ZOBRIST_PIECES[piece.color]['Rook'][_square_index(fr, rook_from)]
            h ^= ZOBRIST_PIECES[piece.color]['Rook'][_square_index(fr, rook_to)]

        # --- XOR in piece at to_pos (possibly promoted) ---
        if move.promotion:
            promo_name = move.promotion.__name__ if callable(move.promotion) else move.promotion.name
            h ^= ZOBRIST_PIECES[piece.color][promo_name][_square_index(tr, tc)]
        else:
            h ^= ZOBRIST_PIECES[piece.color][piece.name][_square_index(tr, tc)]

        # --- Update castling rights ---
        old_castling = (
            self.castling_rights['white']['kingside'],
            self.castling_rights['white']['queenside'],
            self.castling_rights['black']['kingside'],
            self.castling_rights['black']['queenside'],
        )

        # King moves → lose both castling rights
        if piece.name == 'King':
            self.castling_rights[piece.color]['kingside'] = False
            self.castling_rights[piece.color]['queenside'] = False

        # Rook moves or is captured → lose that side's castling
        if piece.name == 'Rook':
            if fc == 0:
                self.castling_rights[piece.color]['queenside'] = False
            elif fc == 7:
                self.castling_rights[piece.color]['kingside'] = False

        # Rook captured
        if captured and captured.name == 'Rook':
            if tc == 0:
                self.castling_rights[captured.color]['queenside'] = False
            elif tc == 7:
                self.castling_rights[captured.color]['kingside'] = False

        new_castling = (
            self.castling_rights['white']['kingside'],
            self.castling_rights['white']['queenside'],
            self.castling_rights['black']['kingside'],
            self.castling_rights['black']['queenside'],
        )

        # XOR out old castling rights, XOR in new ones
        for i in range(4):
            if old_castling[i] != new_castling[i]:
                h ^= ZOBRIST_CASTLING[i]

        # --- Set new en passant target ---
        new_ep_target = None
        if piece.name == 'Pawn' and abs(tr - fr) == 2:
            new_ep_target = ((fr + tr) // 2, fc)

        if new_ep_target:
            h ^= ZOBRIST_EP[new_ep_target[1]]

        self.en_passant_target = new_ep_target

        # --- Apply the move to the board ---
        self.board.apply_move(move)
        self.move_history.append(move)

        # --- Switch turn and update hash ---
        h ^= ZOBRIST_SIDE
        self.current_turn = 'black' if self.current_turn == 'white' else 'white'

        self.zobrist_hash = h

        # Check for game-over
        self._check_game_over()

    def _check_game_over(self):
        if not self.get_all_legal_moves(self.current_turn):
            self.game_over = True
            if self.is_in_check(self.current_turn):
                self.winner = 'black' if self.current_turn == 'white' else 'white'
            else:
                self.winner = 'draw'

    # ==================================================================
    # Queries
    # ==================================================================

    def is_game_over(self):
        return self.game_over

    def get_status(self):
        if self.game_over:
            if self.winner == 'draw':
                return "Stalemate \u2014 Draw!"
            return f"{self.winner.capitalize()} wins!"
        if self.is_in_check(self.current_turn):
            return f"{self.current_turn.capitalize()} is in check!"
        return f"{self.current_turn.capitalize()}'s turn"

    # ==================================================================
    # Copy (for AI search isolation)
    # ==================================================================

    def copy(self, include_history=False):
        """Create an independent copy of the game state for AI search.

        Args:
            include_history: If True, copy move_history (needed for opening book).
        """
        new_game = Game.__new__(Game)
        new_game.board = self.board.copy()
        new_game.current_turn = self.current_turn
        new_game.en_passant_target = self.en_passant_target
        new_game.move_history = list(self.move_history) if include_history else []
        new_game.game_over = self.game_over
        new_game.winner = self.winner
        new_game.castling_rights = {
            'white': dict(self.castling_rights['white']),
            'black': dict(self.castling_rights['black']),
        }
        new_game.zobrist_hash = self.zobrist_hash
        return new_game

    @staticmethod
    def replay_to(moves, index):
        """Create a new game and replay moves up to (and including) the given index.

        Args:
            moves: List of Move objects to replay.
            index: The index of the last move to apply (inclusive).

        Returns:
            A new Game instance with the position after move[index].
        """
        game = Game()
        for i in range(min(index + 1, len(moves))):
            game.execute_move(moves[i])
        return game
