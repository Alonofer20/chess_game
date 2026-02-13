"""Low-level TCP helpers — length-prefixed JSON framing.

Protocol
--------
Every message is:
    [4 bytes big-endian length] [UTF-8 JSON payload]

This keeps the implementation simple and avoids partial-read issues.
"""

import json
import struct


def send_message(sock, msg):
    """Serialise *msg* as JSON and send with a 4-byte length header."""
    data = json.dumps(msg).encode('utf-8')
    sock.sendall(struct.pack('>I', len(data)) + data)


def recv_message(sock):
    """Read one length-prefixed JSON message.  Returns the parsed dict,
    or None if the connection was closed / errored."""
    header = _recv_exact(sock, 4)
    if header is None:
        return None
    length = struct.unpack('>I', header)[0]
    body   = _recv_exact(sock, length)
    if body is None:
        return None
    return json.loads(body.decode('utf-8'))


def _recv_exact(sock, n):
    """Read exactly *n* bytes.  Returns bytes or None on disconnect."""
    data = b''
    while len(data) < n:
        try:
            chunk = sock.recv(n - len(data))
            if not chunk:
                return None
            data += chunk
        except (ConnectionResetError, OSError):
            return None
    return data
