"""Chess AI — Enhanced with TT, Iterative Deepening, Quiescence, PVS, and more.

Features implemented:
- Opening Book support
- Transposition Table (TT) with Zobrist hashing
- Iterative Deepening with time management
- Quiescence Search (captures only at depth 0)
- Killer Move Heuristic
- History Heuristic
- Principal Variation Search (PVS/NegaScout)
- Check Extensions
- Temperature-based move selection (for variable strength)
- Search info reporting
"""

import math
import random
import time

from ai.evaluation import evaluate
from ai.openings import OpeningBook
from core.game import (
    ZOBRIST_PIECES, ZOBRIST_CASTLING, ZOBRIST_EP, ZOBRIST_SIDE,
    _square_index
)

MATE_SCORE = 100_000   # value for forced checkmate
MAX_PLY = 64           # maximum search depth (for killer array sizing)
MAX_QUIESCE = 8        # max quiescence depth to prevent explosion

# TT entry flags
TT_EXACT = 0
TT_ALPHA = 1   # upper bound (failed low)
TT_BETA = 2    # lower bound (failed high)


class TTEntry:
    """Transposition table entry."""
    __slots__ = ('key', 'depth', 'score', 'flag', 'best_move')

    def __init__(self, key, depth, score, flag, best_move):
        self.key = key
        self.depth = depth
        self.score = score
        self.flag = flag
        self.best_move = best_move


