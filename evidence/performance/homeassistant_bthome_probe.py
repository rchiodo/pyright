from types import MappingProxyType
from typing import Any, TYPE_CHECKING


def event_classes(data: MappingProxyType[str, Any]) -> set[str]:
    stored = data.get("known_events", ())
    result = set(stored)
    if TYPE_CHECKING:
        reveal_type(stored)
        reveal_type(result)
    return result


def invalid_control(values: list[int]) -> set[str]:
    return set(values)


if __name__ == "__main__":
    for data in ({}, {"known_events": ["button", "dimmer"]}):
        events = event_classes(MappingProxyType(data))
        events.add("added")
        assert all(isinstance(event, str) for event in events)
        print(sorted(events))
