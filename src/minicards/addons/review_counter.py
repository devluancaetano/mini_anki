"""Exemplo de add-on: conta revisões sem tocar no código do núcleo.

Mostra o ponto do padrão Observer: a extensão só conhece o `EventBus`.
"""

from ..domain import events
from ..domain.events import EventBus


class ReviewCounter:
    def __init__(self, bus: EventBus) -> None:
        self.reviews = 0
        bus.subscribe(events.CARD_REVIEWED, self._on_reviewed)
        bus.subscribe(events.REVIEW_UNDONE, self._on_undone)

    def _on_reviewed(self, card, grade) -> None:
        self.reviews += 1

    def _on_undone(self, card) -> None:
        self.reviews = max(0, self.reviews - 1)
