from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import datetime as dependency


def fixture():
    if not TYPE_CHECKING:
        import datetime as dependency
    return dependency.datetime(2020, 1, 1)


def valid_control():
    import datetime as dependency
    return dependency.datetime(2020, 1, 1)


if __name__ == "__main__":
    assert fixture().year == valid_control().year == 2020
    print("Both ordinary runtime paths returned datetime(2020, 1, 1)")
