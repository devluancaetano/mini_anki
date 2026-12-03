"""Raiz de composição: o único lugar que conhece todas as camadas.

A API não importa a persistência; quem liga as peças é este módulo (assim como o
`aqt` monta o `Collection` por cima do backend no Anki).
"""

from .addons.review_counter import ReviewCounter
from .api.server import make_server
from .domain.events import EventBus
from .domain.service import CollectionService
from .persistence.sqlite_repo import SqliteRepository


def create_service(db_path: str = ":memory:") -> tuple[CollectionService, ReviewCounter]:
    bus = EventBus()
    counter = ReviewCounter(bus)  # um "add-on" registrado por fora do núcleo
    service = CollectionService(SqliteRepository(db_path), bus)
    return service, counter


def create_server(db_path: str = ":memory:", host: str = "127.0.0.1", port: int = 0):
    service, _ = create_service(db_path)
    return make_server(service, host, port)
