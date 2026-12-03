import unittest
from datetime import date

from minicards.addons.review_counter import ReviewCounter
from minicards.domain.errors import InvalidInput, NotFound, NothingToUndo
from minicards.domain.events import EventBus
from minicards.domain.service import UNDO_LIMIT, CollectionService
from minicards.persistence.sqlite_repo import SqliteRepository

TODAY = date(2026, 11, 15)


class FailingReviews(SqliteRepository):
    """Simula uma falha de disco ao gravar a revisão."""

    def add_review(self, *args, **kwargs):
        raise RuntimeError("disco cheio")


class CollectionServiceTest(unittest.TestCase):
    def setUp(self):
        self.bus = EventBus()
        self.repo = SqliteRepository()
        self.service = CollectionService(self.repo, self.bus, today=lambda: TODAY)
        self.deck = self.service.add_deck("Padrões")
        self.card = self.service.add_card(self.deck.id, "Observer", "hooks")

    def test_new_card_is_due_today(self):
        self.assertEqual([c.id for c in self.service.due_cards(self.deck.id)], [self.card.id])

    def test_review_reschedules_and_removes_from_due(self):
        updated = self.service.review(self.card.id, "good")
        self.assertEqual(updated.interval_days, 1)
        self.assertEqual(self.service.due_cards(self.deck.id), [])
        self.assertEqual(self.repo.count_reviews(), 1)

    def test_undo_restores_the_card_and_deletes_the_review(self):
        self.service.review(self.card.id, "good")
        restored = self.service.undo()
        self.assertEqual(restored, self.card)
        self.assertEqual(self.repo.get_card(self.card.id), self.card)
        self.assertEqual(self.repo.count_reviews(), 0)

    def test_undo_with_empty_stack_fails(self):
        with self.assertRaises(NothingToUndo):
            self.service.undo()

    def test_undo_stack_is_limited(self):
        for _ in range(UNDO_LIMIT + 5):
            self.service.review(self.card.id, "good")
        for _ in range(UNDO_LIMIT):
            self.service.undo()
        with self.assertRaises(NothingToUndo):
            self.service.undo()

    def test_failed_review_changes_nothing(self):
        repo = FailingReviews()
        service = CollectionService(repo, self.bus, today=lambda: TODAY)
        deck = service.add_deck("D")
        card = service.add_card(deck.id, "a", "b")
        with self.assertRaises(RuntimeError):
            service.review(card.id, "good")
        self.assertEqual(repo.get_card(card.id), card)  # a transação foi desfeita
        with self.assertRaises(NothingToUndo):
            service.undo()

    def test_validation(self):
        with self.assertRaises(InvalidInput):
            self.service.add_deck("   ")
        with self.assertRaises(InvalidInput):
            self.service.add_card(self.deck.id, "frente", "")
        with self.assertRaises(NotFound):
            self.service.add_card(999, "a", "b")
        with self.assertRaises(NotFound):
            self.service.review(999, "good")

    def test_addon_counts_reviews_through_events_only(self):
        counter = ReviewCounter(self.bus)
        self.service.review(self.card.id, "good")
        self.service.review(self.card.id, "easy")
        self.assertEqual(counter.reviews, 2)
        self.service.undo()
        self.assertEqual(counter.reviews, 1)


if __name__ == "__main__":
    unittest.main()
