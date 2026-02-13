# Chess Game

A full-featured chess application built with Python and Pygame — play against an advanced AI, challenge a friend over the network, or watch two AIs battle it out.

![Python](https://img.shields.io/badge/Python-3.x-blue)
![Pygame](https://img.shields.io/badge/Pygame-2.0%2B-green)

## Screenshot

> ![gameplay](/gui/images/gameplay.png)

## Features

- **4 Game Modes**
  - **Host Game** — Start a TCP server and invite a friend by sharing your IP
  - **Join Game** — Connect to a host's game by entering their IP address
  - **Play vs AI** — Play as white against a configurable AI opponent
  - **AI vs AI** — Watch two independently configurable AIs play each other
- **Complete Chess Rules** — Castling, en passant, pawn promotion, check, checkmate, and stalemate
- **Advanced AI Engine** — Minimax search with Principal Variation Search, transposition tables, quiescence search, and an opening book with 18+ named openings
- **Chess Clock** — Fischer increment support with presets from Bullet to Classical
- **LAN Multiplayer** — TCP-based networking with synchronized clocks and countdown
- **Resizable Window** — Responsive layout that adapts to any window size
- **Move History** — Scrollable, clickable move list with position review

## Getting Started

### Prerequisites

- Python 3.x

### Installation

```bash
git clone https://github.com/Alonofer20/chess_game.git
cd chess_game

# (Optional) Create a virtual environment
python -m venv venv
source venv/bin/activate   # Linux/macOS
venv\Scripts\activate      # Windows

# Install dependencies
pip install -r requirements.txt
```

### Running

```bash
python main.py
```

## How to Play

### Controls

| Action | Input |
|--------|-------|
| Select a piece | Click on it |
| Move a piece | Click a highlighted square |
| Restart game | Press `R` |
| Return to menu | Press `ESC` |

### Game Modes

- **Host Game** — Starts a local TCP server on port 5000. Share your IP address with a friend so they can join. Configure time controls and settings before starting.
- **Join Game** — Enter the host's IP address to connect. The host controls game settings.
- **Play vs AI** — You play as white; the AI plays black. Configure AI strength, time limits, and opening preference from the setup screen.
- **AI vs AI** — Each AI gets its own control panel where you can adjust search depth, time limit, temperature (randomness), and opening selection in real time.

## AI Engine

The AI uses a minimax-based search with several modern enhancements:

| Feature | Description |
|---------|-------------|
| **Iterative Deepening** | Searches progressively deeper (depth 1 through 8) for better time management |
| **Principal Variation Search** | Tighter alpha-beta bounds for faster pruning |
| **Transposition Table** | Zobrist hashing to avoid re-evaluating previously seen positions |
| **Quiescence Search** | Continues searching captures at leaf nodes to avoid tactical blunders |
| **Killer Moves** | Tracks strong non-capture moves at each ply for better move ordering |
| **History Heuristic** | Prioritizes moves that have historically caused cutoffs |
| **Opening Book** | 18+ named openings (Italian Game, Sicilian, Ruy Lopez, French Defense, and more) |
| **Configurable Strength** | Adjust search depth (1–8), time limit (0.5–30s), and temperature (0.0–2.0) |

## Project Structure

```
chess_game/
├── main.py              # Entry point
├── requirements.txt     # Dependencies (pygame)
├── test_ai.py           # AI test suite
├── core/                # Game logic
│   ├── board.py         # 8x8 board representation
│   ├── pieces.py        # Piece classes (Pawn, Knight, Bishop, Rook, Queen, King)
│   ├── move.py          # Move representation with serialization
│   ├── game.py          # Game state, rules, Zobrist hashing
│   └── clock.py         # Chess clock with Fischer increment
├── ai/                  # AI engine
│   ├── engine.py        # Minimax search (PVS, TT, quiescence, killers)
│   ├── evaluation.py    # Material + piece-square table evaluation
│   └── openings.py      # Opening book database
├── gui/                 # User interface (Pygame)
│   ├── app.py           # Application controller, layout manager
│   ├── renderer.py      # Board rendering
│   ├── ai_controller.py # Tkinter AI config panel
│   └── screens/         # Screen classes (menu, game, setup, network)
└── network/             # Multiplayer
    ├── server.py        # TCP server (host)
    ├── client.py        # TCP client (join)
    └── utils.py         # Length-prefixed JSON protocol
```

## Time Controls

| Category | Presets |
|----------|---------|
| **Bullet** | 1+0, 2+1 |
| **Blitz** | 3+0, 3+2, 5+0, 5+3 |
| **Rapid** | 10+0, 15+10 |
| **Classical** | 30+0 |
| **Unlimited** | No time limit |

*Format: minutes+increment (seconds added per move)*

## Running Tests

```bash
python test_ai.py
```

The test suite validates:
- Basic AI move generation and transposition table usage
- Search depth scaling and node counts
- Zobrist hash consistency across move/undo cycles
- Checkmate detection (Scholar's Mate puzzle)

## Tech Stack

- **Python 3** — Core language
- **Pygame 2.0+** — Graphics, input handling, and window management
- **Tkinter** — AI controller configuration panels
- **TCP Sockets** — LAN multiplayer with length-prefixed JSON protocol


