from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .events import ProctorEventMsg


Handler = Callable[[ProctorEventMsg], None]


@dataclass
class EventBus:
    _subs: dict[str, list[Handler]] = field(default_factory=dict)

    def subscribe(self, event_type_prefix: str, handler: Handler) -> None:
        # prefix-based subscription: "monitor." catches monitor.* etc.
        self._subs.setdefault(event_type_prefix, []).append(handler)

    def publish(self, msg: ProctorEventMsg) -> None:
        # Deliver to exact type and to prefix subscribers.
        for prefix, handlers in self._subs.items():
            if msg.type == prefix or msg.type.startswith(prefix):
                for h in handlers:
                    h(msg)

