"""Loop detection by pattern (speed and rank roadmap S8): the policy sending the same cycle of steps between two or
more screens, again and again, with nothing changing (live 2026-11-08: home <-> training, home <-> race list).

A step is (screen, what was asked). A cycle of 2 to `max_cycle` steps that names at least two screens and repeats
`repeats` times in a row is a loop. One screen repeating one step (paging event text, scrolling a list) is never one,
and Holds are not steps. The bot resets the watch whenever something changes for real: a new turn, a commit.
Works with no turn read (a resume, Home).
"""

from __future__ import annotations

from collections import deque

Key = tuple[str, str]  # (screen, the step asked on it)


class LoopWatch:
    def __init__(self, repeats: int = 3, max_cycle: int = 4) -> None:
        if repeats < 2 or max_cycle < 2:
            raise ValueError("a loop needs a cycle of 2 or more steps seen at least twice")
        self.repeats = repeats
        self.max_cycle = max_cycle
        self._steps: deque[Key] = deque(maxlen=repeats * max_cycle)

    def reset(self) -> None:
        self._steps.clear()

    def add(self, key: Key) -> tuple[Key, ...] | None:
        """Record a step; the repeating cycle when this step completes a loop, else None."""
        self._steps.append(key)
        steps = list(self._steps)
        for n in range(2, self.max_cycle + 1):
            span = n * self.repeats
            if len(steps) < span:
                break
            tail = steps[-span:]
            cycle = tail[-n:]
            if tail == cycle * self.repeats and len({screen for screen, _ in cycle}) >= 2:
                return tuple(cycle)
        return None
