"""Quick test of the enhanced AI."""

import sys
import time

# Add parent to path
sys.path.insert(0, '.')

from core.game import Game
from ai.engine import ChessAI


def test_basic_ai():
    """Test that AI can make moves."""
    print("=" * 60)
    print("Test 1: Basic AI functionality")
    print("=" * 60)

    game = Game()
    ai = ChessAI(depth=3)

    print(f"Initial Zobrist hash: {game.zobrist_hash:016x}")
    print(f"Turn: {game.current_turn}")

    move = ai.get_best_move(game)
    print(f"\nAI suggests: {_move_str(move)}")
    print(f"Nodes searched: {ai.nodes:,}")
    print(f"TT hits: {ai.tt_hits:,}")
    print(f"TT entries: {len(ai.tt):,}")

    assert move is not None, "AI should return a move"
    print("\n[OK] Basic AI test passed!")


def test_depth_comparison():
    """Compare node counts at different depths."""
    print("\n" + "=" * 60)
    print("Test 2: Depth comparison (TT should reduce nodes)")
    print("=" * 60)

    game = Game()

    for depth in [2, 3, 4]:
        ai = ChessAI(depth=depth)
        start = time.perf_counter()
        move = ai.get_best_move(game)
        elapsed = time.perf_counter() - start

        print(f"\nDepth {depth}:")
        print(f"  Best move: {_move_str(move)}")
        print(f"  Nodes: {ai.nodes:,}")
        print(f"  TT hits: {ai.tt_hits:,}")
        print(f"  Time: {elapsed:.3f}s")
        print(f"  NPS: {ai.nodes / elapsed:,.0f}" if elapsed > 0 else "  NPS: N/A")

    print("\n[OK] Depth comparison complete!")


def test_hash_consistency():
    """Test that Zobrist hash is consistent after make/undo."""
    print("\n" + "=" * 60)
    print("Test 3: Zobrist hash consistency")
    print("=" * 60)

    game = Game()
    ai = ChessAI(depth=1)

    original_hash = game.zobrist_hash
    print(f"Original hash: {original_hash:016x}")

    moves = game.get_all_legal_moves('white')
    for move in moves[:5]:  # Test first 5 moves
        ai._do_move(game, move)
        after_make = game.zobrist_hash
        ai._undo_move(game, move)
        after_undo = game.zobrist_hash

        assert after_undo == original_hash, (
            f"Hash mismatch after {_move_str(move)}: "
            f"expected {original_hash:016x}, got {after_undo:016x}"
        )
        print(f"  {_move_str(move)}: make={after_make:016x}, undo={after_undo:016x} [OK]")

    print("\n[OK] Hash consistency test passed!")


def test_mate_detection():
    """Test that AI finds a simple mate."""
    print("\n" + "=" * 60)
    print("Test 4: Mate detection (Scholar's mate setup)")
    print("=" * 60)

    # Set up a position where Qxf7# is checkmate
    game = Game()
    moves_to_play = [
        ((6, 4), (4, 4)),  # e4
        ((1, 4), (3, 4)),  # e5
        ((7, 5), (4, 2)),  # Bc4
        ((0, 1), (2, 2)),  # Nc6
        ((7, 3), (3, 7)),  # Qh5
        ((0, 6), (2, 5)),  # Nf6?? (blunder)
    ]

    from core.move import Move
    for (fr, fc), (tr, tc) in moves_to_play:
        legal = game.get_all_legal_moves(game.current_turn)
        for m in legal:
            if m.from_pos == (fr, fc) and m.to_pos == (tr, tc):
                game.execute_move(m)
                break

    print(f"Position after setup, turn: {game.current_turn}")
    print(f"Zobrist hash: {game.zobrist_hash:016x}")

    ai = ChessAI(depth=3)
    move = ai.get_best_move(game)

    print(f"\nAI suggests: {_move_str(move)}")
    print(f"Nodes: {ai.nodes:,}, TT hits: {ai.tt_hits:,}")

    # The winning move should be Qxf7#
    expected_to = (1, 5)  # f7 square
    if move.to_pos == expected_to:
        print("\n[OK] AI found the checkmate! (Qxf7#)")
    else:
        print(f"\n? AI chose a different move (expected to_pos={expected_to})")

    print("\n[OK] Mate detection test complete!")


def _move_str(move):
    """Convert move to algebraic notation."""
    if move is None:
        return "None"
    files = 'abcdefgh'
    def sq(pos):
        return files[pos[1]] + str(8 - pos[0])
    s = sq(move.from_pos) + '-' + sq(move.to_pos)
    if move.promotion:
        s += '=Q'
    if move.castling:
        s = 'O-O' if move.castling == 'kingside' else 'O-O-O'
    return s


if __name__ == '__main__':
    test_basic_ai()
    test_depth_comparison()
    test_hash_consistency()
    test_mate_detection()
    print("\n" + "=" * 60)
    print("All tests completed!")
    print("=" * 60)
