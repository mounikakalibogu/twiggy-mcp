"""Domain errors carry a stable machine code so agents can react to them."""
from __future__ import annotations


class TwiggyError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, **details: object) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details

    def to_dict(self) -> dict[str, object]:
        return {"error": self.code, "message": self.message, **self.details}
