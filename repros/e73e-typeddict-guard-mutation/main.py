from typing import Literal, TypedDict


class Author(TypedDict, total=False):
    birth: str
    death: str


Key = Literal["birth", "death"]


class Other(dict[str, str]):
    def __init__(self, author: Author) -> None:
        super().__init__(birth="1999")
        self.author = author

    def __contains__(self, key: object) -> bool:
        present = super().__contains__(key)
        if key == "birth":
            self.author.pop("birth", None)
        return present

    def __getitem__(self, key: str) -> str:
        value = super().__getitem__(key)
        if key == "birth":
            self.author.pop("birth", None)
        return value


def guarded(author: Author, key: Key) -> str:
    if key in author:
        return author[key]
    return ""


def implicit_contains(author: Author, other: dict[str, str], key: Key) -> str:
    if key in author and key in other:
        return author[key]
    return ""


def explicit_contains(author: Author, other: dict[str, str], key: Key) -> str:
    if key in author:
        other.__contains__(key)
        return author[key]
    return ""


def implicit_getitem(author: Author, other: dict[str, str], key: Key) -> str:
    if key in author:
        other[key]
        return author[key]
    return ""


def explicit_getitem(author: Author, other: dict[str, str], key: Key) -> str:
    if key in author:
        other.__getitem__(key)
        return author[key]
    return ""


if __name__ == "__main__":
    for read in (implicit_contains, explicit_contains, implicit_getitem, explicit_getitem):
        author: Author = {"birth": "1904"}
        try:
            read(author, Other(author), "birth")
        except KeyError as error:
            print(read.__name__, type(error).__name__, str(error))
        else:
            raise AssertionError(f"{read.__name__} unexpectedly succeeded")
