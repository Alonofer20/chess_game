"""TCP server — the player who hosts a game."""

import socket

from network.utils import send_message, recv_message


class ChessServer:
    DEFAULT_PORT = 5000

    def __init__(self, host='0.0.0.0', port=None):
        self.host = host
        self.port = port or self.DEFAULT_PORT
        self._server_sock = None
        self._client_sock = None

    # --- lifecycle -----------------------------------------------------
    def start(self):
        """Bind and listen.  Returns True on success, False on error."""
        try:
            self._server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._server_sock.bind((self.host, self.port))
            self._server_sock.listen(1)
            return True
        except OSError as e:
            print(f"Server bind error: {e}")
            return False

    def wait_for_connection(self):
        """Block until a client connects.  Returns True, or None on error."""
        try:
            self._client_sock, addr = self._server_sock.accept()
            print(f"Client connected from {addr}")
            return True
        except OSError:
            return None

    def close(self):
        if self._client_sock:
            self._client_sock.close()
        if self._server_sock:
            self._server_sock.close()

    # --- messaging -----------------------------------------------------
    def send_move(self, move):
        if self._client_sock:
            send_message(self._client_sock, {"type": "move", **move.to_dict()})

    def receive_move(self):
        """Blocking receive.  Returns a move-dict or None on disconnect."""
        if self._client_sock:
            msg = recv_message(self._client_sock)
            if msg and msg.get('type') == 'move':
                return msg
        return None

    def send_setup(self, setup_config):
        """Send game setup configuration to the client."""
        if self._client_sock:
            send_message(self._client_sock, {"type": "setup", **setup_config})

    def receive_ready(self):
        """Wait for client ready acknowledgment."""
        if self._client_sock:
            msg = recv_message(self._client_sock)
            if msg and msg.get('type') == 'ready':
                return True
        return False

    def send_countdown(self, value):
        """Send countdown tick to client (3, 2, 1, 0=start)."""
        if self._client_sock:
            send_message(self._client_sock, {"type": "countdown", "value": value})

    # --- utility -------------------------------------------------------
    def get_ip(self):
        """Best-guess local LAN IP (for displaying to the host)."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return '127.0.0.1'
