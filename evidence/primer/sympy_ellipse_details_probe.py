from sympy import Circle, Ellipse, Line, Point, Triangle, oo
from sympy.abc import x, y


def generic_ellipse_intersection(first: Ellipse, second: Ellipse) -> None:
    result = first.intersection(second)
    reveal_type(result)
    for point in result:
        point.subs({x: 2, y: 1})


def generic_circle_intersection(circle: Circle) -> None:
    result = circle.intersection(circle)
    reveal_type(result)
    for point in result:
        point.subs({x: 2, y: 1})


first = Ellipse(Point(0, 0), 5, 10)
second = Ellipse(Point(x, y), 4, 8)
assert isinstance(first, Ellipse)
assert isinstance(second, Ellipse)
different_result = first.intersection(second)
reveal_type(different_result)
for point in different_result:
    point.subs({x: 2, y: 1})

ellipse = Ellipse((1, 0), 1, 2)
triangle = Triangle((0, 0), (1, 0), (2, 3))
reveal_type(ellipse)
reveal_type(triangle)
reveal_type(ellipse.reflect(Line((1, 0), slope=0)))
reveal_type(triangle.reflect(Line((0, 0), slope=0)))
assert isinstance(ellipse, Ellipse)
assert isinstance(triangle, Triangle)
reflected_ellipse = ellipse.reflect(Line((1, 0), slope=0))
reflected_triangle = triangle.reflect(Line((0, 0), slope=0))
reveal_type(reflected_ellipse)
reveal_type(reflected_triangle)
reflected_ellipse.area
reflected_triangle.area

point = Point(0, 0)
reflected_point = point.reflect(Line((0, 0), slope=0))
reveal_type(reflected_point)
reflected_point.area


class MarkedEllipse(Ellipse):
    def marker(self) -> None:
        pass


def subclass_intersection(value: MarkedEllipse) -> None:
    result = value.intersection(value)
    reveal_type(result)
    if isinstance(result, Ellipse):
        reveal_type(result)
        result.marker()


zero_ellipse = Ellipse((1, 0), 0, 0)
zero_triangle = Triangle((0, 0), (0, 0), (0, 0))
zero_ellipse.reflect(Line((1, 0), slope=0)).area
zero_ellipse.reflect(Line((1, 0), slope=oo)).area
zero_triangle.reflect(Line((0, 0), slope=0)).area
