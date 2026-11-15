import unittest
from datetime import date, timedelta

from minicards.domain.errors import InvalidInput
from minicards.domain.models import Card
from minicards.domain.scheduler import MAX_INTERVAL_DAYS, MIN_EASE, schedule

TODAY = date(2026, 11, 15)


def new_card() -> Card:
    return Card(id=1, deck_id=1, front="f", back="b", due=TODAY)


class SchedulerTest(unittest.TestCase):
    def test_good_answers_grow_the_interval(self):
        c1 = schedule(new_card(), "good", TODAY)
        self.assertEqual((c1.repetitions, c1.interval_days), (1, 1))
        c2 = schedule(c1, "good", TODAY)
        self.assertEqual((c2.repetitions, c2.interval_days), (2, 6))
        c3 = schedule(c2, "good", TODAY)
        self.assertEqual((c3.repetitions, c3.interval_days), (3, 15))  # 6 * 2.5
        self.assertEqual(c3.due, TODAY + timedelta(days=15))

    def test_again_resets_the_card_and_lowers_ease(self):
        learned = schedule(schedule(new_card(), "good", TODAY), "good", TODAY)
        failed = schedule(learned, "again", TODAY)
        self.assertEqual((failed.repetitions, failed.interval_days), (0, 1))
        self.assertLess(failed.ease, learned.ease)

    def test_ease_never_drops_below_the_floor(self):
        card = new_card()
        for _ in range(20):
            card = schedule(card, "again", TODAY)
        self.assertEqual(card.ease, MIN_EASE)

    def test_easy_raises_ease_and_good_keeps_it(self):
        self.assertGreater(schedule(new_card(), "easy", TODAY).ease, 2.5)
        self.assertEqual(schedule(new_card(), "good", TODAY).ease, 2.5)

    def test_interval_is_capped_so_dates_never_overflow(self):
        card = new_card()
        for _ in range(60):
            card = schedule(card, "easy", TODAY)
        self.assertEqual(card.interval_days, MAX_INTERVAL_DAYS)
        self.assertEqual(card.due, TODAY + timedelta(days=MAX_INTERVAL_DAYS))

    def test_unknown_grade_is_rejected(self):
        with self.assertRaises(InvalidInput):
            schedule(new_card(), "perfect", TODAY)

    def test_schedule_is_pure(self):
        card = new_card()
        schedule(card, "good", TODAY)
        self.assertEqual(card, new_card())


if __name__ == "__main__":
    unittest.main()
