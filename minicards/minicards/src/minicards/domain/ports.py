"""Porta de persistência exigida pelo domínio (a camada de baixo a implementa)."""

from contextlib import AbstractContextManager
from datetime import date
from typing import Protocol

from .models import Card, Deck


class Repository(Protocol):
    def transaction(self) -> AbstractContextManager[None]:
        """Unit of Work: tudo dentro do bloco é gravado junto ou desfeito junto."""

    def add_deck(self, name: str) -> Deck: ...

    def list_decks(self) -> list[Deck]: ...

    def get_deck(self, deck_id: int) -> Deck | None: ...

    def add_card(self, deck_id: int, front: str, back: str, due: date) -> Card: ...

    def get_card(self, card_id: int) -> Card | None: ...

    def update_card(self, card: Card) -> None: ...

    def list_cards(self, deck_id: int) -> list[Card]: ...

    def due_cards(self, deck_id: int, today: date, limit: int) -> list[Card]: ...

    def add_review(
        self, card_id: int, grade: str, reviewed_on: date, interval_after: int
    ) -> int: ...

    def delete_review(self, review_id: int) -> None: ...
