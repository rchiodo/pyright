from pika.spec import Basic


def use_key(routing_key: str) -> str:
    return routing_key


def route(method: Basic.Deliver) -> str:
    return use_key(method.routing_key)


def fold_guarded(method: Basic.Deliver) -> str:
    if method.routing_key is None:
        return ""
    return method.routing_key.casefold()
