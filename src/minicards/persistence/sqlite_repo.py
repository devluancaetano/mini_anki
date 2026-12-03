"""Implementação SQLite da porta `Repository`.

Equivale a rslib/src/storage no Anki. `transaction()` é o Unit of Work: abre uma
transação no nível mais externo, aceita blocos aninhados e desfaz tudo se algum
bloco levantar exceção (o mesmo contrato de `Collection::transact`).
"""

import sqlite3
import threading
from contextlib import contextmanager
from datetime import date
from typing import Iterator

from ..domain.errors import InvalidInput
from ..domain.models import Card, Deck

SCHEMA = """
CREATE TABLE IF NOT EXISTS decks (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS cards (
    id            INTEGER PRIMARY KEY,
    deck_id       INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
    front         TEXT NOT NULL,
    back          TEXT NOT NULL,
    ease          REAL NOT NULL,
    interval_days INTEGER NOT NULL,
    repetitions   INTEGER NOT NULL,
    due           TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
    id             INTEGER PRIMARY KEY,
    card_id        INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
    grade          TEXT NOT NULL,
    reviewed_on    TEXT NOT NULL,
    interval_after INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cards_due ON cards(deck_id, due);
"""


def _card(row: sqlite3.Row) -> Card:
    return Card(
        id=row["id"],
        deck_id=row["deck_id"],
        front=row["front"],
        back=row["back"],
        due=date.fromisoformat(row["due"]),
        ease=row["ease"],
        interval_days=row["interval_days"],
        repetitions=row["repetitions"],
    )


class SqliteRepository:
    def __init__(self, path: str = ":memory:") -> None:
        # isolation_level=None: controlamos BEGIN/COMMIT nós mesmos.
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)
        self._lock = threading.RLock()
        self._depth = 0

    def close(self) -> None:
        self._db.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._lock:
            outermost = self._depth == 0
            if outermost:
                self._db.execute("BEGIN")
            self._depth += 1
            try:
                yield
            except BaseException:
                self._depth -= 1
                if outermost:
                    self._db.execute("ROLLBACK")
                raise
            else:
                self._depth -= 1
                if outermost:
                    self._db.execute("COMMIT")

    # -- decks -------------------------------------------------------------
    def add_deck(self, name: str) -> Deck:
        with self._lock:
            try:
                cur = self._db.execute("INSERT INTO decks(name) VALUES (?)", (name,))
            except sqlite3.IntegrityError:
                raise InvalidInput(f"já existe um deck chamado {name!r}") from None
            return Deck(id=cur.lastrowid, name=name)

    def list_decks(self) -> list[Deck]:
        with self._lock:
            rows = self._db.execute("SELECT id, name FROM decks ORDER BY name").fetchall()
        return [Deck(id=r["id"], name=r["name"]) for r in rows]

    def get_deck(self, deck_id: int) -> Deck | None:
        with self._lock:
            r = self._db.execute(
                "SELECT id, name FROM decks WHERE id = ?", (deck_id,)
            ).fetchone()
        return Deck(id=r["id"], name=r["name"]) if r else None

    # -- cartões -----------------------------------------------------------
    def add_card(self, deck_id: int, front: str, back: str, due: date) -> Card:
        card = Card(id=0, deck_id=deck_id, front=front, back=back, due=due)
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO cards(deck_id, front, back, ease, interval_days,"
                " repetitions, due) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (deck_id, front, back, card.ease, card.interval_days,
                 card.repetitions, due.isoformat()),
            )
        return Card(**{**card.__dict__, "id": cur.lastrowid})

    def get_card(self, card_id: int) -> Card | None:
        with self._lock:
            r = self._db.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()
        return _card(r) if r else None

    def update_card(self, card: Card) -> None:
        with self._lock:
            self._db.execute(
                "UPDATE cards SET front=?, back=?, ease=?, interval_days=?,"
                " repetitions=?, due=? WHERE id=?",
                (card.front, card.back, card.ease, card.interval_days,
                 card.repetitions, card.due.isoformat(), card.id),
            )

    def list_cards(self, deck_id: int) -> list[Card]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM cards WHERE deck_id = ? ORDER BY id", (deck_id,)
            ).fetchall()
        return [_card(r) for r in rows]

    def due_cards(self, deck_id: int, today: date, limit: int) -> list[Card]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM cards WHERE deck_id = ? AND due <= ?"
                " ORDER BY due, id LIMIT ?",
                (deck_id, today.isoformat(), limit),
            ).fetchall()
        return [_card(r) for r in rows]

    # -- revisões ----------------------------------------------------------
    def add_review(self, card_id: int, grade: str, reviewed_on: date, interval_after: int) -> int:
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO reviews(card_id, grade, reviewed_on, interval_after)"
                " VALUES (?, ?, ?, ?)",
                (card_id, grade, reviewed_on.isoformat(), interval_after),
            )
        return cur.lastrowid

    def delete_review(self, review_id: int) -> None:
        with self._lock:
            self._db.execute("DELETE FROM reviews WHERE id = ?", (review_id,))

    def count_reviews(self) -> int:
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
