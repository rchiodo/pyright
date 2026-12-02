def f(val: object):
    if isinstance(val, bool):
        return 1 if val else 0
    if isinstance(val, (list, tuple)):
        return "\n".join([f(v) for v in val])
    return str(val)


def g(xs: list[str | int]):
    return "\n".join(xs)
