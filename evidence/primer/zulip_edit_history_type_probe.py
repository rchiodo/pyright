from typing import Any, Literal, TypedDict


class Event(TypedDict, total=False):
    timestamp: int
    user_id: int | None
    topic: str
    prev_topic: str
    stream: int
    prev_stream: int


KEYS: tuple[
    Literal["timestamp", "user_id", "topic", "prev_topic", "stream", "prev_stream"],
    ...,
] = ("timestamp", "user_id", "topic", "prev_topic", "stream", "prev_stream")


def guarded(event: Event) -> dict[str, object]:
    entry: dict[str, object] = {}
    for key in KEYS:
        if key in event:
            entry[key] = event[key]  # guarded_original
    return entry


def unguarded(event: Event) -> str:
    return event["topic"]  # unguarded_control


def unrelated_guard(event: Event, other: Event) -> str:
    if "topic" in other:
        return event["topic"]  # unrelated_guard_control
    return ""


def dynamic_caller(event: Any) -> dict[str, object]:
    return guarded(event)
