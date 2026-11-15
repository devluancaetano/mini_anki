"""Modelos do domínio: imutáveis, sem nenhuma dependência de infraestrutura."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Deck:
    id: int
    name: str


@dataclass(frozen=True)
class Card:
    id: int
    deck_id: int
    front: str
    back: str
    due: date
    ease: float = 2.5
    interval_days: int = 0
    repetitions: int = 0


@dataclass(frozen=True)
class Review:
    id: int
    card_id: int
    grade: str
    reviewed_on: date
    interval_after: int
