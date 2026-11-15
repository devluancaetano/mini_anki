"""Agendador SM-2 simplificado.

No Anki real o agendador vive no núcleo Rust (rslib/src/scheduler) e modela
estados new, learning, review e relearning. Aqui usamos só o SM-2 clássico,
em uma função pura: recebe o cartão e a nota, devolve o novo cartão.
"""

from dataclasses import replace
from datetime import date, timedelta

from .errors import InvalidInput
from .models import Card

# Botões da interface -> qualidade de resposta do SM-2 (0 a 5).
GRADES = {"again": 1, "hard": 3, "good": 4, "easy": 5}
MIN_EASE = 1.3
MAX_INTERVAL_DAYS = 36500  # ~100 anos; o Anki também limita o intervalo máximo


def schedule(card: Card, grade: str, today: date) -> Card:
    if grade not in GRADES:
        raise InvalidInput(f"nota inválida: {grade!r}; use {sorted(GRADES)}")
    quality = GRADES[grade]
    miss = 5 - quality
    ease = max(MIN_EASE, card.ease + 0.1 - miss * (0.08 + miss * 0.02))

    if quality < 3:
        repetitions, interval = 0, 1
    else:
        repetitions = card.repetitions + 1
        if repetitions == 1:
            interval = 1
        elif repetitions == 2:
            interval = 6
        else:
            interval = max(1, round(card.interval_days * ease))
        interval = min(interval, MAX_INTERVAL_DAYS)

    return replace(
        card,
        ease=round(ease, 4),
        interval_days=interval,
        repetitions=repetitions,
        due=today + timedelta(days=interval),
    )
