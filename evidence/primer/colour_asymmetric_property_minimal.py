from pathlib import Path


class Resource:
    def __init__(self) -> None:
        self.path = Path("fixture")
        if self.path is not None:
            self.path.upper()

    @property
    def path(self) -> str | None:
        return self._path

    @path.setter
    def path(self, value: str | Path | None) -> None:
        self._path = None if value is None else str(value)


class ChangingResource(Resource):
    def __init__(self) -> None:
        self.visits = 0
        super().__init__()

    @property
    def path(self) -> str | None:
        self.visits += 1
        return "fixture" if self.visits == 1 else None

    @path.setter
    def path(self, value: str | Path | None) -> None:
        self._path = None if value is None else str(value)


if __name__ == "__main__":
    Resource()
    try:
        ChangingResource()
    except AttributeError as error:
        assert "'NoneType' object has no attribute 'upper'" in str(error)
        print("Stable getter succeeded; changing getter raised AttributeError")
    else:
        raise AssertionError("Expected the changing property to fail")
