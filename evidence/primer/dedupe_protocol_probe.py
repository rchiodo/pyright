from typing import Any, Generator, Iterable, Iterator

from dedupe._typing import BlockInt, BlockStr, BlocksInt, BlocksStr, RecordDict


def ints(value: Generator[int, Any, None]) -> None:
    pass


def strings(value: Generator[str, Any, None]) -> None:
    pass


def objects(value: Generator[object, Any, None]) -> None:
    pass


def integer_blocks(value: Generator[BlockInt, Any, None]) -> None:
    pass


def string_blocks(value: Generator[BlockStr, Any, None]) -> None:
    pass


def broad_blocks(
    value: Generator[list[tuple[tuple[Any, Any], tuple[Any, RecordDict]]], Any, None],
) -> None:
    reveal_type(value.__iter__)


def int_block_generator() -> Generator[BlockInt, Any, None]:
    yield [((1, {"name": "left"}), (2, {"name": "right"}))]


def str_block_generator() -> Generator[BlockStr, Any, None]:
    yield [(("a", {"name": "left"}), ("b", {"name": "right"}))]


def probe(
    int_iter: Iterator[int],
    str_iter: Iterator[str],
    int_iterable: Iterable[int],
    good_int_gen: Generator[int, Any, None],
    good_str_gen: Generator[str, Any, None],
    int_blocks: BlocksInt,
    str_blocks: BlocksStr,
) -> None:
    ints(good_int_gen)
    strings(good_str_gen)
    objects(good_int_gen)
    ints(int_iter)
    ints(str_iter)
    ints(int_iterable)
    strings(int_iter)
    objects(int_iter)
    integer_blocks(int_blocks)
    integer_blocks(str_blocks)
    string_blocks(str_blocks)
    string_blocks(int_blocks)
    broad_blocks(int_blocks)
    broad_blocks(str_blocks)
    broad_blocks(int_block_generator())
    broad_blocks(str_block_generator())
    integer_blocks(str_block_generator())
    string_blocks(int_block_generator())
    reveal_type(int_iter.__iter__)
    reveal_type(good_int_gen.__iter__)
    reveal_type(int_blocks.__iter__)


def declared_methods(value: Generator[object, Any, None]) -> None:
    reveal_type(value.__iter__)
