class C:
    def __init__(self, origins: dict[str, dict[str, set[str]]] | None = None) -> None:
        self.origins = origins if origins is not None else {}

    def _resolve_chain(self, binding: str, attrs: list[str]) -> list[str]:
        paths: list[str] = [binding]
        for attr in attrs:
            frontier = ["%s.%s" % (path, attr) if path else attr for path in paths]
            expanded: list[str] = []
            while frontier:
                current = frontier.pop()
                if current in expanded:
                    continue
                expanded.append(current)
                owner, _, name = current.rpartition(".")
                if owner:
                    bindings = self.origins.get(owner, {})
                    for origin in bindings.get(name, ()):
                        if origin not in expanded:
                            frontier.append(origin)
                    for origin in bindings.get("*", ()):
                        wildcard = "%s.%s" % (origin, name)
                        if wildcard not in expanded:
                            frontier.append(wildcard)
            paths = expanded
            if not paths:
                break
        return paths
