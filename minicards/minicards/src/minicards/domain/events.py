"""Barramento de eventos (padrão Observer).

Equivale aos hooks do Anki (pylib/anki/hooks.py e qt/aqt/gui_hooks.py): o núcleo
publica fatos, e extensões se inscrevem sem que o núcleo as conheça.
Diferença deliberada: um assinante que falha é registrado em log e NÃO derruba
a operação principal nem os outros assinantes.
"""

import logging
from collections import defaultdict
from typing import Any, Callable

logger = logging.getLogger(__name__)

CARD_ADDED = "card_added"
CARD_REVIEWED = "card_reviewed"
REVIEW_UNDONE = "review_undone"


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Callable[..., None]]] = defaultdict(list)

    def subscribe(self, event: str, handler: Callable[..., None]) -> Callable[[], None]:
        """Inscreve um assinante; devolve uma função que cancela a inscrição."""
        self._handlers[event].append(handler)

        def unsubscribe() -> None:
            if handler in self._handlers[event]:
                self._handlers[event].remove(handler)

        return unsubscribe

    def publish(self, event: str, **payload: Any) -> None:
        for handler in list(self._handlers[event]):
            try:
                handler(**payload)
            except Exception:  # um add-on com defeito não pode quebrar o núcleo
                logger.exception("assinante de %r falhou", event)
