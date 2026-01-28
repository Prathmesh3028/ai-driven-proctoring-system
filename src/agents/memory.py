from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class MemoryState:
    # Adaptive thresholds; tuned by strictness (1..5) and learning agent updates.
    risk_warn_threshold: float = 25.0
    risk_pause_threshold: float = 55.0
    risk_escalate_threshold: float = 75.0

    false_positive_count: int = 0
    confirmed_violation_count: int = 0
    notes: list[str] = field(default_factory=list)


@dataclass
class MemoryStore:
    # attempt_id -> memory
    by_attempt: dict[int, MemoryState] = field(default_factory=dict)

    def get(self, attempt_id: int) -> MemoryState:
        if attempt_id not in self.by_attempt:
            self.by_attempt[attempt_id] = MemoryState()
        return self.by_attempt[attempt_id]

