"""Serviço do domínio: as regras do app, sem saber de HTTP nem de SQLite.

Espelha o papel de `Collection` + `transact()` no Anki: cada operação de escrita
roda numa transação e publica eventos depois de confirmada.
"""

from collections import deque
from dataclasses import dataclass
from datetime import date
from typing import Callable

from . import events
from .errors import InvalidInput, NotFound, NothingToUndo
from .events import EventBus
from .models import Card, Deck
from .ports import Repository
from .scheduler import schedule

UNDO_LIMIT = 30  # mesmo limite do Anki (rslib/src/undo/mod.rs)
MAX_TEXT = 2000


@dataclass(frozen=True)
class _UndoStep:
    card_before: Card
    review_id: int


def _clean(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidInput(f"{field} é obrigatório")
    value = value.strip()
    if len(value) > MAX_TEXT:
        raise InvalidInput(f"{field} passa de {MAX_TEXT} caracteres")
    return value


class CollectionService:
    def __init__(
        self,
        repo: Repository,
        bus: EventBus | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._repo = repo
        self._bus = bus or EventBus()
        self._today = today
        self._undo: deque[_UndoStep] = deque(maxlen=UNDO_LIMIT)

    # -- decks e cartões ---------------------------------------------------
    def add_deck(self, name: object) -> Deck:
        return self._repo.add_deck(_clean(name, "nome"))

    def list_decks(self) -> list[Deck]:
        return self._repo.list_decks()

    def add_card(self, deck_id: int, front: object, back: object) -> Card:
        self._require_deck(deck_id)
        front, back = _clean(front, "frente"), _clean(back, "verso")
        card = self._repo.add_card(deck_id, front, back, self._today())
        self._bus.publish(events.CARD_ADDED, card=card)
        return card

    def list_cards(self, deck_id: int) -> list[Card]:
        self._require_deck(deck_id)
        return self._repo.list_cards(deck_id)

    def due_cards(self, deck_id: int, limit: int = 20) -> list[Card]:
        self._require_deck(deck_id)
        return self._repo.due_cards(deck_id, self._today(), limit)

    # -- estudo ------------------------------------------------------------
    def review(self, card_id: int, grade: object) -> Card:
        card = self._repo.get_card(card_id)
        if card is None:
            raise NotFound(f"cartão {card_id} não existe")
        today = self._today()
        updated = schedule(card, str(grade), today)
        with self._repo.transaction():  # atualiza o cartão e grava a revisão juntos
            self._repo.update_card(updated)
            review_id = self._repo.add_review(
                card.id, str(grade), today, updated.interval_days
            )
        self._undo.append(_UndoStep(card_before=card, review_id=review_id))
        self._bus.publish(events.CARD_REVIEWED, card=updated, grade=str(grade))
        return updated

    def undo(self) -> Card:
        if not self._undo:
            raise NothingToUndo("não há nada para desfazer")
        step = self._undo[-1]
        with self._repo.transaction():
            self._repo.update_card(step.card_before)
            self._repo.delete_review(step.review_id)
        self._undo.pop()  # só descarta o passo depois de desfeito com sucesso
        self._bus.publish(events.REVIEW_UNDONE, card=step.card_before)
        return step.card_before

    # -- auxiliares --------------------------------------------------------
    def _require_deck(self, deck_id: int) -> None:
        if self._repo.get_deck(deck_id) is None:
            raise NotFound(f"deck {deck_id} não existe")
