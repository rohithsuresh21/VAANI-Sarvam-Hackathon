"""Bounded multiple-choice knapsack for explainable starter blocks."""
from __future__ import annotations

def plan(tasks: list[dict], budget: int) -> tuple[list[dict], int]:
    # Each task may receive zero minutes or one block, no longer than 25 minutes.
    # Utility rewards starting an additional priority item, then diminishing returns.
    # This is a documented scheduling heuristic, not a probability or ML confidence.
    eligible = [t for t in tasks if not t.get("clarification")]
    states: dict[int, tuple[int, tuple[int, ...]]] = {0: (0, ())}
    for task in eligible:
        maximum = min(25, task["duration_minutes"], budget)
        options = [0] + list(range(5, maximum + 1, 5))
        if maximum >= 5 and maximum not in options:
            options.append(maximum)
        updated = {}
        for used, (utility, blocks) in states.items():
            for duration in options:
                total = used + duration
                if total > budget:
                    continue
                weight = 10 + max(0, min(100, task["priority_score"]))
                gain = 0 if duration == 0 else weight * (60 + min(duration, 10) * 4 + max(0, duration - 10))
                candidate = (utility + gain, blocks + (duration,))
                if total not in updated or candidate > updated[total]:
                    updated[total] = candidate
        states = updated
    used, (_, blocks) = max(states.items(), key=lambda kv: (kv[1][0], kv[0], kv[1][1]))
    return [
        {"task_id": t["id"], "title": t["title"], "minutes": d,
         "first_step": t["first_step"], "reason": "Priority and starter-block coverage"}
        for t, d in zip(eligible, blocks) if d
    ], used
