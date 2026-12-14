"""Build five trials: the sum, one mix from each brief, order randomized."""

from __future__ import annotations

import random
from dataclasses import dataclass

from listening.library import Library


@dataclass
class TrialPlan:
    trial_index: int
    sum_file: str
    x_file: str
    x_condition: str
    y_file: str
    y_condition: str


def assign_trials(library: Library, rng: random.Random | None = None, count: int = 5) -> list[TrialPlan]:
    if not library.ready:
        raise ValueError("The audio folders are not ready.")
    rng = rng or random.Random()
    reference = rng.choice(library.unprocessed)
    used: set[tuple[str, str]] = set()
    plans: list[TrialPlan] = []
    combinations = max(len(library.no_ref) * len(library.with_ref), 1)
    for index in range(1, count + 1):
        no_ref = rng.choice(library.no_ref)
        with_ref = rng.choice(library.with_ref)
        for _ in range(24):
            key = (no_ref.name, with_ref.name)
            if key not in used or len(used) >= combinations:
                break
            no_ref = rng.choice(library.no_ref)
            with_ref = rng.choice(library.with_ref)
        used.add((no_ref.name, with_ref.name))
        if rng.random() < 0.5:
            x_file, x_condition = no_ref.name, "no_ref"
            y_file, y_condition = with_ref.name, "with_ref"
        else:
            x_file, x_condition = with_ref.name, "with_ref"
            y_file, y_condition = no_ref.name, "no_ref"
        plans.append(
            TrialPlan(
                trial_index=index,
                sum_file=reference.name,
                x_file=x_file,
                x_condition=x_condition,
                y_file=y_file,
                y_condition=y_condition,
            )
        )
    return plans


def with_ref_score(rating: int, x_condition: str) -> int:
    """1–10 score where 10 means the with-reference mix was judged much more similar to the sum."""
    if x_condition == "with_ref":
        return 11 - rating
    return rating
