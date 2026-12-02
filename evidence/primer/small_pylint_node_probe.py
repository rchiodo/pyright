from astroid import nodes
from pylint.checkers.utils import defnode_in_scope
from typing import reveal_type


def accepted_missing_position(
    variable: nodes.Name, assignment: nodes.Assign, name: nodes.AssignName
) -> nodes.NodeNG | None:
    reveal_type(name)
    reveal_type(defnode_in_scope)
    name.lineno = None
    reveal_type(name.lineno)
    return defnode_in_scope(variable, name.name, assignment)


def invalid_position(name: nodes.AssignName) -> None:
    name.lineno = "not a line number"
