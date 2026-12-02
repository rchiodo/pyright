from __future__ import annotations

from typing import Any

from pywin.scintilla.config import ConfigManager


class KnownOptional:
    def __init__(self) -> None:
        self.cache: dict[str, dict[str, int] | None] = {}

    def get_data(self, name: str, default=None):
        return self.cache.get(name, default)


class NonOptional:
    def __init__(self) -> None:
        self.cache: dict[str, dict[str, int]] = {}

    def get_data(self, name: str, default=None):
        return self.cache.get(name, default)


class ExplicitOptional:
    def get_data(self, name: str, default=None):
        if name == "keys":
            return None
        return default


class AnyCache:
    def __init__(self) -> None:
        self.cache: dict[str, Any] = {}

    def get_data(self, name: str, default=None):
        return self.cache.get(name, default)


def known_optional(manager: KnownOptional) -> None:
    result = manager.get_data("keys", {})
    reveal_type(result)
    result.get("x")


def nonoptional_with_default(manager: NonOptional) -> None:
    result = manager.get_data("keys", {})
    reveal_type(result)
    result.get("x")


def nonoptional_without_default(manager: NonOptional) -> None:
    result = manager.get_data("keys")
    reveal_type(result)
    result.get("x")


def explicit_optional(manager: ExplicitOptional) -> None:
    result = manager.get_data("keys", {})
    reveal_type(result)
    result.get("x")


def any_cache(manager: AnyCache) -> None:
    result = manager.get_data("keys", {})
    reveal_type(result)
    result.get("x")


class UntypedKnownOptional:
    def __init__(self) -> None:
        self.cache: dict[str, dict[str, int] | None] = {}

    def get_data(self, name, default=None):
        return self.cache.get(name, default)


class UntypedNonOptional:
    def __init__(self) -> None:
        self.cache: dict[str, dict[str, int]] = {}

    def get_data(self, name, default=None):
        return self.cache.get(name, default)


class UntypedExplicitOptional:
    def get_data(self, name, default=None):
        if name == "keys":
            return None
        return default


class UntypedMixed:
    def __init__(self, cache: Any) -> None:
        if cache:
            self.cache = cache
        else:
            self.cache = {}

    def get_data(self, name, default=None):
        return self.cache.get(name, default)


def untyped_known_optional(manager: UntypedKnownOptional) -> None:
    result = manager.get_data("keys", {})
    reveal_type(result)
    result.get("x")


def untyped_nonoptional_with_default(manager: UntypedNonOptional) -> None:
    result = manager.get_data("keys", {})
    reveal_type(result)
    result.get("x")


def untyped_nonoptional_without_default(manager: UntypedNonOptional) -> None:
    result = manager.get_data("keys")
    reveal_type(result)
    result.get("x")


def untyped_explicit_optional(manager: UntypedExplicitOptional) -> None:
    result = manager.get_data("keys", {})
    reveal_type(result)
    result.get("x")


def untyped_mixed_with_default(manager: UntypedMixed) -> None:
    result = manager.get_data("keys", {})
    reveal_type(result)
    result.get("x")


def untyped_mixed_without_default(manager: UntypedMixed) -> None:
    result = manager.get_data("keys")
    reveal_type(result)
    result.get("x")


def mutated_original_cache(manager: ConfigManager) -> None:
    manager.cache["idle extensions"] = None
    result = manager.get_data("idle extensions", {})
    reveal_type(result)
    result.get("x")
