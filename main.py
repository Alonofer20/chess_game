"""Chess Game — Entry Point
===========================

Modes
-----
Host Game   – create a TCP server; share your IP with a friend
Join Game   – connect to a host by entering their IP
Play vs AI  – local game against a minimax AI (plays Black)
AI vs AI    – watch two AIs play against each other

Controls
--------
Click a piece   – select it (legal moves are highlighted)
Click a dot     – move there
R               – restart the current game
ESC             – return to main menu
"""

from gui.app import GameApp


def main():
    """Launch the chess game application."""
    app = GameApp()
    app.run()


if __name__ == '__main__':
    main()
