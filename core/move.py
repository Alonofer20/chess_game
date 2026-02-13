class Move:
    """Represents a chess move from one square to another."""

    def __init__(self, from_pos, to_pos, promotion=None, en_passant=False, castling=None):
        self.from_pos = tuple(from_pos)
        self.to_pos = tuple(to_pos)
        self.promotion = promotion       # Piece class or None
        self.en_passant = en_passant     # bool
        self.castling = castling         # 'kingside' | 'queenside' | None

    def to_dict(self):
        """Serialize for network transmission."""
        return {
            'from': list(self.from_pos),
            'to': list(self.to_pos),
            'promotion': self.promotion.__name__ if self.promotion else None,
            'en_passant': self.en_passant,
            'castling': self.castling,
        }

    @classmethod
    def from_dict(cls, data):
        """Deserialize from network data."""
        from core.pieces import PIECE_CLASSES
        promotion = PIECE_CLASSES.get(data.get('promotion'))
        return cls(
            from_pos=tuple(data['from']),
            to_pos=tuple(data['to']),
            promotion=promotion,
            en_passant=data.get('en_passant', False),
            castling=data.get('castling'),
        )

    def __eq__(self, other):
        if not isinstance(other, Move):
            return False
        return (self.from_pos == other.from_pos
                and self.to_pos == other.to_pos
                and self.promotion == other.promotion)

    def __hash__(self):
        return hash((self.from_pos, self.to_pos,
                     self.promotion.__name__ if self.promotion else None))

    def __repr__(self):
        s = f"Move({self.from_pos} -> {self.to_pos}"
        if self.promotion:
            s += f", promo={self.promotion.__name__}"
        if self.en_passant:
            s += ", ep"
        if self.castling:
            s += f", {self.castling}"
        return s + ")"
