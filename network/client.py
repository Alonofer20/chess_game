"""TCP client — the player who joins a hosted game."""

import socket

from network.utils import send_message, recv_message


class ChessClient:
    DEFAULT_PORT = 5000

    def __init__(self):
        self._sock = None

    # --- lifecycle -----------------------------------------------------
    def connect(self, host, port=None):
        """Attempt to connect to *host*.  Returns True on success."""
        port = port or self.DEFAULT_PORT
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._sock.settimeout(5)
            self._sock.connect((host, port))
            self._sock.settimeout(None)   # back to blocking for gameplay
            return True
        except (ConnectionRefusedError, OSError, socket.timeout) as e:
            print(f"Connection error: {e}")
            return False

    def close(self):
        if self._sock:
            self._sock.close()

    # --- messaging -----------------------------------------------------
    def send_move(self, move):
        if self._sock:
            send_message(self._sock, {"type": "move", **move.to_dict()})

    def receive_move(self):
        """Blocking receive.  Returns a move-dict or None on disconnect."""
        if self._sock:
            msg = recv_message(self._sock)
            if msg and msg.get('type') == 'move':
                return msg
        return None

    def receive_setup(self):
        """Receive game setup configuration from the host."""
        if self._sock:
            msg = recv_message(self._sock)
            if msg and msg.get('type') == 'setup':
                return msg
        return None

    def send_ready(self):
        """Send ready acknowledgment to host."""
        if self._sock:
            send_message(self._sock, {"type": "ready"})

    def receive_countdown(self):
        """Receive countdown tick from host."""
        if self._sock:
            msg = recv_message(self._sock)
            if msg and msg.get('type') == 'countdown':
                return msg.get('value')
        return None
