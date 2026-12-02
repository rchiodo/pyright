from prefect._internal.concurrency.calls import Call

def co(x: Call[int]) -> Call[int | str]:
    return x

def contra(x: Call[int | str]) -> Call[int]:
    return x
