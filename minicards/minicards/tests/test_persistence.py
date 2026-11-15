import unittest
from datetime import date, timedelta

from minicards.domain.errors import InvalidInput
from minicards.persistence.sqlite_repo import SqliteRepository

TODAY = date(2026, 11, 15)


class SqliteRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.repo = SqliteRepository()
        self.deck = self.repo.add_deck("Arquitetura")

    def test_duplicate_deck_names_are_rejected(self):
        with self.assertRaises(InvalidInput):
            self.repo.add_deck("Arquitetura")

    def test_card_round_trip(self):
        card = self.repo.add_card(self.deck.id, "frente", "verso", TODAY)
        self.assertEqual(self.repo.get_card(card.id), card)

    def test_transaction_commits_on_success(self):
        with self.repo.transaction():
            self.repo.add_card(self.deck.id, "a", "b", TODAY)
        self.assertEqual(len(self.repo.list_cards(self.deck.id)), 1)

    def test_transaction_rolls_back_on_error(self):
        with self.assertRaises(RuntimeError):
            with self.repo.transaction():
                self.repo.add_card(self.deck.id, "a", "b", TODAY)
                raise RuntimeError("falha no meio da operação")
        self.assertEqual(self.repo.list_cards(self.deck.id), [])

    def test_nested_transactions_roll_back_together(self):
        with self.assertRaises(RuntimeError):
            with self.repo.transaction():
                with self.repo.transaction():
                    self.repo.add_card(self.deck.id, "a", "b", TODAY)
                raise RuntimeError("falha depois do bloco interno")
        self.assertEqual(self.repo.list_cards(self.deck.id), [])

    def test_due_cards_are_filtered_and_ordered(self):
        late = self.repo.add_card(self.deck.id, "atrasado", "x", TODAY - timedelta(days=3))
        self.repo.add_card(self.deck.id, "futuro", "x", TODAY + timedelta(days=3))
        today = self.repo.add_card(self.deck.id, "hoje", "x", TODAY)
        due = self.repo.due_cards(self.deck.id, TODAY, limit=10)
        self.assertEqual([c.id for c in due], [late.id, today.id])


if __name__ == "__main__":
    unittest.main()