class ChessAI:
    def __init__(self, depth=4, max_time=None, temperature=0.0,
                 info_callback=None, opening_name="Random"):
        self.depth = depth
        self.max_time = max_time          # seconds, or None for unlimited
        self.temperature = temperature    # 0 = best move, higher = more random
        self.info_callback = info_callback  # function to call with search info

        # Opening book
        self.opening_book = OpeningBook(opening_name)

        self.nodes = 0
        self.tt_hits = 0

        # Transposition Table
        self.tt = {}
        self.tt_size_limit = 1_000_000

        # Killer moves: 2 slots per ply
        self.killers = [[None, None] for _ in range(MAX_PLY)]

        # History heuristic
        self.history = {
            'white': [[0] * 64 for _ in range(64)],
            'black': [[0] * 64 for _ in range(64)],
        }

        # Time management
        self.start_time = 0
        self.stop_search = False

        # Move scores from root search (for temperature selection)
        self.root_move_scores = []

    def _report(self, info):
        """Send info to the callback if available."""
        if self.info_callback:
            self.info_callback(info)

    def _check_time(self):
        """Check if we've exceeded the time limit."""
        if self.max_time and (time.time() - self.start_time) >= self.max_time:
            self.stop_search = True
            return True
        return False

    # ==================================================================
    # Public API
    # ==================================================================
    def get_best_move(self, game):
        """Return the best Move for the side to move, or None if none."""
        self.nodes = 0
        self.tt_hits = 0
        self.stop_search = False
        self.start_time = time.time()
        self.root_move_scores = []

        # Check opening book first
        book_move = self.opening_book.get_book_move(game)
        if book_move:
            opening_name = self.opening_book.get_opening_name()
            self._report({
                'status': f'Book: {opening_name}',
                'depth': 0,
                'nodes': 0,
                'best_line': _move_str(book_move),
                'top_moves': [f"{_move_str(book_move):8s} (book)"],
            })
            return book_move

        self._report({'status': 'Starting search...', 'depth': 0, 'nodes': 0})

        # Clear killer moves
        for ply in range(MAX_PLY):
            self.killers[ply] = [None, None]

        # Age history table
        for color in ('white', 'black'):
            for fr in range(64):
                for to in range(64):
                    self.history[color][fr][to] //= 2

        # Clear TT if too large
        if len(self.tt) > self.tt_size_limit:
            self.tt.clear()

        color = game.current_turn
        moves = game.get_all_legal_moves(color)
        if not moves:
            return None

        best_move = moves[0]
        best_score = 0

        # Iterative Deepening
        for current_depth in range(1, self.depth + 1):
            if self.stop_search:
                break

            result = self._search_root(game, current_depth, color, moves)

            if self.stop_search and current_depth > 1:
                # Don't use partial results from interrupted search
                break

            best_move, best_score, move_scores = result
            self.root_move_scores = move_scores

            elapsed = time.time() - self.start_time
            nps = self.nodes / elapsed if elapsed > 0 else 0

            # Build top moves string
            top_moves = []
            for mv, sc in sorted(move_scores, key=lambda x: -x[1] if color == 'white' else x[1])[:5]:
                score_str = self._format_score(sc)
                top_moves.append(f"{_move_str(mv):8s} {score_str}")

            # Report progress
            self._report({
                'status': f'Depth {current_depth} complete',
                'depth': current_depth,
                'nodes': self.nodes,
                'nps': nps,
                'score': best_score,
                'tt_hits': self.tt_hits,
                'best_line': _move_str(best_move),
                'top_moves': top_moves,
            })

            # Time check after each iteration
            if self._check_time():
                break

        # Apply temperature for move selection
        if self.temperature > 0 and len(self.root_move_scores) > 1:
            best_move = self._select_with_temperature(color)

        elapsed = time.time() - self.start_time
        self._report({
            'status': f'Done! ({elapsed:.2f}s)',
            'depth': current_depth,
            'nodes': self.nodes,
            'nps': self.nodes / elapsed if elapsed > 0 else 0,
            'score': best_score,
            'tt_hits': self.tt_hits,
            'best_line': _move_str(best_move),
        })

        return best_move

    def _format_score(self, score):
        """Format a centipawn score for display."""
        if abs(score) > 90000:
            mate_in = (100000 - abs(score) + 1) // 2
            return f"M{mate_in}" if score > 0 else f"-M{mate_in}"
        return f"{score / 100:+.2f}"

    def _select_with_temperature(self, color):
        """Select a move using softmax with temperature."""
        if not self.root_move_scores:
            return None

        # Convert scores to probabilities
        scores = [s for _, s in self.root_move_scores]

        # Flip scores for black (we want higher = better for current player)
        if color == 'black':
            scores = [-s for s in scores]

        # Softmax with temperature
        max_score = max(scores)
        exp_scores = [math.exp((s - max_score) / (self.temperature * 100 + 1)) for s in scores]
        total = sum(exp_scores)
        probs = [e / total for e in exp_scores]

        # Weighted random selection
        r = random.random()
        cumulative = 0
        for i, p in enumerate(probs):
            cumulative += p
            if r <= cumulative:
                return self.root_move_scores[i][0]

        return self.root_move_scores[0][0]

    def _search_root(self, game, depth, color, moves):
        """Root search with PVS. Returns (best_move, best_score, [(move, score)...])."""
        is_white = (color == 'white')
        alpha = float('-inf')
        beta = float('inf')
        best_move = moves[0]
        best_score = float('-inf') if is_white else float('inf')
        move_scores = []

        ordered = self._order_moves_root(game, moves)

        first = True
        for move in ordered:
            if self.stop_search:
                break

            self._do_move(game, move)

            if first:
                score = self._pvs(game, depth - 1, 0, alpha, beta, not is_white)
                first = False
            else:
                if is_white:
                    score = self._pvs(game, depth - 1, 0, alpha, alpha + 1, False)
                    if alpha < score < beta and not self.stop_search:
                        score = self._pvs(game, depth - 1, 0, alpha, beta, False)
                else:
                    score = self._pvs(game, depth - 1, 0, beta - 1, beta, True)
                    if alpha < score < beta and not self.stop_search:
                        score = self._pvs(game, depth - 1, 0, alpha, beta, True)

            self._undo_move(game, move)

            move_scores.append((move, score))

            if is_white:
                if score > best_score:
                    best_score = score
                    best_move = move
                alpha = max(alpha, score)
            else:
                if score < best_score:
                    best_score = score
                    best_move = move
                beta = min(beta, score)

        # Store in TT
        if not self.stop_search:
            self._tt_store(game.zobrist_hash, depth, best_score, TT_EXACT, best_move)

        return best_move, best_score, move_scores

    # ==================================================================
    # Principal Variation Search (PVS)
    # ==================================================================
    def _pvs(self, game, depth, ply, alpha, beta, is_maximizing):
        """PVS with TT, killers, history, check extensions, and quiescence."""
        # Periodic time check
        if self.nodes % 4096 == 0:
            self._check_time()
        if self.stop_search:
            return 0

        self.nodes += 1
        alpha_orig = alpha

        color = game.current_turn
        in_check = game.is_in_check(color)

        # Check extension
        if in_check:
            depth += 1

        # Quiescence at depth 0
        if depth <= 0:
            return self._quiesce(game, ply, alpha, beta, is_maximizing)

        # TT lookup
        tt_entry = self.tt.get(game.zobrist_hash)
        tt_move = None
        if tt_entry and tt_entry.key == game.zobrist_hash:
            self.tt_hits += 1
            if tt_entry.depth >= depth:
                if tt_entry.flag == TT_EXACT:
                    return tt_entry.score
                elif tt_entry.flag == TT_ALPHA and tt_entry.score <= alpha:
                    return alpha
                elif tt_entry.flag == TT_BETA and tt_entry.score >= beta:
                    return beta
            tt_move = tt_entry.best_move

        moves = game.get_all_legal_moves(color)

        # Terminal: no legal moves
        if not moves:
            if in_check:
                return (-MATE_SCORE + ply) if color == 'white' else (MATE_SCORE - ply)
            return 0

        ordered = self._order_moves(game, moves, ply, tt_move)
        best_move = ordered[0]
        first = True

        if is_maximizing:
            value = float('-inf')
            for move in ordered:
                if self.stop_search:
                    break

                self._do_move(game, move)

                if first:
                    score = self._pvs(game, depth - 1, ply + 1, alpha, beta, False)
                    first = False
                else:
                    score = self._pvs(game, depth - 1, ply + 1, alpha, alpha + 1, False)
                    if alpha < score < beta and not self.stop_search:
                        score = self._pvs(game, depth - 1, ply + 1, alpha, beta, False)

                self._undo_move(game, move)

                if score > value:
                    value = score
                    best_move = move

                alpha = max(alpha, value)
                if alpha >= beta:
                    if not self._is_capture(game, move) and not move.promotion:
                        self._update_killers(ply, move)
                        self._update_history(color, move, depth)
                    break

            if not self.stop_search:
                if value <= alpha_orig:
                    flag = TT_ALPHA
                elif value >= beta:
                    flag = TT_BETA
                else:
                    flag = TT_EXACT
                self._tt_store(game.zobrist_hash, depth, value, flag, best_move)
            return value

        else:
            value = float('inf')
            for move in ordered:
                if self.stop_search:
                    break

                self._do_move(game, move)

                if first:
                    score = self._pvs(game, depth - 1, ply + 1, alpha, beta, True)
                    first = False
                else:
                    score = self._pvs(game, depth - 1, ply + 1, beta - 1, beta, True)
                    if alpha < score < beta and not self.stop_search:
                        score = self._pvs(game, depth - 1, ply + 1, alpha, beta, True)

                self._undo_move(game, move)

                if score < value:
                    value = score
                    best_move = move

                beta = min(beta, value)
                if alpha >= beta:
                    if not self._is_capture(game, move) and not move.promotion:
                        self._update_killers(ply, move)
                        self._update_history(color, move, depth)
                    break

            if not self.stop_search:
                if value <= alpha_orig:
                    flag = TT_ALPHA
                elif value >= beta:
                    flag = TT_BETA
                else:
                    flag = TT_EXACT
                self._tt_store(game.zobrist_hash, depth, value, flag, best_move)
            return value

    # ==================================================================
    # Quiescence Search
    # ==================================================================
    def _quiesce(self, game, ply, alpha, beta, is_maximizing):
        """Search captures until quiet."""
        if self.stop_search:
            return 0

        self.nodes += 1
        stand_pat = evaluate(game)

        if is_maximizing:
            if stand_pat >= beta:
                return beta
            if stand_pat > alpha:
                alpha = stand_pat
        else:
            if stand_pat <= alpha:
                return alpha
            if stand_pat < beta:
                beta = stand_pat

        if ply >= MAX_PLY - 1:
            return stand_pat

        color = game.current_turn
        captures = self._get_captures(game, color)
        if not captures:
            return stand_pat

        captures = self._order_captures(game, captures)

        if is_maximizing:
            for move in captures:
                self._do_move(game, move)
                score = self._quiesce(game, ply + 1, alpha, beta, False)
                self._undo_move(game, move)

                if score > alpha:
                    alpha = score
                if alpha >= beta:
                    return beta
            return alpha
        else:
            for move in captures:
                self._do_move(game, move)
                score = self._quiesce(game, ply + 1, alpha, beta, True)
                self._undo_move(game, move)

                if score < beta:
                    beta = score
                if alpha >= beta:
                    return alpha
            return beta

    def _get_captures(self, game, color):
        """Generate capture moves only."""
        captures = []
        for r in range(8):
            for c in range(8):
                piece = game.board.get_piece(r, c)
                if piece and piece.color == color:
                    for move in piece.get_raw_moves(game.board, game.en_passant_target):
                        if move.castling:
                            continue
                        target = game.board.get_piece(*move.to_pos)
                        if target or move.en_passant or move.promotion:
                            if not game._would_be_in_check(color, move):
                                captures.append(move)
        return captures

    # ==================================================================
    # In-place make/undo with Zobrist hash update
    # ==================================================================
    def _do_move(self, game, move):
        fr, fc = move.from_pos
        tr, tc = move.to_pos
        piece = game.board.grid[fr][fc]
        captured = game.board.grid[tr][tc]

        h = game.zobrist_hash

        snap = {
            'piece': piece,
            'captured': captured,
            'prev_turn': game.current_turn,
            'prev_ep': game.en_passant_target,
            'prev_hash': game.zobrist_hash,
            'prev_moved': piece.has_moved,
            'prev_pos': (piece.row, piece.col),
            'prev_castling': {
                'white': dict(game.castling_rights['white']),
                'black': dict(game.castling_rights['black']),
            },
            'ep_captured': None,
            'ep_pos': None,
            'rook': None,
            'rook_snap': None,
            'promo_orig': None,
        }

        # Update hash: remove old EP
        if game.en_passant_target:
            h ^= ZOBRIST_EP[game.en_passant_target[1]]

        # XOR out piece at from_pos
        h ^= ZOBRIST_PIECES[piece.color][piece.name][_square_index(fr, fc)]

        # XOR out captured piece
        if captured:
            h ^= ZOBRIST_PIECES[captured.color][captured.name][_square_index(tr, tc)]

        # En passant capture
        if move.en_passant:
            snap['ep_captured'] = game.board.grid[fr][tc]
            snap['ep_pos'] = (fr, tc)
            ep_color = 'black' if piece.color == 'white' else 'white'
            h ^= ZOBRIST_PIECES[ep_color]['Pawn'][_square_index(fr, tc)]
            game.board.grid[fr][tc] = None

        # Castling
        if move.castling:
            if move.castling == 'kingside':
                rook = game.board.grid[fr][7]
                orig_col, new_col = 7, 5
            else:
                rook = game.board.grid[fr][0]
                orig_col, new_col = 0, 3
            snap['rook'] = rook
            if rook:
                snap['rook_snap'] = (rook.row, rook.col, rook.has_moved, orig_col)
                h ^= ZOBRIST_PIECES[piece.color]['Rook'][_square_index(fr, orig_col)]
                h ^= ZOBRIST_PIECES[piece.color]['Rook'][_square_index(fr, new_col)]
                game.board.grid[fr][new_col] = rook
                game.board.grid[fr][orig_col] = None
                rook.col = new_col
                rook.has_moved = True

        # Move the piece
        game.board.grid[tr][tc] = piece
        game.board.grid[fr][fc] = None
        piece.row, piece.col = tr, tc
        piece.has_moved = True

        # Promotion
        if move.promotion:
            snap['promo_orig'] = piece
            promoted = move.promotion(piece.color, tr, tc)
            promoted.has_moved = True
            game.board.grid[tr][tc] = promoted
            promo_name = move.promotion.__name__
            h ^= ZOBRIST_PIECES[piece.color][promo_name][_square_index(tr, tc)]
        else:
            h ^= ZOBRIST_PIECES[piece.color][piece.name][_square_index(tr, tc)]

        # Update castling rights
        old_cr = (
            game.castling_rights['white']['kingside'],
            game.castling_rights['white']['queenside'],
            game.castling_rights['black']['kingside'],
            game.castling_rights['black']['queenside'],
        )

        if piece.name == 'King':
            game.castling_rights[piece.color]['kingside'] = False
            game.castling_rights[piece.color]['queenside'] = False
        if piece.name == 'Rook':
            if fc == 0:
                game.castling_rights[piece.color]['queenside'] = False
            elif fc == 7:
                game.castling_rights[piece.color]['kingside'] = False
        if captured and captured.name == 'Rook':
            if tc == 0:
                game.castling_rights[captured.color]['queenside'] = False
            elif tc == 7:
                game.castling_rights[captured.color]['kingside'] = False

        new_cr = (
            game.castling_rights['white']['kingside'],
            game.castling_rights['white']['queenside'],
            game.castling_rights['black']['kingside'],
            game.castling_rights['black']['queenside'],
        )
        for i in range(4):
            if old_cr[i] != new_cr[i]:
                h ^= ZOBRIST_CASTLING[i]

        # Update en passant
        game.en_passant_target = None
        if piece.name == 'Pawn' and abs(tr - fr) == 2:
            game.en_passant_target = ((fr + tr) // 2, fc)
            h ^= ZOBRIST_EP[fc]

        # Switch turn
        h ^= ZOBRIST_SIDE
        game.current_turn = 'black' if game.current_turn == 'white' else 'white'

        game.zobrist_hash = h
        move._snap = snap

    def _undo_move(self, game, move):
        snap = move._snap
        fr, fc = move.from_pos
        tr, tc = move.to_pos

        game.current_turn = snap['prev_turn']
        game.en_passant_target = snap['prev_ep']
        game.zobrist_hash = snap['prev_hash']
        game.castling_rights['white'] = snap['prev_castling']['white']
        game.castling_rights['black'] = snap['prev_castling']['black']

        piece = snap['promo_orig'] if snap['promo_orig'] else snap['piece']
        game.board.grid[fr][fc] = piece
        game.board.grid[tr][tc] = snap['captured']
        piece.row, piece.col = snap['prev_pos']
        piece.has_moved = snap['prev_moved']

        if snap['ep_pos']:
            r, c = snap['ep_pos']
            game.board.grid[r][c] = snap['ep_captured']

        if move.castling and snap['rook']:
            rook = snap['rook']
            _, _, prev_moved, orig_col = snap['rook_snap']
            new_col = 5 if move.castling == 'kingside' else 3
            game.board.grid[fr][orig_col] = rook
            game.board.grid[fr][new_col] = None
            rook.row = fr
            rook.col = orig_col
            rook.has_moved = prev_moved

        del move._snap

    # ==================================================================
    # Move ordering
    # ==================================================================
    def _order_moves_root(self, game, moves):
        """Order moves at root."""
        tt_entry = self.tt.get(game.zobrist_hash)
        tt_move = tt_entry.best_move if tt_entry else None
        return self._order_moves(game, moves, 0, tt_move)

    def _order_moves(self, game, moves, ply, tt_move=None):
        """Order: TT move -> Promotions -> Captures (MVV-LVA) -> Killers -> Quiet (history)."""
        tt_list, promotions, captures, killers_list, quiet = [], [], [], [], []

        killer1, killer2 = self.killers[ply] if ply < MAX_PLY else (None, None)
        color = game.current_turn

        for m in moves:
            if tt_move and self._moves_equal(m, tt_move):
                tt_list.append(m)
            elif m.promotion:
                promotions.append(m)
            elif self._is_capture(game, m):
                captures.append(m)
            elif self._move_matches_killer(m, killer1):
                killers_list.append(m)
            elif self._move_matches_killer(m, killer2):
                killers_list.append(m)
            else:
                quiet.append(m)

        captures.sort(key=lambda m: self._capture_score(game, m), reverse=True)
        quiet.sort(
            key=lambda m: self.history[color][_square_index(*m.from_pos)][_square_index(*m.to_pos)],
            reverse=True
        )

        return tt_list + promotions + captures + killers_list + quiet

    def _order_captures(self, game, captures):
        captures.sort(key=lambda m: self._capture_score(game, m), reverse=True)
        return captures

    def _is_capture(self, game, move):
        return game.board.get_piece(*move.to_pos) is not None or move.en_passant

    def _capture_score(self, game, move):
        target = game.board.get_piece(*move.to_pos)
        victim_val = _piece_val(target) if target else (1 if move.en_passant else 0)
        attacker = game.board.get_piece(*move.from_pos)
        attacker_val = _piece_val(attacker) if attacker else 0
        return victim_val * 10 - attacker_val

    def _moves_equal(self, m1, m2):
        if m1 is None or m2 is None:
            return False
        return (m1.from_pos == m2.from_pos and
                m1.to_pos == m2.to_pos and
                m1.promotion == m2.promotion)

    def _move_matches_killer(self, move, killer):
        if killer is None:
            return False
        return move.from_pos == killer.from_pos and move.to_pos == killer.to_pos

    # ==================================================================
    # Killer / History
    # ==================================================================
    def _update_killers(self, ply, move):
        if ply >= MAX_PLY:
            return
        if not self._move_matches_killer(move, self.killers[ply][0]):
            self.killers[ply][1] = self.killers[ply][0]
            self.killers[ply][0] = move

    def _update_history(self, color, move, depth):
        fr_sq = _square_index(*move.from_pos)
        to_sq = _square_index(*move.to_pos)
        self.history[color][fr_sq][to_sq] += depth * depth

    # ==================================================================
    # Transposition table
    # ==================================================================
    def _tt_store(self, key, depth, score, flag, best_move):
        existing = self.tt.get(key)
        if existing is None or existing.depth <= depth:
            self.tt[key] = TTEntry(key, depth, score, flag, best_move)


def _piece_val(piece):
    vals = {'Pawn': 1, 'Knight': 3, 'Bishop': 3, 'Rook': 5, 'Queen': 9, 'King': 100}
    return vals.get(piece.name, 0) if piece else 0


def _move_str(move):
    """Convert move to algebraic notation."""
    if move is None:
        return "None"
    files = 'abcdefgh'
    def sq(pos):
        return files[pos[1]] + str(8 - pos[0])
    if move.castling:
        return 'O-O' if move.castling == 'kingside' else 'O-O-O'
    s = sq(move.from_pos) + sq(move.to_pos)
    if move.promotion:
        s += '=Q'
    return s
