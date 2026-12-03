class Entity:
    def scale(self, x=1, y=1):
        return self

    def reflect(self, line):
        if line is None:
            return line.missing
        return self.scale(line, y=-1)


class Point(Entity):
    pass


class Triangle(Entity):
    pass


def pick(flag: bool):
    return Point() if flag else Triangle()


p = Point()
reveal_type(p.reflect(1))
t = pick(True)
reveal_type(t.reflect(1))
r = p.reflect(1)
r.tz
