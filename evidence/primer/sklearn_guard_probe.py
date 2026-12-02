from typing import Any


def identity(value):
    return value


def validate(value, other="no_validation"):
    if value:
        return value
    return other


class Transformer:
    def helper(self, value):
        return identity(value)

    def transform(self, value):
        value = validate(value)
        out = self.helper(value)
        if hasattr(out, "columns"):
            return out.columns
        return None


def direct_guard(value: str | tuple[int, int]) -> None:
    if hasattr(value, "columns"):
        reveal_type(value)
        print(value.columns)


def unguarded(value: str) -> None:
    print(value.columns)


def contextual(x: Any, t: Transformer):
    reveal_type(t.transform(x))


def columns_runtime(value):
    if hasattr(value, "columns"):
        return value.columns
    return None


if __name__ == "__main__":
    class WithColumns:
        columns = ["a"]

    assert columns_runtime("text") is None
    assert columns_runtime((1, 2)) is None
    assert columns_runtime(WithColumns()) == ["a"]
    t = Transformer()
    assert t.transform("text") is None
    assert t.transform((1, 2)) is None
    assert t.transform(0) is None
    assert t.transform(WithColumns()) == ["a"]
    print("guard runtime controls passed")
